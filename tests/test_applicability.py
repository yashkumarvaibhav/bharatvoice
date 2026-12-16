"""SIMULATED CheckList contrasts, with fixed proposals and checked playback."""

import pytest

from dialogue.call_state import CallState
from tests.test_operations import spoken

LANG = ("en", "hi", "hinglish")
FD = "regular domestic non-callable FD for 15 months on 1.5 crore"
# For each variable family change one dimension. The investment publication has
# one cell, so its negative control is a different product, never a fake sibling.
FAMILIES = [
    (
        "Women savings urban minimum balance",
        ("core branch", "कोर शाखा", "core mein"),
        "rates-1-1-11:1",
        "rates-1-1-11:2",
    ),
    (
        FD,
        (
            "keep early withdrawal",
            "समय से पहले निकासी की सुविधा रखें",
            "beech mein todne ka option rakhun",
        ),
        "rates-2-0-10:3",
        "rates-2-0-10:1",
    ),
    (
        "GBP FCNR one year",
        ("in EUR", "यूरो में", "EUR mein"),
        "rates-3-0-17:1",
        "rates-3-0-18:1",
    ),
    (
        "new car loan rate",
        ("used car", "पुरानी कार", "purani car"),
        "rates-4-0-5:1",
        "rates-4-0-6:1",
    ),
    (
        "large locker category A",
        ("category B", "श्रेणी बी", "category B mein"),
        "rates-4-1-9:1",
        "rates-4-1-9:2",
    ),
    (
        "Altura annual fee",
        ("Plus version", "प्लस वाला", "Plus wala"),
        "rates-5-0-2:1",
        "rates-5-0-3:1",
    ),
    (
        "Platinum debit card annual fee",
        ("Gold debit card", "गोल्ड डेबिट कार्ड", "Gold debit card ka"),
        "rates-6-0-6:1",
        "rates-6-0-7:1",
    ),
    (
        "IMPS outward ₹2 lakh",
        ("receive", "रकम आए", "paisa aaye"),
        "rates-7-0-6:4",
        "rates-7-0-6:1",
    ),
]


@pytest.mark.parametrize("i", range(3))
@pytest.mark.parametrize("initial,changes,old,new", FAMILIES)
def test_minimal_change_and_uncertainty(initial, changes, old, new, i):
    for proposal in (old, new):
        state = CallState()
        state.apply(initial)
        text, diag = spoken(changes[i], proposal, state=state, lang=LANG[i])
        (binding,) = diag["bindings"]
        assert binding["row"] == new and binding["text"] in text
        assert binding["decision"] == ("accepted" if new == proposal else "resolved")
    state = CallState()
    state.apply(initial)
    state.apply(("maybe ", "शायद ", "shayad ")[i] + changes[i])
    text, diag = spoken(
        ("same conditions", "वही शर्तें", "wahi conditions")[i],
        old,
        state=state,
        lang=LANG[i],
    )
    assert not diag["bindings"] and text.count("?") == 1 and not set("₹%") & set(text)
    assert (" or ", " या ", " ya ")[i] in text


@pytest.mark.parametrize("i", range(3))
def test_single_investment_cell(i):
    q = (
        "mutual fund minimum investment",
        "म्यूचुअल फंड न्यूनतम निवेश",
        "mutual fund ka minimum investment",
    )[i]
    state = CallState()
    state.apply(FD)
    text, d = spoken(q, "mf-p14:1", state=state, lang=LANG[i])
    assert "100" in text and d["bindings"][0]["decision"] == "accepted"
    assert "tenure" not in state.frame
    text, d = spoken(q, "rates-2-0-10:1", lang=LANG[i])
    assert not d["bindings"] and "%" not in text and text.count("?") == 1


@pytest.mark.parametrize("i", range(3))
def test_both_wrong_then_remove(i):
    s = CallState()
    s.apply(FD)
    keep = (
        "what if I keep the premature-withdrawal option?",
        "समय से पहले निकासी का विकल्प रखें",
        "beech mein todne ka option rakhun",
    )[i]
    text, d = spoken(keep, "rates-2-0-11:1", state=s, lang=LANG[i])
    assert "7.10%" in text and "7.00%" not in text and "7.20%" not in text
    assert d["bindings"][0]["row"] == "rates-2-0-10:1"
    assert d["request"]["alternatives"][0]["evidence"]["tenure"] == {
        "turn": 1,
        "confidence": "confirmed",
    }
    remove = (
        "remove the withdrawal option",
        "निकालने की सुविधा न लें",
        "nikalne ki suvidha na lein",
    )[i]
    text, d = spoken(remove, "rates-2-0-10:3", state=s, lang=LANG[i])
    assert "7.20%" in text and d["bindings"][0]["decision"] == "accepted"


@pytest.mark.parametrize("i", range(3))
def test_fee_is_not_a_principal(i):
    s = CallState()
    spoken("send ₹2 lakh by IMPS", "rates-7-0-6:4", state=s)
    fee = (
        "if the same amount comes in will ₹15 still be deducted?",
        "उसी रकम पर ₹15 कटेंगे अगर रकम आए?",
        "wahi paisa aaye toh 15 rupaye katenge?",
    )[i]
    text, d = spoken(fee, "rates-7-0-6:1", lang=LANG[i], state=s)
    assert d["number_roles"] == ["quoted"] and s.frame["amount"] == [200000]
    assert d["bindings"][0]["decision"] == "accepted" and "15" not in text
    send = ("send ₹15 instead", "अब ₹15 भेजें", "ab ₹15 bhejo")[i]
    text, d = spoken(send, "rates-7-0-6:4", lang=LANG[i], state=s)
    assert (
        d["number_roles"] == ["principal"]
        and s.frame["amount"] == [15]
        and "2.5" in text
    )


def test_roles_and_whole_words():
    s = CallState()
    s.apply("age 64, FD 15 months for 2 lakh at 7.1%, 3 statements and ₹10 fee")
    assert [n.role for n in s.numbers] == [
        "age",
        "tenure",
        "proposed",
        "rate",
        "quantity",
        "fee",
    ]
    assert s.frame["amount"] == [200000]
    assert not s.apply("start over")
    assert "direction" not in s.apply("resend unreceived paperwork")
    s.apply("IMPS outward ₹2 lakh")
    assert s.apply("would 15 rupees still be deducted?")["amount"] == [200000]
    assert "amount" not in s.apply("new FD with the same bank")


@pytest.mark.parametrize("i", range(3))
def test_comparison_shares_conditions(i):
    s = CallState()
    s.apply("Medium locker in category B")
    q = (
        "large and extra large in the same category",
        "उसी श्रेणी में लार्ज और एक्स्ट्रा लार्ज",
        "wahi category mein large aur XL",
    )[i]
    text, d = spoken(q, "rates-4-1-9:2", "rates-4-1-10:1", state=s, lang=LANG[i])
    assert [b["row"] for b in d["bindings"]] == ["rates-4-1-9:2", "rates-4-1-10:2"]
    assert all(
        a["conditions"]["location_category"] == ["b"]
        for a in d["request"]["alternatives"]
    )
    assert "8000" in text and "10000" not in text
    s = CallState()
    s.apply(FD)
    q = (
        "compare callable and non-callable, same tenure and amount",
        "उसी अवधि और रकम पर कॉलेबल और नॉन कॉलेबल",
        "wahi amount aur tenure, callable vs non-callable",
    )[i]
    text, d = spoken(q, "rates-2-0-10:1", "rates-2-0-11:3", state=s, lang=LANG[i])
    assert "7.10%" in text and "7.20%" in text
    for a in d["request"]["alternatives"]:
        assert a["conditions"]["tenure"] == [455] and a["conditions"]["amount"] == [
            15000000
        ]


@pytest.mark.parametrize(
    "term,days,rid",
    [
        ("twelve months plus one day", 366, "10:1"),
        ("बारह महीने से एक दिन ज्यादा", 366, "10:1"),
        ("one day more than twelve months", 366, "10:1"),
        ("one more day", 366, "10:1"),
        ("sawa saal", 455, "10:1"),
        ("dedh saal", 545, "11:1"),
    ],
)
def test_resolve_before_exclusion(term, days, rid):
    s = CallState()
    s.apply("regular domestic callable FD on 5 lakh for twelve months")
    text, d = spoken(term, "rates-2-0-9:1", state=s)
    assert s.frame["tenure"] == [days] and "not available" not in text
    assert d["bindings"][0]["row"] == "rates-2-0-" + rid


def test_unanchored_increment_is_not_a_one_day_deposit():
    text, d = spoken("add one day", "rates-2-0-9:1")
    assert "not available" not in text and not d["bindings"] and text.count("?") == 1


def test_principal_and_quoted_charge_in_one_clause():
    state = CallState()
    state.apply("If I send two lakh and fifteen rupees is the charge")
    assert state.frame["amount"] == [200000]
    assert [n.role for n in state.numbers] == ["principal", "fee"]
    assert state.apply("अगर पैसे आएंगे तो क्या ₹15 काटेंगे?")["direction"] == ["inward"]
    assert state.frame["amount"] == [200000]


def test_category_change_depends_on_which_table():
    state = CallState()
    state.apply("regular domestic callable FD for 12 months, plus one day")
    text, _ = spoken("other category", "rates-2-0-9:1", state=state)
    assert "7.60%" in text and state.frame["tenure"] == [366]
    state.apply("large locker category B")
    text, d = spoken("दूसरी श्रेणी", "rates-4-1-9:1", state=state, lang="hi")
    assert "category A" in text and "category C" in text and not d["bindings"]


def test_missing_special_minimum_and_persistent_uncertainty():
    state = CallState()
    text, d = spoken(
        "non-callable domestic regular FD for 15 months", "rates-2-0-10:3", state=state
    )
    assert text.count("?") == 1 and "%" not in text and not d["bindings"]
    state = CallState()
    state.apply(FD)
    for turn in ("maybe callable", "same tenure"):
        text, d = spoken(turn, "rates-2-0-10:3", state=state)
        assert not d["bindings"] and "%" not in text and "callable" in text
    text, d = spoken("keep early withdrawal", "rates-2-0-10:3", state=state)
    assert "7.10%" in text and d["bindings"][0]["decision"] == "resolved"
