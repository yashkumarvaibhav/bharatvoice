"""Focused public questions over the pinned publication. No bank or model access."""

import os
import re
from dataclasses import dataclass, field

from dialogue.accessibility import simple_answers
from dialogue.answers import Reply, approved, approved_passages
from dialogue.bound import index
from dialogue.cache_writer import public_only
from dialogue.call_state import update
from dialogue.material import lookup
from dialogue.queries import Term
from dialogue.questions import ACTION, URGENT, split
from dialogue.row_speech import choose, sentence
from kb.rate_table import key
from kb.search import DATE


@dataclass
class Context:
    """Only consecutive public turns may supply missing terms."""

    family: str = ""
    slots: dict = field(default_factory=dict)
    sources: tuple = ()


def cited(lang, text, ids, *, kind="answer", queue=None):
    passages = approved_passages()
    sources = tuple(passages[i] for i in dict.fromkeys(ids))
    if not all(
        p["source"] and p["section"] and (not p["page"] or p["effective_date"] == DATE)
        for p in sources
    ):
        raise ValueError("invalid publication")
    return Reply(lang, kind, text, queue, sources)


def savings(q, lang, old, new, fresh):
    follow = old.family == "savings"
    if not (
        re.search(
            r"minimum (?:account )?balance|(?:monthly|quarterly) average balance|average (?:monthly|quarterly) balance|औसत मासिक|न्यूनतम (?:शेष|बैलेंस)|kam se kam balance|\bamb\b|\baqb\b",
            q,
        )
        or follow
        and (
            fresh.get("variants")
            or fresh.get("location_category")
            or re.search("both|दोनों|dono", q)
        )
    ):
        return
    if set(fresh.get("products", ())) - {"savings"} or re.search(
        r"interest|shortfall|penalt|charge|fee|waive|salary|current|nri|nre|nro|शुल्क|जुर्माना|ब्याज|वेतन",
        q,
    ):
        return
    variants = fresh.get("variants") or (old.slots.get("variants") if follow else None)
    places = fresh.get("location_category") or (
        old.slots.get("places") if follow else None
    )
    if re.search(r"both (?:places|locations|branches)|दोनों जगह|dono jagah", q) or (
        follow and q.strip(" ?.।") in ("both", "dono", "दोनों")
    ):
        places = ["urban", "core"]
    new.family = "savings"
    new.slots = {"variants": variants, "places": places}
    if not variants:
        return Reply(
            lang,
            "clarify",
            choose(
                lang,
                "Which savings account variant do you mean, and is the branch Urban or Core?",
                "बचत खाते का कौन सा प्रकार है और शाखा Urban है या Core?",
                "Savings account ka kaunsa variant hai aur branch Urban hai ya Core?",
            ),
        )
    rows = [
        r
        for r in index()[0].values()
        if r["product"] == "savings"
        and r["attribute"] == "minimum balance"
        and r["conditions"].get("residency") == "domestic"
        and key(r["variant"]) in variants
    ]
    if {key(r["variant"]) for r in rows} != set(variants):
        new.family = ""
        return
    if (
        follow
        and not places
        and len({r["value"] for r in rows}) > 1
        and len(variants) == 1
    ):
        return Reply(
            lang,
            "clarify",
            choose(
                lang,
                "Is the branch Urban or Core?",
                "शाखा Urban है या Core?",
                "Branch Urban hai ya Core?",
            ),
        )
    if not follow and not places and len(variants) == 1:
        # A standalone named variant can give both prices via the normal lookup.
        new.family = ""
        return
    # Keep both locations in comparisons and explicitly name the averaging basis.
    lines = []
    for r in rows:
        if (
            places
            and r["conditions"]["location_category"] not in places
            and len({v["value"] for v in rows}) > 1
        ):
            continue
        text = sentence(r, lang)
        if simple_answers.get():
            text = text.replace(
                "AMB",
                choose(
                    lang,
                    "average each month (AMB)",
                    "हर महीने का औसत (AMB)",
                    "har mahine ka average (AMB)",
                ),
            ).replace(
                "AQB",
                choose(
                    lang,
                    "average each quarter (AQB)",
                    "हर तिमाही का औसत (AQB)",
                    "har quarter ka average (AQB)",
                ),
            )
        lines.append(text)
    if not lines:
        return
    return cited(
        lang, " ".join(lines), ["rates-1-1-2", *(r["source_passages"][0] for r in rows)]
    )


ASK = {
    "amount": ("deposit amount", "जमा राशि", "deposit amount"),
    "residency": (
        "residency (domestic, NRE or NRO)",
        "निवास श्रेणी (घरेलू, NRE या NRO)",
        "residency (domestic, NRE ya NRO)",
    ),
    "customer_category": (
        "regular or senior citizen category",
        "सामान्य या वरिष्ठ नागरिक श्रेणी",
        "regular ya senior citizen category",
    ),
    "tenure": (
        "one tenure in days, months or years",
        "एक अवधि, दिन, महीने या साल में",
        "ek tenure, din, mahine ya saal mein",
    ),
    "callable": (
        "callable or non-callable",
        "कॉलेबल या नॉन-कॉलेबल",
        "callable ya non-callable",
    ),
}


def deposits(q, lang, old, new, fresh):
    fd = re.search(r"\bfd\b|fixed deposit|एफडी|सावधि जमा", q)
    if (
        fd
        and re.search("premature|early (?:closure|withdrawal)|समय से पहले", q)
        and re.search("penalt|charges?|fees?|शुल्क|जुर्माना", q)
    ):
        return cited(
            lang,
            choose(
                lang,
                "I won't close the FD. The terms mention premature withdrawal penalties but give no amount or formula.",
                "मैं एफडी बंद नहीं करूँगी। शर्तों में समय से पहले निकासी के जुर्माने का ज़िक्र है, रकम या गणना का तरीका नहीं।",
                "Main FD band nahi karungi. Premature withdrawal penalty ka zikr hai, amount ya formula nahi diya hai.",
            ),
            ["casa-p996"],
            queue="Accounts & Deposits",
        )
    if set(fresh.get("products", ())) - {"fd"} or re.search(
        r"withdraw|payout|matur|renew|tax|interest earned|earnings|penalt|charge|overdraft|fcnr|green|planet|loan|\brd\b|usd|eur|gbp|cad|निकासी|परिपक्व",
        q,
    ):
        return
    start = (
        fd
        and re.search(r"options?|best|current(?:ly)?|senior|वरिष्ठ|सबसे अच्छ|विकल्प", q)
        and re.search(r"options?|rates?|interest|ब्याज|दर|विकल्प", q)
    )
    follow = (
        old.family == "fd"
        and not start
        and not re.search(r"\b(?:new|another|different) (?:fd|deposit)\b|नई एफडी", q)
    )
    if not (
        start
        or follow
        and (set(fresh) & ASK.keys() or re.search(r"nri|निवासी|first|second|third", q))
    ):
        return
    if re.search(r"non[- ]?resident|\bnri\b|अनिवासी", q) and not re.search(
        "nre|nro", q
    ):
        fresh["residency"] = []
    elif re.search("भारत में (?:निवासी|रहत)|भारतीय निवासी|^निवासी", q):
        fresh["residency"] = ["domestic"]
    slots = old.slots.copy() if follow else {}
    if "options" in slots:
        slots["options"] = slots["options"].copy()
    # Keep explicit alternatives unresolved until the caller selects one.
    options = slots.setdefault("options", {})
    for name, ordinal in (("first", 0), ("second", 1), ("third", 2)):
        if len(options) == 1 and re.fullmatch(
            r"(?:the )?(?:" + name + r")(?: one)?[.?!]*", q
        ):
            dim, choices = next(iter(options.items()))
            if ordinal < len(choices):
                fresh[dim] = [choices[ordinal]]
    for field_name in ASK:
        if field_name in fresh:
            values = fresh[field_name]
            slots[field_name] = values[0] if len(values) == 1 else None
            if len(values) > 1:
                options[field_name] = values
            else:
                options.pop(field_name, None)
    new.family, new.slots = "fd", slots
    missing = [k for k in ASK if slots.get(k) is None]
    # Below the non-callable threshold a callable quote is the only basis.
    if "callable" not in slots and (slots.get("amount") or 0) < 10_001_000:
        missing.remove("callable")
    intro = choose(
        lang,
        "Standard FD terms are 7 days to 10 years, starting at ₹1,000.",
        "सामान्य एफडी ₹1,000 से, 7 दिन से 10 साल तक की है।",
        "Standard FD ₹1,000 se, 7 din se 10 saal tak hai.",
    )
    if simple_answers.get():
        intro = choose(
            lang,
            "Start with at least ₹1,000. The FD can run from 7 days to 10 years.",
            "कम से कम ₹1,000 जमा करें। एफडी 7 दिन से 10 साल तक की हो सकती है।",
            "Minimum ₹1,000 hai. FD 7 din se 10 saal tak ho sakti hai.",
        )
    ids = ["casa-p948", "casa-p949"]
    if missing:
        fields = ", ".join(choose(lang, *ASK[k]) for k in missing)
        return cited(
            lang,
            intro
            + " "
            + choose(
                lang,
                f"Could you specify {fields}?",
                f"कृपया बताइए, {fields}?",
                f"Please batayein, {fields}?",
            ),
            ids,
            kind="clarify",
        )
    member = {k: v for k, v in slots.items() if k in ASK} | {
        "tenure": Term(0, slots["tenure"]),
        "callable": slots.get("callable", True),
    }
    match = lookup("deposit", "rate", member)
    if len(match.applicable) != 1:
        return cited(
            lang,
            choose(
                lang,
                "I can't confirm a matching FD rate for those conditions.",
                "इन शर्तों के लिए एफडी दर की पुष्टि नहीं कर सकती।",
                "In conditions ke liye FD rate confirm nahi kar sakti.",
            ),
            ids + list(match.sources),
            queue="Accounts & Deposits",
        )
    if slots["customer_category"] == "senior":
        ids.append("casa-p988")
        intro += " " + choose(
            lang,
            "Senior terms are for ages 60 and above.",
            "वरिष्ठ श्रेणी 60 साल या अधिक उम्र के लिए है।",
            "Senior category 60 saal ya zyada ke liye hai.",
        )
    notice = choose(
        lang,
        "Published 23 April 2026. I can't guarantee today's best rate.",
        "23 अप्रैल 2026 की दर है। आज की सबसे अच्छी दर की गारंटी नहीं है।",
        "23 April 2026 ki rate hai. Aaj ki best rate guaranteed nahi hai.",
    )
    return cited(
        lang,
        " ".join([intro, sentence(match.applicable[0], lang), notice]),
        ids + list(match.sources),
    )


def resolve(caller, lang, old, new):
    q = public_only(caller, planning=True)
    if (
        not q
        or os.getenv("BV_STRUCTURED_QUERIES", "1") == "0"
        or (
            len(spans := split(q)) > 1
            and (not (trade_terms(q) or each_fee(q)) or any(s.private for s in spans))
        )
        or ACTION.search(q)
        or URGENT.search(q)
        or len(q) > 300
        or re.search(
            r"outstanding|account balance|available balance|my balance|my (?:existing )?fd|ending|statement of|transaction history|बकाया|मेरी एफडी|मेरे खाते|balance bata|credit limit|मेरा बैलेंस",
            q,
        )
        or not approved()
    ):
        return
    if lang == "en":
        from dialogue.regional_terms import bundle

        if fixed := bundle(q):
            return fixed
    fresh = update({}, q)
    return (
        savings(q, lang, old, new, fresh)
        or deposits(q, lang, old, new, fresh)
        or card_terms(q, lang, old, new, fresh)
        or product_facts(q, lang, old, new, fresh)
    )


def possessive_markup(q, lang, old, new):
    """Resolve a product pronoun only when a checked local reply is available."""
    from dialogue.conditions import CARDS

    if (
        "rates-5-0-32" in old.sources
        and set(q.split()) & CARDS
        and re.search(r"\buska\b", q)
        and not re.search(
            r"balance|account|bill|payment|his |her |bhai|friend|ending|due|statement|limit",
            q,
        )
    ):
        return resolve(q, lang, old, new)


def card_terms(q, lang, old, new, fresh):
    from dialogue.calculation import compare

    if set(fresh.get("products", ())) - {"credit card"} or re.search(
        r"interest|redemption|reward|cashback|waiv|debit|lounge|\d", q
    ):
        return
    forex = re.search(r"forex|foreign currency|markup|विदेशी मुद्रा", q)
    names = fresh.get("variants", [])
    if not names and old.family != "markup" and not forex:
        return
    fees = [
        r
        for r in index()[0].values()
        if r["product"] == "credit card"
        and r["attribute"] in ("joining fee", "annual fee")
    ]
    if len(names) == 2 and each_fee(q):
        selected_fees = [
            r
            for r in fees
            if key(r["variant"]) in names
            and r["unit"] == "INR"
            and type(r["value"]) is int
            and not re.search(
                "tax|gst|custom|monthly", r["display_text"], re.IGNORECASE
            )
        ]
        if (
            len(selected_fees) == 2
            and {r["attribute"] for r in selected_fees} == {"annual fee", "joining fee"}
            and all(
                re.search(
                    r"\b"
                    + re.escape(key(r["variant"]))
                    + r" (?:card )?"
                    + (
                        "joining"
                        if r["attribute"] == "joining fee"
                        else "(?:annual|renewal)"
                    ),
                    q,
                )
                for r in selected_fees
            )
        ):
            total = sum(r["value"] for r in selected_fees)
            lines = [sentence(r, lang) for r in selected_fees]
            lines.append(
                choose(
                    lang,
                    f"One charge of each totals ₹{total}.",
                    f"एक-एक शुल्क का कुल ₹{total} है।",
                    f"Ek ek baar ka total ₹{total} hai.",
                )
            )
            return cited(
                lang, " ".join(lines), [r["source_passages"][0] for r in selected_fees]
            )
    prior = [r for r in fees if r["source_passages"][0] in old.sources]
    pair = (
        old.slots.get("cards", [])
        if old.family == "markup"
        else [key(r["variant"]) for r in prior]
    )
    if (
        forex
        and len(pair) == 2
        and not names
        and re.search(r"\b(?:that|us|its|uska)\b|उस कार्ड", q)
    ):
        new.family = "markup"
        new.slots = {"cards": pair}
        options = " / ".join(name.upper() for name in pair)
        return Reply(
            lang,
            "clarify",
            choose(
                lang,
                f"Which card for the forex markup, {options}?",
                f"किस कार्ड का फॉरेक्स मार्कअप, {options}?",
                f"Kis card ka forex markup, {options}?",
            ),
        )
    selected = names
    extra = []
    if (
        old.family == "markup"
        and not names
        and re.search(r"one[ -]time|joining|ek (?:hi )?baar|एक बार", q)
    ):
        extra = [
            r
            for r in fees
            if key(r["variant"]) in pair and r["attribute"] == "joining fee"
        ]
        if len(extra) != 1:
            return
        selected = [key(extra[0]["variant"])]
    elif (
        old.family == "markup"
        and len(pair) == 2
        and not names
        and re.search(r"points?|cheaper|difference|farak|फर्क|सस्ता", q)
    ):
        selected = pair
    elif (
        names
        and old.family == "markup"
        and re.search(r"free|मुफ़्त", q)
        and re.search(r"percent|markup|forex|प्रतिशत", q)
    ):
        extra = [
            r
            for r in fees
            if key(r["variant"]) in names
            and "lifetime free" in r["display_text"].lower()
        ]
        if len(extra) != len(names):
            return
    elif (
        old.family == "markup"
        and len(names) == 1
        and names[0] in pair
        and key(q.strip(" ?.।")) == names[0]
    ):
        selected = names
    elif forex and len(pair) == 1 and not names and not re.search("both|dono|दोनों", q):
        selected = pair
    else:
        return
    rows = [r for r in index()[1]["rates-5-0-32"] if key(r["variant"]) in selected]
    if not selected or len(rows) != len(selected):
        return
    new.family = "markup"
    new.slots = {"cards": list(dict.fromkeys(pair + selected))[-2:]}
    lines = [sentence(r, lang) for r in extra]
    for r in rows:
        name = r["variant"]
        percent = f"{r['value']}%"
        lines.append(
            choose(
                lang,
                f"{name} forex markup is {percent}.",
                f"{name} का फॉरेक्स मार्कअप {percent} है।",
                f"{name} ka forex markup {percent} hai.",
            )
        )
    if len(rows) == 2:
        lines.append(compare(rows, q, lang, "difference"))
    return cited(lang, " ".join(lines), [r["source_passages"][0] for r in extra + rows])


def product_facts(q, lang, old, new, fresh):
    if (
        "rates-5-0-27" in old.sources
        and re.search("waiv|exception|zero fee|छूट", q)
        and re.search("other|which|कौन", q)
        and not re.search("forex|annual|joining|late|emi", q)
    ):
        return cited(
            lang,
            choose(
                lang,
                "Only Zenith+ and Traverse (NRI) have zero cash withdrawal fees. Other credit cards pay the higher of 2.5% of the withdrawal or ₹500.",
                "केवल Zenith+ और Traverse (NRI) पर नकद निकासी शुल्क शून्य है। अन्य क्रेडिट कार्ड पर निकासी का 2.5% या ₹500, जो अधिक हो, लगता है।",
                "Sirf Zenith+ aur Traverse (NRI) par cash withdrawal free hai. Baaki credit cards par withdrawal ka 2.5% ya ₹500, jo zyada ho, lagta hai.",
            ),
            ["rates-5-0-27"],
        )

    if (
        re.search(r"\brtgs\b", q)
        and re.search("recipient|receiver|inward", q)
        and re.search("sender|outward", q)
        and not re.search(r"imps|neft|waiv|\d|free quota", q)
    ):
        return cited(
            lang,
            choose(
                lang,
                "Inward RTGS is free. Outward RTGS costs ₹10 per transaction.",
                "आने वाले RTGS पर शुल्क नहीं है। भेजने पर ₹10 प्रति लेनदेन हैं।",
                "Inward RTGS free hai. Outward RTGS ka charge ₹10 per transaction hai.",
            ),
            ["rates-7-0-7"],
        )
    if (
        re.search("outward|आउटवर्ड", q)
        and re.search("cheque|चेक", q)
        and re.search("return|वापस", q)
        and re.search("savings|बचत", q)
        and re.search("current|चालू", q)
        and not re.search("inward|इनवर्ड", q)
    ):
        return cited(
            lang,
            choose(
                lang,
                "Each outward cheque return costs ₹200 for savings and ₹100 for current accounts.",
                "आउटवर्ड चेक वापसी का शुल्क बचत खाते के लिए ₹200 और चालू खाते के लिए ₹100 प्रति चेक है।",
                "Outward cheque return ka charge savings mein ₹200 aur current account mein ₹100 per cheque hai.",
            ),
            ["rates-7-0-8", "rates-7-0-9", "rates-7-0-10"],
        )
    if trade_terms(q):
        return cited(
            lang,
            choose(
                lang,
                "Only the trade amount is held temporarily. Savings interest continues on your available balance until the trade executes.",
                "सिर्फ़ सौदे की रकम अस्थायी रूप से रोकी जाती है। सौदा पूरा होने तक उपलब्ध बैलेंस पर बचत का ब्याज मिलता रहता है।",
                "Sirf trade amount temporarily hold hota hai. Trade execute hone tak available balance par savings interest milta hai.",
            ),
            ["mf-p108", "mf-p109", "mf-p110", "mf-p111"],
        )
    kids = any(
        i in old.sources for i in ("casa-p408", "casa-p409", "casa-p411", "casa-p439")
    ) or re.search(r"\bkids?\b|children|child|बच्च", q)
    if (
        kids
        and re.search("debit|डेबिट|वही कार्ड|that card|same card", q)
        and re.search("card|कार्ड", q)
        and re.search("age|old|उम्र|साल|saal", q)
        and not re.search("fee|limit|शुल्क|सीमा", q)
    ):
        from dialogue.quantities import ages

        years = {n for n, unit in ages(q) if not unit}
        if 10 in years:
            return cited(
                lang,
                choose(
                    lang,
                    "The Visa Gold debit card description says above 10, but the comparison says 10+. I can't confirm eligibility at exactly 10.",
                    "Visa Gold डेबिट कार्ड के विवरण में 10 साल से अधिक और तुलना में 10+ लिखा है। ठीक 10 साल पर पात्रता की पुष्टि नहीं कर सकती।",
                    "Visa Gold debit card description mein above 10 hai, comparison mein 10+. Exactly 10 par eligibility confirm nahi kar sakti.",
                ),
                ["casa-p408", "casa-p409", "casa-t14-3"],
                queue="Cards",
            )
        prefix = ""
        if len(years) == 1 and min(years) < 10:
            prefix = choose(
                lang,
                "That age is below the card threshold. ",
                "इस उम्र में कार्ड की शर्त पूरी नहीं होती। ",
                "Is age par card ki shart poori nahi hoti. ",
            )
        return cited(
            lang,
            prefix
            + choose(
                lang,
                "AU Kids Savings offers a Visa Gold debit card for children above 10 according to the card description. The child must be an Indian resident under 18 with the required KYC documents.",
                "AU Kids Savings में Visa Gold डेबिट कार्ड विवरण के अनुसार 10 साल से बड़े बच्चे को मिल सकता है। बच्चा भारत का निवासी हो, 18 साल से कम उम्र का हो और उसके ज़रूरी KYC दस्तावेज़ हों।",
                "AU Kids Savings mein Visa Gold debit card description ke mutabik 10 saal se bade bachche ko mil sakta hai. Bachcha India ka resident ho, 18 se chhota ho aur required KYC documents hon.",
            ),
            [
                "casa-p401",
                "casa-p408",
                "casa-p409",
                "casa-p430",
                "casa-p431",
                "casa-p432",
            ],
        )
    if (
        kids
        and re.search("manage|operates?|handles?|संभाल|sambhal", q)
        and re.search("account|खाता|khata", q)
    ):
        return cited(
            lang,
            choose(
                lang,
                "A parent or legal guardian can manage AU Kids Savings. Parents can set the child's transaction limits.",
                "AU Kids Savings खाता माता-पिता या कानूनी अभिभावक संभाल सकते हैं। माता-पिता बच्चे के लेनदेन की सीमा तय कर सकते हैं।",
                "AU Kids Savings parents ya legal guardian sambhal sakte hain. Parents bachche ki transaction limits set kar sakte hain.",
            ),
            ["casa-p401", "casa-p439", "casa-p411"],
        )
    if (
        re.search("royale", q)
        and re.search("debit", q)
        and re.search("royale savings|savings royale", q)
        and re.search("fee|charge|शुल्क", q)
        and not re.search(
            "replacement|lost|forex|markup|salary|nre|current|lounge|platinum|ivy|gold",
            q,
        )
    ):
        return cited(
            lang,
            choose(
                lang,
                "The AU Royale debit card row lists ₹499 for Savings Royale. A separate annual and replacement fee note says free for Royale Savings. Cards can confirm which applies.",
                "AU Royale डेबिट कार्ड की पंक्ति में Savings Royale के लिए ₹499 हैं। अलग वार्षिक और रिप्लेसमेंट शुल्क नोट में Royale Savings मुफ़्त है। Cards से पुष्टि करें।",
                "AU Royale debit card row mein Savings Royale ke liye ₹499 hai. Alag annual aur replacement fee note mein Royale Savings free hai. Cards se confirm karein.",
            ),
            ["rates-6-0-5", "rates-6-0-14"],
        )
    if (
        re.search("planet first|प्लैनेट फर्स्ट|green fd", q)
        and not re.search("rate|tenure|interest|ब्याज|penalty|withdraw", q)
        and ("casa-t28-2" in old.sources or re.search("minimum|न्यूनतम", q))
    ):
        from dialogue.recommendations import SOURCES, TEXT

        return cited(
            lang, TEXT[lang]["green"], [*SOURCES["green"].split(), "casa-t28-5"]
        )
    if (
        len(fresh.get("amount", [])) == 1
        and re.search("which|कौन|kaun", q)
        and re.search("all three|these three|तीनों|teeno", q)
        and old.slots.get("minima") == {"casa-t28-1", "casa-t28-2", "casa-t28-5"}
    ):
        amount = fresh["amount"][0]
        lines = []
        for pid in sorted(old.slots["minima"]):
            r = index()[1][pid][0]
            met = amount >= r["value"]
            value = f"₹{amount:,}"
            lines.append(
                sentence(r, lang).rstrip(".।")
                + ", "
                + choose(
                    lang,
                    f"{value} is {'enough' if met else 'below the minimum'}.",
                    f"{value} {'पर्याप्त हैं' if met else 'न्यूनतम से कम हैं'}।",
                    f"{value} {'kaafi hai' if met else 'minimum se kam hai'}.",
                )
            )
        return cited(lang, " ".join(lines), sorted(old.slots["minima"]))


def remember(old, new, parts):
    if not all(p.kind == "public" and p.reply for p in parts):
        return
    new.sources = tuple(c["id"] for p in parts for c in p.reply.citations)
    minima = set(new.sources) & {"casa-t28-1", "casa-t28-2", "casa-t28-5"}
    if minima:
        new.slots["minima"] = old.slots.get("minima", set()) | minima


def mutual_minimum(span, lang):
    if (
        approved()
        and re.search("mutual fund|म्यूचुअल फंड", span)
        and re.search("start|शुरुआत|minimum|कम से कम|shuru", span)
        and not re.search("sip|एसआईपी|withdraw|मेरे", span)
    ):
        return cited(
            lang,
            choose(
                lang,
                "In some mutual fund schemes, investment can start at ₹100.",
                "कुछ म्यूचुअल फंड योजनाओं में ₹100 से निवेश शुरू हो सकता है।",
                "Kuch mutual fund schemes mein ₹100 se investment shuru ho sakta hai.",
            ),
            ["mf-p14"],
        )


def trade_terms(q):
    return (
        re.search(r"(?:3|three)[ -]in[ -](?:1|one)", q)
        and re.search("order|trade|execution", q)
        and re.search("interest|hold|held|ब्याज", q)
        and not re.search(
            "fee|brokerage|commission|charge|eligib|open|my |balance in", q
        )
    )


def each_fee(q):
    """A one-off sum requires one occurrence of each different fee."""
    return (
        re.search(r"\b(?:total|combined|sum|kul)\b|कुल", q)
        and "joining" in q
        and re.search(r"annual|renewal", q)
        and (
            re.search(r"one (?:of )?each|ek ek baar|एक.एक", q)
            or len(re.findall(r"\bone\b", q)) == 2
        )
        and not re.search(
            r"tax|gst|markup|forex|years?|monthly|twice|two|three|\d|replacement|late|waiv|not |except|without|free|discount|other",
            q,
        )
    )


def gap_notice(span, lang):
    """Identify the unsupported topic before asking for a separate verified read."""
    for pattern, en, hi, mix in (
        (r"\bupi\b|यूपीआई", "UPI", "यूपीआई", "UPI"),
        (r"insurance|बीम|प्रसूति", "insurance", "बीमा", "insurance"),
        (r"emi|instal+ment|किस्त", "instalments", "किस्त", "EMI"),
    ):
        if re.search(pattern, span, re.IGNORECASE):
            return choose(
                lang,
                f"I can’t confirm the {en} detail from the published terms.",
                f"प्रकाशित शर्तों से मैं {hi} की जानकारी की पुष्टि नहीं कर सकती।",
                f"Published terms se main {mix} ki detail confirm nahi kar sakti.",
            )
