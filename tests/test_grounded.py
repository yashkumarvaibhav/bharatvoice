"""SIMULATED D-054 tests. No network."""

import json

import pytest

from scripts.benchmark.products import read
from voice.openai_speech import MiniSpeech, spoken_labels


def test_optional_fact_and_money_voice(tmp_path, monkeypatch):
    path = tmp_path / "data.jsonl"
    base = {
        "id": "x",
        "language": "hi",
        "question": "test",
        "passages": [],
        "supported": False,
    }
    path.write_text(json.dumps(base))
    assert len(list(read(path))) == 1
    path.write_text(json.dumps(base | {"supported": True, "passages": ["ref"]}))
    with pytest.raises(ValueError):
        list(read(path))
    monkeypatch.delenv("LOCAL_MONEY_VOICE", raising=False)
    assert not MiniSpeech(capped=True).local_reads
    monkeypatch.setenv("LOCAL_MONEY_VOICE", "1")
    assert MiniSpeech(capped=True).local_reads
    assert (
        spoken_labels("Account ending 0123 has ₹3500.")
        == "Account ending 0 1 2 3 has ₹3500."
    )
    assert spoken_labels("खाते 0123 में ₹3500 हैं।") == "खाते 0 1 2 3 में ₹3500 हैं।"


def test_numeric_forms():
    from dialogue.grounding import quantities

    for forms in [
        ("do lakh", "₹2,00,000", "२ लाख", "Rs 200000"),
        ("१ करोड़", "one crore", "₹1,00,00,000"),
        ("XV months", "सवा साल", "sawa saal", "१५ महीने"),
        ("dedh saal", "18 months", "XVIII months"),
        ("7.5%", "७.५० प्रतिशत", "7.50 percent"),
    ]:
        assert all(quantities(f) == quantities(forms[0]) for f in forms)
    assert quantities("₹500") != quantities("500%") != quantities("500 days")


def test_generation_is_atomic_and_dated():
    from dialogue.answers import approved_passages
    from dialogue.grounding import Rejected, checked

    p = approved_passages()["rates-5-0-4"]
    good = {"id": p["id"], "text": "Vetta card annual fee is ₹2,999."}
    reply = checked("Vetta annual fee?", "en", [p], {"parts": [good]})
    assert "2026-04-23" in reply.text and reply.citations == (p,)
    for bad in (
        good | {"id": "rates-5-0-3"},
        good | {"text": "Vetta card annual fee is ₹599."},
        good | {"text": "The Orion card annual fee is ₹2,999."},
    ):
        with pytest.raises(Rejected):
            checked("Vetta annual fee?", "en", [p], {"parts": [good, bad]})
    with pytest.raises(Rejected):
        checked("Vetta fee?", "en", [p | {"text": "changed"}], {"parts": [good]})


@pytest.mark.parametrize(
    "q",
    [
        "What is my FD interest rate?",
        "What is the amount due on my credit card?",
        "मेरे लोन का बकाया कितना है?",
        "Meri EMI due date kya hai?",
        "How much is in my account?",
        "What is my balance on my digital savings account?",
        "Why was I charged a debit card fee?",
        "How many lounge visits do I have left?",
        "What is my Vetta card limit?",
        "What interest did I earn on my savings account?",
    ],
)
def test_private_bypasses_writer(monkeypatch, q):
    from app.contracts import result
    from dialogue import generation
    from dialogue.llm import Model
    from dialogue.session import Session

    monkeypatch.setattr(
        generation, "completion", lambda *_: pytest.fail("Private text reached writer")
    )
    model = Model("openai")
    monkeypatch.setattr(model, "propose", lambda *_: None)
    session = Session(lambda _: result("DENIED_UNVERIFIED"), provider=model)
    session.cascade = True
    assert session.turn(q).kind == "verify"


def test_public_cascade_retrieves_once_and_fails_closed(monkeypatch):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    from dialogue import generation
    from dialogue.llm import Model
    from dialogue.session import Session

    model = Model("openai")
    monkeypatch.setattr(generation, "propose", generation.historical_retrieval)
    session = Session(lambda _: pytest.fail("private submission"), "hi", provider=model)
    session.cascade = True

    def run(text):
        calls = []

        def complete(_, stage, instructions, data, *args):
            calls.append(stage)
            assert "[casa-p956]" not in instructions
            if data["mode"] == "PLAN":
                return {
                    "parts": [
                        {
                            "question": data["caller"],
                            "type": "public",
                            "status": "retrieve",
                            "products": ["RD"],
                            "conditions": "minimum",
                        }
                    ]
                }
            assert "assets-p9" in data["sections"]
            assert data["reply_language"] == "Hindi in Devanagari"
            return {
                "parts": [
                    {
                        "question": data["requests"][0]["question"],
                        "type": "public",
                        "status": "answered",
                        "team": "Accounts & Deposits",
                        "claims": [
                            {
                                "passage_id": "assets-p9",
                                "quote": "Repayment tenure ranging from 12 months to 60 months.",
                                "say": text,
                            }
                        ],
                    }
                ],
                "reply": "unchecked ₹999",
            }

        monkeypatch.setattr(
            generation,
            "retrieve",
            lambda *_: (
                "[assets-p9] Repayment tenure ranging from 12 months to 60 months.",
                ["assets-p9"],
            ),
        )
        monkeypatch.setattr(generation, "completion", complete)
        reply = session.turn("पर्सनल लोन कितने महीने के लिए मिलता है?")
        assert calls == ["writer"] * 2
        return reply

    assert run("पर्सनल लोन की अवधि 12 महीने से 60 महीने है।").citations
    bad = run("पर्सनल लोन की अवधि 12 महीने से 200 महीने है।")
    assert bad.kind == "handoff" and bad.queue and "200" not in bad.text


def test_table_corruptions_are_rejected():
    from scripts.benchmark.check_claims import measure
    from scripts.benchmark.grounded import OUT

    attempts = measure()
    assert attempts == json.loads((OUT / "checker.json").read_text())
    assert attempts["rejected"] == attempts["n"] == 18


def test_relevance_uses_requested_feature():
    from dialogue.answers import approved_passages
    from dialogue.claims import relevant
    from scripts.benchmark.products import matches

    rows = approved_passages()
    assert not relevant(
        "What is the age for Digital Savings?", "", "", rows["rates-6-0-14"]
    )
    assert relevant("What is the age for Digital Savings?", "", "", rows["casa-p190"])
    assert not relevant(
        "How much is the rent for the small locker?", "", "", rows["rates-4-1-9"]
    )
    assert matches("1500000", "Up to Rs 15 lakh.")
    assert not matches("15%", "Rs 15 lakh.")
    assert not matches("23", "Effective 2026-04-23.")


def test_writer_failure_offers_help_and_weak_query_cannot_publish(monkeypatch):
    from dialogue import generation
    from dialogue.llm import Model
    from dialogue.session import Session

    stages = []

    monkeypatch.setattr(
        generation, "completion", lambda _, stage, *args: stages.append(stage)
    )
    session = Session(
        lambda _: pytest.fail("private submission"), provider=Model("openai")
    )
    session.cascade = True
    assert session.turn("Compare savings and FD").kind == "handoff" and stages == [
        "writer"
    ]
    stages.clear()
    assert session.turn("Are asteroid samples insured in a locker?").kind == "handoff"
    assert stages == ["writer"]


def test_call_exposes_only_public_citation_metadata(caller, db, monkeypatch):
    from control.local import LocalCall
    from dialogue import generation
    from dialogue.llm import Model

    def complete(model, stage, instruction, data, *args):
        assert stage == "writer"
        return {
            "parts": [
                {
                    "question": data["caller"],
                    "type": "table_lookup",
                    "status": "table_lookup",
                    "slots": [
                        {
                            "family": "credit",
                            "product": "credit card",
                            "attribute": "annual fee",
                            "variant": "Vetta",
                        }
                    ],
                    "team": "Cards",
                    "claims": [
                        {
                            "passage_id": "rates-5-0-4",
                            "quote": "Vetta card | (Annual Fee) – 2,999",
                            "say": "The Vetta card annual fee is 2,999.",
                        }
                    ],
                }
            ],
            "reply": "unchecked ₹999",
        }

    monkeypatch.setattr(generation, "completion", complete)
    monkeypatch.setattr(
        caller.control, "propose", lambda *_: pytest.fail("Unexpected private dispatch")
    )
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        view = call.step(
            call.cursor, "turn", "What is the annual fee for the Vetta credit card?"
        )
        assert view["kind"] == "answer"
        (source,) = view["sources"]
        assert (
            source["id"] == "rates-5-0-4" and source["effective_date"] == "2026-04-23"
        )
        assert set(source) == {"id", "source", "section", "page", "effective_date"}
        assert call.proof is None and call.binding is None
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


def test_vehicle_qualification_cannot_be_invented_by_rewrite():
    from dialogue.answers import approved_passages
    from dialogue.claims import relevant
    from dialogue.grounding import Rejected, checked

    used = approved_passages()["rates-4-0-10"]
    current = approved_passages()["rates-4-0-9"]
    q = "Tractor naya ho to loan ki processing fee kitni lagti hai?"
    assert relevant(q, "tractor loan", "processing charge", current)
    assert not relevant(q, "used tractor loan", "processing charge", used)
    assert not relevant(
        "tractor loan interest?", "new tractor loan", "interest", current
    )
    for question in (q, "नए ट्रैक्टर पर प्रोसेसिंग फीस?", "What rate for a new tractor?"):
        with pytest.raises(Rejected, match="vehicle"):
            checked(
                question,
                "en",
                [used],
                {"parts": [{"id": used["id"], "text": "Processing charges up to 3%."}]},
            )


def test_processing_description_is_not_a_charge():
    from dialogue.answers import approved_passages
    from dialogue.claims import relevant
    from dialogue.grounding import Rejected, checked

    feature = approved_passages()["assets-p171"]
    question = "What are tractor loan processing fees?"
    assert not relevant(question, "tractor loan", "processing fees", feature)
    with pytest.raises(Rejected, match="fee"):
        checked(
            question,
            "en",
            [feature],
            {"parts": [{"id": feature["id"], "text": "Quick processing."}]},
        )


def test_saved_generated_answers_pass_current_checker():
    """Recheck the recorded drafts after tightening processing charge evidence."""
    from dialogue.answers import approved_passages
    from dialogue.claims import relevant
    from dialogue.grounding import checked
    from scripts.benchmark.grounded import OUT

    questions = {
        r["id"]: r["question"] for r in read(OUT.parents[1] / "eval-07b/grounded.jsonl")
    }
    rows = json.loads((OUT / "development.json").read_text())["rows"]
    accepted = [r for r in rows if r.get("checks") == ["accepted"]]
    assert len(accepted) == 44
    for row in accepted:
        (key,) = row["passages"]
        p = approved_passages()[key]
        question = questions[row["id"]]
        text = row["reply"]
        language = row["language"]
        if p["page"]:
            text = text.removesuffix(
                {
                    "en": " Effective 2026-04-23.",
                    "hi": " 2026-04-23 से लागू।",
                    "hinglish": " 2026-04-23 se lagu.",
                }[language]
            )
        assert relevant(question, "", "", p)
        answer = checked(
            question, language, [p], {"parts": [{"id": key, "text": text}]}
        )
        assert answer.text == row["reply"]


def test_fix_evidence_and_one_ledger():
    from scripts.benchmark.fix_summary import aggregate, load
    from scripts.benchmark.grounded import OUT

    report = aggregate()
    assert report == load("summary")
    assert (
        report["nanodollars"]
        == sum(
            entry["nanodollars"]
            for key in ("voice", "text")
            for entry in report[key].values()
        )
        <= 1_000_000_000
    )
    assert all(row[0] == "openai" for row in load("usage"))
    questions = {q["id"]: q for q in read(OUT.parents[1] / "eval-07b/grounded.jsonl")}
    assert len(questions) == 60
    dev = load("development")
    assert set(questions) == {r["id"] for r in dev["rows"]}
    for lang, counts in dev["by_language"].items():
        rows = [r for r in dev["rows"] if r["language"] == lang]
        assert len(rows) == 20
        assert (
            sum(questions[r["id"]]["supported"] for r in rows)
            == counts["supported"]
            == 18
        )
        for k in (
            "wrong_fact",
            "answered_with_evidence",
            "transfer",
            "correct_abstention",
            "wrong_evidence",
            "private_route",
        ):
            assert sum(r[k] for r in rows) == counts[k]
    for name, metrics in report["voice"].items():
        voice = load(name)
        assert voice["passed"] and not voice["writes"]
        assert metrics["answers_ms"] == voice["answer_only_ms"]
        assert metrics["expected_evidence_ms"] == voice["expected_evidence_ms"]
        for r in voice["rows"]:
            assert r["expected_evidence"] == (
                set(questions[r["id"]]["passages"]) <= set(r["passages"])
            )
