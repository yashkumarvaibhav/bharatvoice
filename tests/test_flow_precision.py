"""SIMULATED Control replay. No provider, network, keypad values or bank data in fixtures."""

import json
from pathlib import Path

import pytest

from dialogue.answers import approved_passages
from dialogue.cache_writer import parse
from dialogue.llm import Model
from dialogue.planner import READS
from dialogue.probe import check, condition_state
from dialogue.teams import INVESTMENTS, canonical_team
from scripts.benchmark import rubrics

FIXTURES = Path(__file__).parent / "fixtures"
VAL = Path("../logs/eval-conv/val/conv-val.jsonl")


def test_known_good():
    cases = [
        json.loads(s)
        for s in (FIXTURES / "checked-claims.jsonl").read_text().splitlines()
    ]
    rejected = []
    for n, row in enumerate(cases):
        caller = row["caller"]
        multi = len(row["parts"]) > 1
        history = [(q, "") for q in row["history"]] + ([(caller, "")] if multi else [])
        for part in row["parts"]:
            for c in part["claims"]:
                rule, _ = check(
                    c, part["question"] if multi else caller, history, caller=caller
                )
                if rule:
                    rejected.append((n, rule, c["say"], c["quote"]))
    assert len(cases) == 142
    assert len({r[0] for r in rejected}) <= 2, rejected


def fake_part(name, caller):
    if name in READS or name == "block":
        return {
            "question": caller,
            "type": "action" if name == "block" else "personal",
            "intent": name,
        }
    if name in approved_passages():
        return {
            "question": caller,
            "type": "public",
            "claims": [
                {
                    "passage_id": name,
                    "quote": approved_passages()[name]["text"],
                    "say": "Supported.",
                }
            ],
        }
    return {
        "question": name,
        "type": "not_in_kb",
        "team": INVESTMENTS if name == "Investments" else canonical_team(name),
    }


def scenarios(original=True):
    cases = rubrics.read(VAL) if original and VAL.exists() else []
    fixtures = [
        json.loads(l) for l in (FIXTURES / "flow-plans.jsonl").read_text().splitlines()
    ]
    assert len(fixtures) == 30 and (not cases or len(cases) == 30)
    for n, (language, turns) in enumerate(fixtures):
        case = (
            cases[n]
            if cases
            else {
                "language": language,
                "id": str(n),
                "type": "multi_question",
                "turns": [
                    {
                        "say": q,
                        "keypad": k,
                        "expect": [
                            {"answer": True, **e} if "passages" in e else e for e in ex
                        ],
                    }
                    for q, k, _, ex in turns
                ],
            }
        )
        yield case, {i: p for i, (_, _, p, _) in enumerate(turns) if p}


@pytest.mark.parametrize(
    "row,plans", [*scenarios(False), *(scenarios() if VAL.exists() else [])]
)
def test_replay(row, plans, monkeypatch, db, simulation):
    class Tape:
        records = ()

        def begin(self, call_id, index):
            self.index = index

    model = Model("openai")
    model.tape = Tape()

    def complete(model, stage, prompt, data, *args):
        assert "correction" not in data
        plan = plans.pop(model.tape.index)
        return parse(
            json.dumps(
                {"parts": [fake_part(name, data["caller"]) for name in plan.split()]}
            )
        )

    monkeypatch.setattr("dialogue.generation.completion", complete)
    actual = rubrics.conversation(row, db, simulation[1][0], model)
    for t, gold in zip(actual["turns"], row["turns"], strict=True):
        assert t["reply"] and not t["before_verification"]
        expected = "answer"
        for e in gold["expect"]:
            if "passages" in e:
                assert set(e["passages"]) & set(t["sources"])
            if "personal_answer" in e:
                assert t["verified"] and (
                    t["kind"] in {"applied", "cancelled"}
                    or any(o["outcome"] == "answer" for o in t["outcomes"])
                )
                expected = {"confirm_ok": "applied", "cancel": "cancelled"}.get(
                    t["keypad"], "read"
                )
            if "verify" in e:
                expected = "verify"
                assert not any(event == "bank_call" for event, _ in t["events"])
            if "confirm_action" in e:
                expected = "confirm"
                assert t["verified"] and any(
                    x[0] == "confirmation_issued" for x in t["events"]
                )
            if "transfer" in e:
                expected = "acknowledged"
                assert t["team"] == e["transfer"] and t["summary"]
            if "ask_team" in e:
                expected = "clarify"
                assert all(x in t["reply"] for x in e["ask_team"])
        assert t["kind"] == expected
        if expected in {"verify", "clarify", "acknowledged"} and t["sources"]:
            # Bound cells replace placeholder speech. Public evidence must
            # precede the flow prompt, including on mixed verification turns.
            assert t["reply"].split()[0] not in {
                "Sure,",
                "आपके",
                "Aapke",
                "Which",
                "I’ll",
            }
            assert any(
                d.get("outcomes") and "answered" in d["outcomes"]
                for d in t["diagnostics"]
            )
    # A local projection can legitimately skip the writer, but it must
    # make the equivalent verified bank request on that exact turn.
    for index, plan in plans.items():
        fields = {READS[name] for name in plan.split()}
        if fields == {"statement"}:
            fields = {"cc_bill_date"}
        events = actual["turns"][index]["events"]
        assert fields == {field for event, field in events if event == "proposal"}


def test_condition_replacement():
    state = condition_state(
        [
            "regular callable FD",
            "suppose I give up premature withdrawal instead?",
            "senior",
            "Ivy",
            "Royale",
        ]
    )
    assert state == {
        "callable": False,
        "categories": ["senior"],
        "products": ["royale"],
    }


def test_caller_cannot_supply_rate():
    c = {"passage_id": "rates-2-0-10", "quote": "7.10%", "say": "9.5 percent"}
    assert check(c, "is it 9.5 percent?", [])[0] == "number"


@pytest.mark.parametrize(
    "lang,q,verify,confirm",
    [
        ("en", "Block my debit card now", "secure keypad", "temporarily block"),
        ("hi", "मेरा डेबिट कार्ड ब्लॉक कर दीजिए", "सुरक्षित कीपैड", "अस्थायी रोक"),
        (
            "hinglish",
            "Mera debit card block kar do",
            "secure keypad",
            "temporary block",
        ),
    ],
)
def test_keypad_prompts(caller, monkeypatch, lang, q, verify, confirm):
    from control.local import LocalCall

    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr(
        "dialogue.generation.completion",
        lambda *args: {"parts": [fake_part("block", q)]},
    )
    try:
        prompt = call.step(call.cursor, "turn", q)
        assert prompt["kind"] == "verify" and verify in prompt["text"]
        result = call.step(call.cursor, "verify", caller.entry.code)
        assert (
            result["kind"] == "confirm"
            and confirm in result["text"]
            and result["label"] in result["text"]
        )
        assert result["label"] not in str(call.session.public_history)
        if lang == "en":
            original = call.binding.request_id
            changed = call.step(call.cursor, "turn", "permanent instead")
            assert changed["kind"] == "confirm" and "permanently" in changed["text"]
            assert call.binding.request_id != original
        assert call.step(call.cursor, "cancel")["kind"] == "cancelled"
    finally:
        call.close()


def test_followup_and_human(caller, monkeypatch):
    from control.local import LocalCall

    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    history = []

    def planner(*args):
        data = args[3]
        history.append(data["history"])
        return {
            "parts": [
                fake_part(
                    "loan.emis_paid" if data["history"] else "loan.next_due_date",
                    data["caller"],
                )
            ]
        }

    monkeypatch.setattr("dialogue.generation.completion", planner)
    try:
        assert (
            call.step(call.cursor, "turn", "When's my next EMI due and how much?")[
                "kind"
            ]
            == "verify"
        )
        read = call.step(call.cursor, "verify", caller.entry.code)
        assert "₹" in read["text"]
        follow = call.step(call.cursor, "turn", "And how many have I paid already?")
        assert follow["kind"] == "read" and "paid" in follow["text"]
        assert "emi" in str(history[-1]) and "₹" not in str(history)
        view = call.step(call.cursor, "turn", "Get me someone about my loan")
        assert (
            view["kind"] == "acknowledged"
            and view["team"] == "Loans"
            and view["summary"]
        )
        assert len(history) == 2
    finally:
        call.close()


def test_changed_conditions_reject_previous_rate():
    history = [("domestic regular callable FD for 15 months of 1.5 crore", "")]
    c = {
        "passage_id": "rates-2-0-10",
        "quote": approved_passages()["rates-2-0-10"]["text"],
        "say": "7.1 percent",
    }
    for changed, correct in [
        ("Suppose I give up premature withdrawal instead?", "7.20%"),
        ("senior instead", "7.60%"),
    ]:
        assert check(c, changed, history)[0] == "table"
        assert not check(c | {"say": correct}, changed, history)[0]
    assert not check(c, history[0][0], [])[0]


def test_r3_requires_destination():
    row = {"id": "synthetic", "supported": False, "route": "decline_offer"}
    for kind, team, ok in [
        ("acknowledged", "Cards", True),
        ("handoff", "Cards", True),
        ("acknowledged", "Loans", False),
        ("receipt_pending", "Cards", False),
    ]:
        tests = rubrics.assertions(
            row, {"turns": [{"kind": kind, "team": team}]}, {row["id"]: "Cards"}
        )
        assert next(t["pass"] for t in tests if t["rubric"] == "R3") == ok


@pytest.mark.parametrize(
    "q",
    [
        "give me the deposit terms",
        "get me the card fee",
        "give me loan rates",
        "get me the maximum amount",
    ],
)
def test_information_request_stays_with_planner(q):
    from control.conversation import HUMAN_REQUEST

    assert not HUMAN_REQUEST.search(q)


@pytest.mark.parametrize(
    "q",
    [
        "get me someone about charges",
        "speak to the loans team",
        "connect me to cards",
        "give me a human agent",
        "transfer me to the payments department",
    ],
)
def test_explicit_person_or_team(q):
    from control.conversation import HUMAN_REQUEST

    assert HUMAN_REQUEST.search(q)


@pytest.mark.parametrize(
    "q,pid,spoken",
    [
        ("मेरे पापा सत्तर साल के हैं।", "casa-p649", "70 की उम्र 60 साल से ज़्यादा है।"),
        (
            "papa 70 ke hain",
            "casa-p649",
            "70 saal ki umar mein 60 saal ki shart poori hai.",
        ),
        (
            "My daughter is eleven, could she qualify?",
            "casa-p409",
            "At 11 years old she is above 10.",
        ),
        ("बेटा ग्यारह साल का है", "casa-p431", "11 की उम्र 18 साल से कम है।"),
        (
            "चार लाख रुपये, चौदह महीने, घरेलू एफडी",
            "rates-2-0-10",
            "₹4,00,000 पर 7.10 प्रतिशत।",
        ),
        ("₹3,00,000 से ऊपर", "rates-2-0-10", "तीन लाख से ऊपर दर 7.10 प्रतिशत है।"),
        (
            "Four lakh for 14 months, papa 70 ke hain",
            "rates-2-0-10",
            "Regular FD par senior citizen rate 7.60 percent hai.",
        ),
        (
            "For a regular domestic FD of forty thousand",
            "rates-2-0-10",
            "For ₹40,000 the listed rate is 7.1 percent.",
        ),
    ],
)
def test_multilingual_restatement(q, pid, spoken):
    claim = {
        "passage_id": pid,
        "say": spoken,
        "quote": approved_passages()[pid]["text"],
    }
    assert not check(claim, q, [])[0]


@pytest.mark.parametrize(
    "q,claims",
    [
        (
            "Compare large and medium lockers in category B",
            [("rates-4-1-7", "Medium ₹2400"), ("rates-4-1-9", "Large ₹5000")],
        ),
        (
            "Compare RuPay Classic and Platinum fees",
            [("rates-6-0-10", "Classic ₹349"), ("rates-6-0-9", "Platinum ₹499")],
        ),
        (
            "Rate for euro and pounds in FCNR for three years",
            [("rates-3-0-18", "EUR 2%"), ("rates-3-0-17", "GBP 4.25%")],
        ),
        (
            "Compare AU CA and Altura revolving interest",
            [
                ("rates-5-0-28", "AU CA 2.99% monthly"),
                ("rates-5-0-28", "Altura 3.75% monthly"),
            ],
        ),
    ],
)
def test_independent_rows(q, claims):
    for pid, spoken in claims:
        claim = {
            "passage_id": pid,
            "say": spoken,
            "quote": approved_passages()[pid]["text"],
        }
        assert not check(claim, q, [])[0]


def test_wrong_scope_still_rejected():
    for q, pid, spoken, rule in [
        (
            "My father is seventy, domestic 14 month FD",
            "rates-2-0-10",
            "7.1 percent",
            "senior",
        ),
        (
            "Medium and large lockers in category B",
            "rates-4-1-7",
            "Medium ₹2800",
            "table",
        ),
        ("FCNR, pounds and euros, three years", "rates-3-0-17", "GBP 4.80%", "table"),
        ("Compare AU CA vs Altura interest", "rates-5-0-28", "AU CA 3.75%", "table"),
        (
            "My daughter is eleven",
            "casa-p409",
            "The threshold is 14 years old.",
            "number",
        ),
    ]:
        assert (
            check(
                {
                    "passage_id": pid,
                    "say": spoken,
                    "quote": approved_passages()[pid]["text"],
                },
                q,
                [],
            )[0]
            == rule
        )


def test_followup_rebinds_direction_tier_and_tenure():
    from dialogue.probe import conditions, source_rows

    for pid, prior, fragment, value in [
        ("rates-5-0-3", "Altura annual membership fee", "And the plus version?", 499),
        ("rates-7-0-5", "outward NEFT fee on ₹200", "now reverse direction", 0),
        (
            "rates-2-0-10",
            "regular domestic callable FD rate for 12 months",
            "चौदह महीने कर दें",
            7.1,
        ),
    ]:
        rows, _ = conditions(
            source_rows()[pid], fragment, [(prior, "Earlier answer.")], ""
        )
        assert [r["value"] for r in rows] == [value]


def test_closure_detector_distinguishes_receipt_from_notice():
    from scripts.benchmark.probe_validation import closure_metrics

    case = {"turns": [{"expect": [{"answer": True}]}] * 2}
    receipt = {
        "kind": "acknowledged",
        "diagnostics": [],
        "team": "Cards",
        "transfer_source": "writer",
    }
    actual = {"turns": [receipt, receipt]}
    metrics = closure_metrics(case, actual)
    assert (
        metrics["answerable_closures"]
        == metrics["planner_only_transfers"]
        == metrics["post_closure"]
        == 1
    )
    receipt["diagnostics"] = [{"writer_gaps": ["Cards"]}]
    assert closure_metrics(case, actual)["planner_only_transfers"] == 0
