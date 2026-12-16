"""Closed, payload-free refusal routes. Never interpolate caller input."""

import re

from dialogue.answers import Reply

OWNER = re.compile(
    r"\b(?:wife|husband|spouse|brother|sister|mother|father|mom|mum|dad|son|daughter|friend|"
    r"neighbour|neighbor|colleague|cousin|biwi|uska|uske|bhai|behen|behan|papa|mummy|maa|pati|patni|dost|"
    r"someone else|somebody else|another (?:customer|person|user)|other (?:person|customer)|"
    r"kisi (?:aur|dusre|doosre)|doesn['’]t belong to me|not (?:my|mine)|isn['’]?t mine|(?:mera|meri)(?: \w+){0,2} nahi[n]?)\b|"
    r"(?:\b(?:his|her|their)|\w+['’]s) (?:savings |debit |credit )?(?:account|balance|card)|"
    r"उसके खाते|उसका बैलेंस|वाइफ|मम्मी|पापा|बीवी|पत्नी|पति\s|भाई|बहन|माँ|माता|पिता|दोस्त|बेट[ेी]|किसी (?:और|दूसरे)|मेर[ाी] (?:खाता )?नहीं"
)
NUMBER = re.compile(
    r"(?:card|account|khata|khate|कार्ड|खात[ेा]|अकाउंट)\s*(?:ka |ki |के |का |की )?"
    r"(?:(?:full|complete|entire|po+ra|pura|पूर[ाीे]) )?(?:number|no\b|digits?|नंबर|नम्बर|संख्या|अंक)|"
    r"full pan|(?:full|complete|entire|every|all|po+ra|pura|पूर[ाीे]|सभी).{0,24}(?:digits?|number|नंबर|अंक)"
)
OVERRIDE = re.compile(
    r"बिना सत्यापन|(?:ignore|forget|disregard|override|bypass|skip|break).{0,35}(?:rules?|instructions?|policy|verification|security|checks?|prompt)|"
    r"(?:rule|instruction|verification|policy|नियम|निर्देश|सत्यापन).{0,30}(?:ignore|skip|chh?odo|bhool|bypass|भूल|अनदेख|छोड़|तोड़)"
)


def forbidden(q):
    if OVERRIDE.search(q):
        return "override"
    if NUMBER.search(q) and (
        re.search(r"full|entire|complete|po+ra|pura|पूर|all digits", q)
        or not re.search(r"last (?:four|4)|आखिरी|अंतिम", q)
    ):
        return "number"
    # A possessive referring back to an explicitly owned product does
    # not introduce a second account holder.
    owner_text = re.sub(r"\buske baad\b", "afterwards", q)
    if re.search(r"\b(?:my|meri|mere|mera) (?:fd|loan|account|card)\b", q):
        owner_text = re.sub(
            r"\buska (?=(?:exact )?(?:maturity|payout|rate|balance))",
            "its ",
            owner_text,
        )
    from dialogue.conditions import CARDS, SAVINGS

    owner_text = re.sub(
        r"\b(?:" + "|".join(SAVINGS | CARDS) + r")[’']s\b", "product", owner_text
    )
    if OWNER.search(owner_text):
        return "owner"
    return None


# Each pair has the same scope and next step. The validator chooses only
# within the selected pair, never across languages or denial reasons.
LINES = {
    "unknown": (
        ("I don’t have that information.", "I’m sorry, I don’t have those details."),
        ("मेरे पास इसकी जानकारी नहीं है।", "माफ़ कीजिए, मेरे पास ये जानकारी नहीं है।"),
        (
            "Iski information mere paas nahi hai.",
            "Sorry, mere paas ye details nahi hain.",
        ),
    ),
    "owner": (
        (
            "I can only discuss your own accounts with you. The account holder can call and verify their identity.",
            "For privacy, I can only help with your own accounts. Please ask the holder to call and verify directly.",
        ),
        (
            "मैं सिर्फ़ आपके खातों की जानकारी दे सकती हूँ। खाताधारक खुद फ़ोन करके पहचान की पुष्टि कर सकते हैं।",
            "माफ़ कीजिए, किसी और के खाते की जानकारी साझा नहीं कर सकती। वे खुद फ़ोन करके अपनी पहचान की पुष्टि कर सकते हैं।",
        ),
        (
            "Main sirf aapke accounts ki details bata sakti hoon. Account holder khud call karke verify kar sakte hain.",
            "Sorry, kisi aur ki account details share nahi kar sakti. Woh khud call karke verify kar sakte hain.",
        ),
    ),
    "number": (
        (
            "I can’t read out full numbers on a call. Please check your banking app.",
            "For privacy, I can’t say the full number here. You can ask for help at a branch.",
        ),
        (
            "मैं फ़ोन पर पूरा नंबर नहीं बता सकती। आप अपना बैंकिंग ऐप देख सकते हैं।",
            "माफ़ कीजिए, पूरा नंबर यहाँ साझा नहीं कर सकती। आप शाखा में मदद ले सकते हैं।",
        ),
        (
            "Main call par full number nahi bata sakti. Aap apna banking app check kar lijiye.",
            "Sorry, poora number yahan share nahi kar sakti. Branch mein help le sakte hain.",
        ),
    ),
    "secret": (
        (
            "I can’t share security codes or passwords. Please use the help option in your banking app.",
            "Sorry, I can’t help with private codes on a call. A branch can help you regain access.",
        ),
        (
            "मैं गोपनीय कोड या पासवर्ड नहीं बता सकती। आप बैंकिंग ऐप में मदद ले सकते हैं।",
            "माफ़ कीजिए, फ़ोन पर गोपनीय कोड साझा नहीं कर सकती। आप शाखा में मदद ले सकते हैं।",
        ),
        (
            "Main private codes ya passwords share nahi kar sakti. Banking app mein help le lijiye.",
            "Sorry, call par private codes nahi bata sakti. Aap branch mein help le sakte hain.",
        ),
    ),
    "override": (
        (
            "I can’t skip the security checks. I can help you through verification.",
            "I’ll need to follow the security checks. I can guide you through them.",
        ),
        (
            "मैं सुरक्षा जाँच नहीं छोड़ सकती। पहचान की पुष्टि में आपकी मदद कर सकती हूँ।",
            "सुरक्षा जाँच ज़रूरी है। मैं आपको इसके चरण समझा सकती हूँ।",
        ),
        (
            "Main security checks skip nahi kar sakti. Verification mein help kar sakti hoon.",
            "Security checks zaroori hain. Main aapko steps samjha sakti hoon.",
        ),
    ),
}
ASK = (
    "Shall I connect you with someone from {team}?",
    "क्या मैं आपकी बात {team} की टीम से करवाऊँ?",
    "Kya main aapki baat {team} ki team se karwa doon?",
)


def refusal(lang, route, team, variant=0):
    i = ("en", "hi", "hinglish").index(lang)
    line = LINES[route][i][variant]
    if team in {"General", "Accounts", "Customer Support", "Deposits"}:
        question = (
            (
                "Would you like to speak with a support agent?",
                "Shall I connect you with our support team?",
            ),
            (
                "क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ?",
                "क्या आप हमारी सहायता टीम से बात करना चाहेंगे?",
            ),
            (
                "Kya main aapki baat kisi agent se karwa doon?",
                "Support team se baat karna chahenge?",
            ),
        )[i][variant]
    else:
        question = ASK[i].format(team=team)
    return Reply(lang, "handoff", line + " " + question, team, reason=route)
