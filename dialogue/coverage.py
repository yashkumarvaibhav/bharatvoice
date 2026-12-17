"""Conservative lexical coverage over the selected, validated evidence bundle."""

import re
from functools import cache

from kb.search import NUMBERS

# Function words and ordinary request framing. Keep domain constraints
# local to a reviewed answer family, including its translated paraphrases.
FRAME = set(
    """
a an the and or of for at to from with in on by per about if is are am was will
be would can could should may might i me my you your we it that this what which
how much do does did have has please tell show give get need want know available
currently now also only just actually best more first around very m s t
au at bank like looking should any there pay pays paying paid gets getting gives offer offers
today current roughly explain help understand find out could say on exactly re ll about
बताइये बता दीजिए बताना बताइए जानना चाहता चाहती बतायें बताना कितने मिलेगी मिलता मिलेंगे मिलती
अगर मैं दूँ करूं करूँ करूँगा करवाऊँ लगाऊँ रखूं लगाना रखना होगा रुपये पैसा पैसे राशि
pe mujhe bhi kya agar main mai hum kar karu karun karoon ho hai hoga hogi mil milegi milenge
milta milti lagega lagta bata bataiye batao batana batayein bataye dein zara pls dena
kitne rakhoon rakhun ke liye wala wali kaun si sa toh to bhi hoon hun hain mujhe
का की के को से में पर लिए और या मुझे मैं मेरे मेरा मेरी आप यह एक है हैं हूँ भी
तो क्या कौन सा सी से कितनी कितना बताओ बताइए बताएं अभी सबसे अच्छा सिर्फ मुझे चाहिए
होगा होगी होंगे मिल मिलेगा मिलती मिलता सकती सकता करते करता करने कर रहे रही रहा
ka ki ke ko se mein me par liye aur ya mujhe mera meri mere aap hai hain kya
kaunsa kitna kitni batao bataiye chahiye milega milta sakta hoon please
rupee rupees rs inr lakh lakhs lac thousand amount dedh sawa लाख रुपये सवा हजार
""".split()  # noqa: SIM905
)
DEPOSIT = """fd fds fixed deposit deposits term tenure interest rate rates options option
earn return returns invest keep safely na रखूँ rakhu toh hoga regular senior citizen domestic nre nro callable
year years yr yrs months month days day saal mahine din byaj byaaj
एफडी सावधि जमा ब्याज दर दरें साल महीने माह वर्ष दिन वरिष्ठ नागरिक सुरक्षित रखने
निवेश करूँ इन्वेस्ट ऑप्शन्स अवेलेबल इंटरेस्ट रेट
put park parking least lock away place money pay paying fetch grow get earn annual yearly per annum applicable
minimum start open opening shortest longest duration range tenures allowed period long amounts
बनाऊँ करवानी बनवाऊँ अवधि अवधि तक रखना लगाएं लगाएँ कम ज्यादा कितने खोलने खोलना
rakhna paisa paise karana banwau lagau lagana banwana tak bani banane hota saal"""
ACCOUNT = (
    """savings saving account accounts bank balance au बचत खाता खाते बैंक अकाउंट बैलेंस"""
)
ALIASES = {
    "fd": DEPOSIT,
    "compare": DEPOSIT
    + " "
    + ACCOUNT
    + """ difference different compare versus vs between money next week
    better choose choosing differ differs use cash easy easier withdraw quickly short notice
    निकालना निकाल सकूँ बेहतर रहेगा दोनों बीच
    access liquidity soon अगर जल्द पैसे agar jaldi paise अंतर फर्क अंतर बताइये farak antar""",
    "penalty": DEPOSIT
    + """ early close closure premature penalty penalties withdrawal charges
    break breaking withdraw cash ahead schedule fee cost apply applies charged pre closure
    तोड़ने तोड़ तोड़ूँ तोडूँ समय लगेगा परिपक्वता लगेगी काटते
    todne todun todna pehle samay lagegi
    don not before maturity बंद नहीं करनी जानने पहले जुर्माना निकासी""",
    "liquidity": DEPOSIT
    + """ money before maturity gives flexibility flexible overdraft against liquidity
    use used portion charged borrow borrowing cash access funds without breaking break closing
    against taking take facility loan intact untouched still while keeping tap draw utilized utilised drawn part full whole
    बिना तोड़े सकते बदले कर्ज क़र्ज़ लोन इस्तेमाल रकम लगेगा लगेगी निकाले मिलना तोड़ना
    bina tode todhe lekar pura poori sirf istemal use jitna utna
    पहले पैसे जरूरत पड़ ज्यादा रहेगी मैच्योरिटी फ्लेक्सिबल""",
    "minimum": ACCOUNT
    + """ minimum amb bsbda न्यूनतम maintain monthly average required keep leave urban core branch need money requirement
    बनाए रखने रखना पड़ेगा रखनी औसत मासिक शहरी ग्रामीण कोर अर्बन मेंटेन rakhna padega rakhu zaroori""",
    "salary": ACCOUNT
    + """ receive salary month monthly suitable suit fit वेतन करीब महीने रहेगा सही""",
    "zero": ACCOUNT
    + """ zero digital minimum monthly opening cannot maintain suit no
    शून्य पहली बार खोल नहीं सही रहेगा बिना पैसे रखने पड़ें रखना पड़े खाता कोई ऐसा
    open monthly average keep money without any requirement maintain maintaining compulsory
    required having nothing nil free must रखना rakhna pade bina nahi na padega khol""",
    "late": """credit card late fee penalty payment charges due bill paying pay miss
    देरी देर भुगतान पेनल्टी लगेगी बिल भरने करने पर""",
    "loan": """personal loan interest rate processing fee fees documents required
    charges cost maximum max minimum cap upper limit percent percentage annual up front
    amount taking take apply applying application borrow paperwork needed much bank
    लगेगी लगता लगती अधिकतम तक होगी लेते लेता कितना लेती देना पड़ता आवेदन
    lagti maximum tak lagte leti leta
    पर्सनल लोन ऋण व्यक्तिगत ब्याज दर प्रोसेसिंग शुल्क इंटरेस्ट रेट फी""",
    "lounge": """royale debit card lounge airport access travel air flight times year offers
    without high charges visits spend unlocks चार पाँच कार्ड लाउंज एयरपोर्ट साल बार करता कम
    domestic free complimentary many visit visits allowed number each annually yearly
    qualify qualifying needed previous calendar quarter requirement condition minimum spending
    spent required use enter entry eligible eligibility come included include comes per
    खर्च कितने बार जाने पिछली तिमाही न्यूनतम मुफ्त शर्त मिलेगा मिलेंगी करनी होगा करना
    baar kharch karna padega pichle quarter jaana jane zaroori
    चार्जेस एक्सेस फ्लाइट ट्रैवल वाला""",
}


def words(text):
    return set(re.findall(r"[a-z]+|[ऀ-ॣ॰-ॿ]+", text.casefold()))


def covered(question, kind, sources):
    if not sources:
        return False
    if re.search(r"%|percent|प्रतिशत", question):
        return False
    if (
        kind == "loan"
        and re.search(r"documents?|paperwork", question)
        and not re.search(r"interest|rate|processing|fee", question)
    ):
        return False
    constraints = (
        words(question) - FRAME - NUMBERS.keys() - set(ALIASES.get(kind, "").split())
    )
    evidence = words(" ".join(p["text"] for p in sources))
    return constraints <= evidence


def offer_question(q):
    """Recognise a service enquiry even without any indexed product name."""
    return re.search(
        r"\b(?:do you|does (?:au|the bank|a |bank)|can i get|can i use|is there|"
        r"come[s]? with|pay for|cover(?:s|ed)?|include[sd]?|provide[sd]?|offer[s]?|mil(?:ta|ti|ega|egi)|deta hai|deti hai)\b|"
        r"क्या (?:आप|बैंक)|मिल(?:ता|ती|ेगा|ेगी)|खर्च|सुविधा",
        q,
    )


def day_change(caller, book, query=None):
    """Two endpoints for a stated day increment on one known term."""
    from dialogue.quantities import age_text
    from dialogue.queries import Term

    text = age_text(caller)
    if not re.search(
        r"chang|differ|same|higher|lower|बदल|अंतर|badal|badleg|farak|fark", text
    ):
        return None
    units = re.findall(r"\b(\d+) (?:more |extra |additional )?(day|month|year)\b", text)
    if not re.search(r"add|more|extra|longer|plus|और|जोड़|aur|badh", text):
        return None
    if len(units) == 2 and query and not query.ref and "tenure" in query.shared:
        days = [int(n) for n, u in units if u == "day"]
        base = [(int(n), u) for n, u in units if u != "day"]
        if len(base) == len(days) == 1 and days[0] > 0:
            period = {"value": base[0][0], "unit": base[0][1]}
            longer = {"base": period, "increment": {"value": days[0], "unit": "day"}}
            return {
                "family": "deposit",
                "operation": "compare",
                "fact": "difference",
                "shared": {k: v for k, v in query.shared.items() if k != "tenure"},
                "alternatives": [
                    {"fields": {"tenure": [v, caller]}} for v in (period, longer)
                ],
            }
    if (
        len(units) != 1
        or units[0][1] != "day"
        or (query and query.shared.keys() - {"tenure"})
    ):
        return None
    options = book.choices("deposit")
    if len(options) != 1:
        return None
    ref, member = next(iter(options.items()))
    if not isinstance(member.get("tenure"), Term) or not 0 < int(units[0][0]) <= 100000:
        return None
    add = {"add": {"value": int(units[0][0]), "unit": "day"}}
    return {
        "family": "deposit",
        "operation": "compare",
        "fact": "difference",
        "ref": ref,
        "alternatives": [{}, {"fields": {"tenure": [add, caller]}}],
    }


def fee_units(caller, frame, claims=()):
    """Resolve a complete location pair or a unique published per-item fee."""
    from dialogue import bound
    from dialogue.calculation import quantity, requested
    from kb.retrieve import canonical

    locations = set(frame.get("location_category", []))
    if frame.get("variants") and (
        locations == {"urban", "core"}
        or (
            claims
            and not locations
            and "minimum balance" in bound.intent_attributes(canonical(caller))
            and not re.search(r"penalt|shortfall|non.maint|जुर्माना", caller)
        )
    ):
        pool = [
            r
            for r in bound.index()[0].values()
            if r["attribute"] == "minimum balance"
            and r["effective_date"]
            and r["product"] in frame.get("products", [])
        ]
        matches = bound.scope(pool, frame)
        if (
            len(matches) == 2
            and len({r["variant"] for r in matches}) == 1
            and {r["conditions"].get("location_category") for r in matches}
            == {"urban", "core"}
        ):
            return matches
    statement = re.search(r"statement|स्टेटमेंट", caller) and re.search(
        r"copies|कॉपी|प्रतियाँ|old|previous|purane|purani|पुराने|पुरानी|duplicat|डुप्ल", caller
    )
    redemption = re.search(r"redemption|redeem|रिडीम|रिडेम्प्शन", caller)
    if requested(caller) != "sum" and not (statement or redemption):
        return []
    candidates = [
        r
        for r in bound.index()[0].values()
        if r["product"] in ("credit card", "debit card")
        and r["unit"] == "INR"
        and (not statement or r["attribute"] == "statement duplication")
        and (not redemption or r["attribute"] == "reward redemption fee")
        and quantity(r, caller) > 1
        and (not frame.get("products") or r["product"] in frame["products"])
    ]
    if frame.get("variants"):
        candidates = bound.scope(candidates, frame)
    if len(candidates) == 1 and (frame.get("variants") or statement or redemption):
        return candidates
    return []


def penalty_terms(caller, frame):
    """Return the full matching shortfall rule, including linked exemptions."""
    from dialogue.answers import approved_passages
    from kb.rate_table import key

    if (
        not re.search(
            r"penalt|shortfall|non[ -]?maintenance|जुर्माना|पेनल्टी|maintain nahi", caller
        )
        or len(frame.get("variants", [])) != 1
    ):
        return []
    variant = key(frame["variants"][0]).removesuffix(" savings")
    matches = []
    for p in approved_passages().values():
        if (
            re.search(r"\bshortfall\b", p["text"], re.IGNORECASE)
            and key(p["section"][0]).removesuffix(" savings") == variant
        ):
            matches.append(p)
    if len({p["text"] for p in matches}) != 1:
        return []
    source = matches[0]
    section = [
        p
        for p in approved_passages().values()
        if p["source"] == source["source"] and p["section"] == source["section"]
    ]
    i = section.index(source)
    start = i - 1 if i and source["text"].lower().startswith("thereafter") else i
    end = (
        len(section)
        if i + 1 < len(section)
        and section[i + 1]["text"].lower().startswith("no charges if")
        else i + 1
    )
    return section[start:end]


def missing_facts(caller, diag, spoken):
    """Check requested facets after rendering, including non-table evidence."""
    from dialogue.calculation import requested

    missing = []
    text = spoken.casefold()
    if (
        re.search(r"penalt|shortfall|non[ -]?maintenance|जुर्माना|पेनल्टी", caller)
        and re.search(r"cap\b|maximum|अधिकतम", caller)
        and not re.search(r"cap\b|max(?:imum)?\b|अधिकतम|up to", text)
    ):
        missing.append("the penalty cap")
    if (
        requested(caller) == "sum"
        and not diag.get("conclusions")
        and re.search(r"duplicate|purchase|redemption|डुप्ल|खरीद", caller)
        and not re.search(r"total|कुल|×", text)
    ):
        missing.append("a total for those items")
    if re.search(r"\burban\b", caller) and re.search(r"\bcore\b", caller):
        missing.extend(f"the {k} terms" for k in ("urban", "core") if k not in text)
    return missing


def qualified_discount(claims, frame):
    """Replace a summary cell only with a unique, matching restricted benefit."""
    from dialogue import bound
    from dialogue.answers import approved_passages
    from kb.rate_table import key
    from kb.retrieve import UNSAFE

    if len(claims) != 1 or len(frame.get("variants", [])) != 1:
        return claims
    claim = claims[0]
    pid = claim.get("passage_id") or claim.get("row_id", "").partition(":")[0]
    source = approved_passages().get(pid)
    if not source or not source["text"].startswith("Feature = "):
        return claims
    if not claim.get("row_id") and (
        not claim.get("quote") or claim["quote"] not in source["text"]
    ):
        return claims
    variant = key(frame["variants"][0]).removesuffix(" savings")
    for row in bound.index()[1].get(pid, []):
        if (
            row["unit"] != "%"
            or key(row["variant"]) != variant
            or claim.get("row_id", row["id"]) != row["id"]
        ):
            continue
        feature = set(key(row["attribute"]).split()) - {"benefit", "discount"}
        details = {
            s["text"]: s
            for s in approved_passages().values()
            if s["source"] == source["source"]
            and key(s["section"][0]).removesuffix(" savings") == variant
            and s["text"].startswith(f"{row['value']:g}% discount")
            and feature & set(key(s["text"]).split())
            and "per " in s["text"]
            and not UNSAFE.search(s["text"])
        }
        if len(details) == 1:
            text, p = next(iter(details.items()))
            return [{"passage_id": p["id"], "quote": text, "say": text}]
    return claims


EMPLOYMENT = re.compile(
    r"\b(?:employ(?:er|ee|ed|ment)s?|staff|work (?:at|for)|company|karmchari)\b|कर्मचारी|कंपनी|नियोक्ता|नौकरी"
)
CONCESSION = re.compile(r"discount|concession|waiv|rebate|छूट|रियायत|ch[h]?oot")


@cache
def employment_labels():
    """Only remove employment words inside published names, never extra qualifiers."""
    from dialogue.answers import approved_passages
    from dialogue.call_state import SUBTYPES, variants_in_table
    from kb.retrieve import canonical

    variants = variants_in_table()
    names = set(variants)
    names.update(s for s in SUBTYPES if any(v.endswith(" " + s) for v in variants))
    names.update(
        canonical(title)
        for p in approved_passages().values()
        for title in p["section"]
        if EMPLOYMENT.search(title.casefold())
    )
    labels = sorted(
        (n for n in names if " " in n and EMPLOYMENT.search(n)), key=len, reverse=True
    )
    return re.compile(r"\b(?:" + "|".join(map(re.escape, labels)) + r")\b")


def missing_condition(q, claims=()):
    """A published product name does not supply an employer restriction."""
    from dialogue.call_state import professional_labels
    from kb.retrieve import canonical

    q = q.casefold()
    employment = False
    if CONCESSION.search(q) and EMPLOYMENT.search(q):
        remaining = employment_labels().sub(" ", professional_labels(canonical(q)))
        employment = bool(EMPLOYMENT.search(remaining))
    duration = re.search(
        r"waiting (?:time|period)|how long .{0,24}wait|wait .{0,12}(?:days|months)|"
        r"प्रतीक्षा अवधि|इंतज़?ार|वेटिंग (?:पीरियड|टाइम)|intezaar|intazar|kitna wait",
        q,
    )
    if not (employment or duration):
        return False
    # A genuine matching clause must still go through normal row / quote binding.
    # A general tariff cannot establish a special concession or a waiting time.
    from dialogue import bound
    from dialogue.answers import approved_passages

    for claim in claims:
        row = bound.index()[0].get(claim.get("row_id"))
        if row:
            evidence = row["attribute"] + " " + row["display_text"]
        else:
            source = approved_passages().get(claim.get("passage_id"))
            if (
                not source
                or not claim.get("quote")
                or claim["quote"] not in source["text"]
            ):
                continue
            evidence = source["text"]
        evidence = evidence.casefold()
        if (
            employment
            and CONCESSION.search(evidence)
            and EMPLOYMENT.search(employment_labels().sub(" ", canonical(evidence)))
        ):
            return False
        if (
            duration
            and "wait" in evidence
            and re.search(r"\d+\s*(?:days?|months?|years?|hours?|minutes?)", evidence)
        ):
            return False
    return True


def public_policy(span):
    """A routing label cannot override a unique published policy sentence."""
    from dialogue.answers import approved_passages
    from dialogue.questions import ACTION, PRIVATE, URGENT
    from dialogue.rewrite import private_query
    from kb.retrieve import canonical

    if (
        PRIVATE.search(span)
        or ACTION.search(span)
        or URGENT.search(span)
        or private_query(span)
        or missing_condition(span)
    ):
        return
    q = canonical(span)
    if re.search(r"status|outstanding|history|deduct|balance|बकाया|कटे", q):
        return
    # Match the subject in the publication heading and the attribute in the body.
    subject = {w.rstrip("s") for w in words(q)}

    def same_product(title):
        names = {w.rstrip("s") for w in words(title)} - {"au"}
        if len(names) > 2:
            names.discard("saving")
        return len(names) >= 2 and names <= subject

    facets = [
        pattern
        for cue, pattern in [
            (r"manag|operat|chalata|chalati|चलात|संचाल|संभाल|guardian", r"managed by"),
            (r"collateral|security|girvi|गिरवी|कोलैटरल", r"collateral required"),
            (r"minimum|start|begin|shuru|शुरू|न्यूनतम", r"start from as low as Rs"),
        ]
        if re.search(cue, q)
    ]
    if len(facets) != 1:
        return
    matches = [
        p
        for p in approved_passages().values()
        if p["text"].endswith(".")
        and re.search(facets[0], p["text"], re.IGNORECASE)
        and same_product(p["section"][0])
    ]
    if len(matches) == 1:
        p = matches[0]
        return {
            "question": span,
            "type": "public",
            "claims": [{"passage_id": p["id"], "quote": p["text"], "say": p["text"]}],
        }
