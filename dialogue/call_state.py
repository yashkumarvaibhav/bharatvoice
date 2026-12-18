"""One call-local agenda and public frame. Only the public projection goes to the writer."""

import re
from functools import cache

from dialogue.conditions import CARDS, SAVINGS, senior_rule
from dialogue.number_roles import classify
from dialogue.operations import BACK, CLEAR, Operation, reference, resolve
from dialogue.quantities import caller_age, number_words
from kb.rate_slots import digits, duration
from kb.rate_table import key, publication
from kb.retrieve import canonical

PRODUCT = re.compile(
    r"\b(fcnr|fd|rd|locker|cheque return|neft|imps|rtgs|debit card|credit card|"
    r"(?:personal|gold|car|home|education|consumer durable|two wheeler|three wheeler|business) loan|savings?|current account|mutual fund|insurance)\b"
)
VARIANTS = CARDS | SAVINGS | {"chartered accountant", "instant emi", "xpress emi"}
BOTH = re.compile(
    r"\b(?:both|compare|versus|vs|difference|either|dono|donon|all|each)\b|दोनों|तुलना|अंतर"
)
OTHER = re.compile(
    r"\b(?:other (?:one|(?:partner )?card|product)|dusra|doosra)\b|दूसर[ेाी]"
)
TERM = re.compile(
    r"(\d+(?:\.\d+)?) (year|month|day)(?: (?:and |aur |और |से |plus )?(\d+) day)?"
)
DIMENSIONS = {
    "residency": {"domestic", "nre", "nro"},
    "currency": {"usd", "eur", "gbp", "cad"},
    "customer_category": {"regular", "senior"},
    "direction": {"inward", "outward"},
    "vehicle": {"new", "used"},
    "size": {"small", "medium", "large", "extra large", "file"},
    "location_category": {"urban", "core"},
    "channel": {"neft", "imps", "rtgs"},
}


@cache
def variants_in_table():
    return VARIANTS | {
        key(r["variant"])
        for r in publication()["rows"]
        if r["variant"] and len(key(r["variant"]).split()) > 1
    }


def ordered(names, q):
    return list(
        dict.fromkeys(
            m[0]
            for m in re.finditer(
                r"\b(?:"
                + "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
                + r")\b",
                q,
            )
        )
    )


def family(product):
    if product in {"neft", "rtgs", "imps"}:
        return "transfer"
    if product.endswith(" loan"):
        return "loan"
    if product in {"saving", "savings"}:
        return "savings"
    return product


SUBTYPES = (
    "chartered accountant",
    "company secretary",
    "salary",
    "nre",
    "current",
    "savings",
)
RELATIVE = re.compile(
    r"(?<![\wऀ-ॣ])(?:more|extra|add|additional|increase|plus|less|subtract|minus|reduce|kam|zyada|badha(?:o|na)?|ghata(?:o|na)?|jod(?:o)?|ज़्यादा|ज्यादा|अधिक|बढ़(?:ा|ाएँ|ाएं)?|घटा(?:एँ|एं)?|जोड़(?:ें|ना)?|कम)(?![\wऀ-ॣ])"
)
MINUS = re.compile("less|minus|subtract|reduce|kam|ghata|घटा|कम")
REVERSE = re.compile(r"\b(?:reverse|flip|opposite|other way|ulta)\b|उलट|विपरीत")


@cache
def debit_tiers():
    """Published multi-tier names with a shared prefix."""
    families = {}
    for row in publication()["rows"]:
        words = key(row["variant"]).split()
        if (
            row["product"] == "debit card"
            and row["attribute"] == "annual fee"
            and len(words) == 2
        ):
            families.setdefault(words[0], set()).add(words[1])
    return {prefix: tiers for prefix, tiers in families.items() if len(tiers) > 1}


def expand_tiers(q):
    """Resolve an omitted prefix only in a coordinated list of published tiers."""
    q = re.sub("रुपे|रूपे", "rupay", q).replace("क्लासिक", "classic")
    for prefix, tiers in debit_tiers().items():
        if prefix not in q:
            continue
        tier = r"\b(?:" + "|".join(map(re.escape, sorted(tiers))) + r")\b"
        q = re.sub(
            rf"\b{re.escape(prefix)} (?:(?:debit cards?|cards?|ke|ki|ka|के|का|की|में|वाले|में से) )+(?={tier})",
            prefix + " ",
            q,
        )
        link = r"\s*(?:debit cards?\s*)?(?:and|aur|और|vs|versus|,|/|एवं|तथा|व)\s*"

        # The family may precede or follow the list. Do not rewrite a tier
        # that is itself the start of a different, fully specified variant.
        def qualify(match, prefix=prefix):
            if match[3]:
                return f"{prefix} {match[3]} and {prefix} {match[4]}"
            second = match[2]
            tail = match.string[match.start(2) :]
            if any(
                name.startswith(second + " ") and tail.startswith(name)
                for name in variants_in_table()
            ):
                return match[0]
            return f"{prefix} {match[1]} and {prefix} {second}"

        q = re.sub(
            rf"\b{re.escape(prefix)} ({tier}){link}({tier})|"
            rf"({tier}){link}({tier}) {re.escape(prefix)}\b",
            qualify,
            q,
        )
    return q


def card_variants(q, previous):
    """Resolve abbreviated professional and account qualifiers in card context."""
    q = re.sub(
        "चार्टर्ड (?:अकाउंटेंट|एकाउंटेंट|अकाउन्टेन्ट)|सी[ .]*ए(?![ऀ-ॿ])", "chartered accountant", q
    )
    q = re.sub("कंपनी (?:सचिव|सेक्रेटरी)|सी[ .]*एस", "company secretary", q)
    q = re.sub("इंस्ट[ैे]ंट|इन्स्टेंट", "instant", q)
    q = re.sub(r"\bexpress(?= emi\b)", "xpress", q)
    prior = previous.get("variants", [])
    if re.search(r"\bemi\b", q) or any(v.endswith(" emi") for v in prior):
        q = re.sub(r"\b(xpress|instant)\b(?! emi)", r"\1 emi", q)
    q = expand_tiers(q)
    names = ordered(variants_in_table(), q.replace("विद्यार्थी", "student"))
    debit = "debit" in q or "debit card" in previous.get("products", [])
    if "royale" in q or (
        debit and any(v.startswith("royale") for v in prior) and "credit card" not in q
    ):
        for subtype in SUBTYPES:
            full = "royale " + subtype
            if full in names or not re.search(r"\b" + subtype + r"\b", q):
                continue
            if full in variants_in_table() and not set(names) - {"royale", subtype}:
                names = [full]
                break
    if (
        not names
        and len(prior) == 1
        and re.search(r"\b(?:base|original|plain|standard)\b|बेस|मूल", q)
    ):
        base = prior[0].removesuffix("plus")
        if base in CARDS:
            names = [base]
        elif debit and base.startswith("royale "):
            names = ["royale"]
    return names


def relative_amount(spoken, amounts, previous, operations):
    if not amounts:
        return None
    anchor = amounts[:-1] or previous.get("amount", [])
    if len(anchor) != 1:
        return None
    delta = amounts[-1]
    # An 'and' joining independent questions must not become an increment.
    increment = re.search(
        r"(?:rupees?|rupay[ae]|thousand|hundred|lakh|crore|रुपय[ेा]) (?:और|aur)(?=\s*(?:[?।.,!]|$|भेज|बढ़|जोड़|कर|bhej|badha|add))",
        spoken,
    )
    # Avoid reading a tier name ("Platinum Plus") or a tenure increment
    # as arithmetic on a separately stated transfer amount.
    money_text = re.sub(
        r"\b(?:zenith|altura|platinum|royale) plus\b|(?:extra|plus|additional|more|less) (?:\d+ )?(?:large|year|day|month)\b|(?:year|day|month) (?:more|less|extra)\b",
        "",
        spoken,
    )
    change = RELATIVE.search(money_text)
    if re.search(
        r"\b(?:more|less) than\b|कम से कम|से कम|\b(?:compare|versus|vs|difference|cheaper|total)\b|तुलना|अंतर",
        spoken,
    ):
        return None
    if change or increment:
        minus = change and MINUS.search(change[0])
        operations.append(Operation.SUBTRACT if minus else Operation.ADD)
        return anchor[0] + (-delta if minus else delta)
    return None


def words(pattern, q):
    return re.search(r"(?<![\wऀ-ॣ])(?:" + pattern + r")(?![\wऀ-ॣ])", q)


def withdrawal(q):
    q = re.sub(r"^(?:no|नहीं|nahi),\s*", "", q)
    if not words(
        r"withdraw(?:al)?|break(?:ing)?|exit early|early access|निकाल(?:ने|ना|ना चाहूँ)?|निकासी|तोड़(?:ने|ना)?|तुड़वा|nikal(?:ne|na)?|tod(?:ne|na|un|u)",
        q,
    ):
        return None
    if words(
        r"give up|giving up|forgo|waive|surrender|remov(?:e|ed|ing)|drop(?:ped)?|disable|without|no|not|cannot|can.t|don.t|नहीं|नही|न (?:लें|लेना|रखें|रखूँ)|बिना|हटा(?:ना|कर|एँ| दें| दूँ)?|nahi[n]?|na (?:le(?:in|na)?|rakhun)|bina|hata(?:o|na|un)?",
        q,
    ):
        return False
    if words(
        r"keep(?:ing)?|retain|allow(?:ed)?|with|right|option|facility|early|premature|can break|समय से पहले|बीच में|सुविधा|विकल्प|रख(?:ें|ना|ूँ)|rakh(?:un|na|u|oon)?|suvidha|beech mein|sak(?:ta|te|ti)?|सक(?:ते|ता|ती)?",
        q,
    ):
        return True
    return None


def product_frame(previous, q):
    """Name resolution shared by retrieval and the legacy binder."""
    if words(
        r"(?:new|different|another|fresh) (?:request|question|deposit|fd|transaction|transfer|loan|card|account)|अलग (?:सवाल|जमा|खाता)|नई (?:जमा|एफडी)|naya (?:account|deposit|sawal)",
        q,
    ):
        previous = {}
    q = re.sub(r"\bdebit cards\b", "debit card", q)
    products = list(dict.fromkeys(family(v) for v in PRODUCT.findall(q)))
    if "savings" in products and not any(p.endswith("card") for p in products):
        q = re.sub(r"\bsenior\b(?! citizen)", "senior citizen", q)
    from dialogue.subproducts import named, selected

    if variant := named(q):
        return previous, {"products": ["fd"], "variants": [variant]}
    if selected(previous) and "fd" in products:
        previous = {}
    variants = card_variants(q, previous)
    if (
        "debit card" in previous.get("products", [])
        and any(v.startswith("royale ") for v in variants)
        and products in (["savings"], ["current account"])
    ):
        products = ["debit card"]
    if any(v in ("instant emi", "xpress emi") for v in variants) and not products:
        products = ["credit card"]
    # Longest-first matching already consumed nested words. Keep a
    # separately named base product alongside a qualified variant.
    if not re.search(r"\b(?:compare|and|aur|versus|vs|regular|both)\b|और|दोनों", q):
        variants = [
            v for v in variants if not any(v != w and v in w.split() for w in variants)
        ]
    if (
        "debit card" not in products
        and "debit card" not in previous.get("products", [])
        and "royale savings" not in variants
    ):
        variants = [v.removesuffix(" savings") for v in variants]
    if (
        len(variants) > 1
        and re.search(r"\b(?:switch|change|instead)\b|बदल|की जगह", q)
        and not BOTH.search(q)
    ):
        variants = variants[-1:]
    if "debit card" in products and re.search(r"\bgold\b", q):
        variants.append("gold")
    if (
        not products
        and len(variants) > 1
        and all(
            any(
                v == prefix + " " + tier
                for prefix, tiers in debit_tiers().items()
                for tier in tiers
            )
            for v in variants
        )
    ):
        products = ["debit card"]
    if not products and set(variants) & (CARDS | {"chartered accountant"}):
        products = ["credit card"]
    if (
        not products
        and set(variants) & SAVINGS
        and previous.get("products") not in (["debit card"], ["credit card"])
    ):
        products = ["savings"]
    loans = [v.removesuffix(" loan") for v in PRODUCT.findall(q) if v.endswith(" loan")]
    if previous.get("products") == ["loan"] and not loans:
        loans = ordered({"two wheeler", "three wheeler", "car", "consumer durable"}, q)
    frame = dict(previous)
    if loans and previous.get("loan_product") != loans:
        frame.clear()
        products = ["loan"]
        if previous.get("loan_product"):
            frame["loan_partners"] = [previous["loan_product"][-1], *loans]
    elif not loans and frame.get("loan_partners") and words(r"both|two|dono|दोनों", q):
        frame["loan_product"] = frame["loan_partners"]
    compare_previous = words(
        r"(?:same|wahi|वही) (?:annual )?(?:charges?|fees?|waiver|exemption|rate|शुल्क|छूट)",
        q,
    )
    if products:
        if set(products).isdisjoint(previous.get("products", [])):
            frame.clear()
            if compare_previous and previous.get("variants") and variants:
                frame["variants"] = previous["variants"]
                if "occurrence" in previous:
                    frame["occurrence"] = previous["occurrence"]
        frame["products"] = products
    if loans:
        frame["loan_product"] = loans
    if variants:
        old = frame.get("variants", [])
        if (
            len(variants) == 1
            and old
            and variants != old
            and variants[0] not in frame.get("partners", [])
        ):
            frame["partners"] = list(dict.fromkeys([old[-1], *variants]))
        if len(variants) > 1:
            frame["partners"] = variants
        frame["variants"] = (
            frame["partners"]
            if compare_previous and frame.get("partners")
            else variants
        )
        frame["recent_variants"] = list(
            dict.fromkeys([*frame.get("recent_variants", []), *variants])
        )[-8:]
    elif re.search(r"\bplus\b|प्लस", q) and frame.get("variants"):
        old = frame["variants"][-1]
        if old + "plus" in CARDS:
            frame.update(variants=[old + "plus"], partners=[old, old + "plus"])
    elif frame.get("partners"):
        if OTHER.search(q):
            frame["variants"] = [
                next(
                    (x for x in frame["partners"] if x != frame["variants"][-1]),
                    frame["variants"][0],
                )
            ]
        elif BOTH.search(q):
            frame["variants"] = frame["partners"]
    if frame.get("recent_variants") and re.search(
        r"\b(all|sabhi|teeno[n]?|chaaro[n]?)\b|सभी|तीनों|चारों", q
    ):
        frame["variants"] = frame["recent_variants"]
    return previous, frame


def update(previous, text, operations=None, *, numbers=None, quoted=()):
    """Unmentioned dimensions survive a follow-up. A topic switch starts a clean frame."""
    if operations is None:
        operations = []
    # Corrections such as "not regular, senior" replace a dimension.
    # Do not treat a negated withdrawal right as a negated value.
    text = re.sub(
        r"\bnot (?:an? )?(?:regular|senior|non[ -]?callable|callable|inward|outward|domestic|nre|nro)\b(?=.*(?:senior|regular|callable|inward|outward|domestic|nre|nro))",
        "",
        text,
        flags=re.IGNORECASE,
    )
    original = text
    text = re.sub(
        r"(?<![\wऀ-ॣ])(?:भेजने|भेजना|भेजें|भेजूँ|भेजूं|भेजा|भेज|bheju|bhejun|bhejne|bhejna|bhejo|प्रेषक)(?![\wऀ-ॣ])",
        "outward",
        text,
    )
    text = re.sub(
        r"(?<![\wऀ-ॣ])(?:प्राप्तकर्ता|पाने|लेने|paane|lene|aane|aaye|aayen|aayega|aayegi|आए|आये|आएँ|आएंगे|आएगा|आएगी|आई|प्राप्त|रिसीवर)(?![\wऀ-ॣ])",
        "inward",
        text,
    )
    for names, label in (
        ("एक्स्ट्रा|एक्सट्रा", "extra"),
        ("लार्ज|बड़ी", "large"),
        ("मीडियम|मध्यम", "medium"),
    ):
        text = re.sub(r"(?<![\wऀ-ॣ])(?:" + names + r")(?![\wऀ-ॣ])", label, text)
    q = canonical(number_words(text))
    q = re.sub(r"\blockers\b", "locker", q)
    q = re.sub(
        r"\b(?:incoming|recipient[s]?|beneficiar(?:y|ies)|receiv(?:e|es|ed|er|ers|ing)|comes? in|coming in)\b|आवक",
        "inward",
        q,
    )
    q = re.sub(r"\b(?:outgoing|send(?:er|ers|ing|s)?)\b|जावक", "outward", q)
    q = re.sub(r"\bpounds?\b|पाउंड", "gbp", q)
    q = re.sub(r"\beuros?\b|यूरो", "eur", q)
    q = re.sub(r"second[- ]hand", "used", q)
    for word, letter in zip(("ए", "बी", "सी", "डी"), "abcd", strict=True):
        q = q.replace(word + " category", letter + " category").replace(
            "category " + word, "category " + letter
        )
    previous, frame = product_frame(previous, q)
    for name, vocabulary in DIMENSIONS.items():
        if name == "vehicle" and frame.get("products") not in (None, ["loan"]):
            continue
        if values := ordered(vocabulary, q):
            frame[name] = values
            if name == "customer_category":
                frame.pop("age", None)
    if not BOTH.search(q):
        for name in (
            "customer_category",
            "direction",
            "residency",
            "vehicle",
            "variants",
        ):
            if (
                len(frame.get(name, [])) > 1
                and frame[name] != previous.get(name)
                and re.search(
                    r"\b(?:actually|instead|i meant|not|nahi)\b|नहीं|की जगह", q
                )
            ):
                frame[name] = frame[name][-1:]
    if (age := caller_age(text)) is not None:
        frame.update(
            age=age,
            customer_category=["senior" if age >= senior_rule()[0] else "regular"],
        )
    mode = re.sub(r"(?:non|नॉन|गैर)[ -]*callable", "noncallable", q)
    mode = re.sub(r"\b(?:not|no longer) callable\b", "noncallable", mode)
    mode = re.sub(r"\bnot noncallable\b", "callable", mode)
    mode = re.sub(r"\b(?:instead of|rather than) (?:non)?callable\b", "", mode)
    modes = ordered({"noncallable", "callable"}, mode)
    if modes:
        frame["callable"] = [v == "callable" for v in modes]
        if (
            len(modes) > 1
            and re.search("instead|नहीं|nahi|actually|rather", q)
            and not BOTH.search(q)
        ):
            frame["callable"] = frame["callable"][-1:]
    elif (right := withdrawal(q)) is not None:
        frame["callable"] = [right]
    if words(
        r"(?:other|opposite|doosri|dusri|दूसरी) (?:customer )?(?:category|श्रेणी)", q
    ):
        if (
            frame.get("products") == ["fd"]
            and len(frame.get("customer_category", [])) == 1
        ):
            frame["customer_category"] = [
                "regular" if frame["customer_category"] == ["senior"] else "senior"
            ]
            frame.pop("age", None)
        elif "location_category" in frame:
            frame.pop("location_category")
    if (
        REVERSE.search(q)
        and not ordered(DIMENSIONS["direction"], q)
        and len(frame.get("direction", [])) == 1
    ):
        frame["direction"] = [
            "inward" if frame["direction"] == ["outward"] else "outward"
        ]
    locations = [
        m[1] or m[2]
        for m in re.finditer(
            r"(?:category|class|श्रेणी) ([a-d])\b|\b([a-d]) (?:category|श्रेणी)", q
        )
    ]
    if pair := re.search(r"category ([a-d]) (?:and|aur|compare|और) ([a-d])\b", q):
        locations = list(pair.groups())
    if locations:
        frame["location_category"] = list(dict.fromkeys(locations))
    if re.search(r"\b(?:first|year one|pehl\w*)\b|पहल", q):
        frame["occurrence"] = ["first"]
    if re.search(r"\b(?:later|second|next|renew\w*|year two|subsequent)\b|अगली", q):
        frame["occurrence"] = ["later"]
    if (
        (
            "cheque return" in frame.get("products", [])
            or re.search(r"cheque (?:return|वापसी|bounce)", q)
        )
        and re.search("first|पहल|pehl", q)
        and re.search(
            "subsequent|thereafter|later|next|second|doosr|dusr|दूसर|अगली|उसके बाद|uske baad",
            q,
        )
    ):
        frame["occurrence"] = ["first", "later"]
    spoken = re.sub(r"(?<=\w)\s*\+\s*(?=\d)", " plus ", digits(number_words(original)))
    spoken = re.sub(r"(month|year),\s*(?=(?:plus|and|aur|और|\+) )", r"\1 ", spoken)
    if BOTH.search(q):
        spoken = re.sub(
            r"(?<=lakh) (?:and|aur|और) (?=\d+ thousand)", " compare ", spoken
        )
    if frame.get("products") == ["fcnr"]:
        spoken = re.sub(r"\b(?:gbp|usd|eur|cad) (\d+)", r"₹\1", spoken)
        spoken = re.sub(r"(\d+) (?:gbp|usd|eur|cad)\b", r"₹\1", spoken)

    spoken = re.sub(
        r"\b(?<!\d )(?:an? |1 )?(?:extra|additional|more) (?:one |1 )?(day|month|year)\b",
        r"1 \1 more",
        spoken,
    )
    spoken = re.sub(
        r"(\d+) (?:more|extra|additional) (day|month|year)", r"\1 \2 more", spoken
    )
    spoken = re.sub(
        r"(year|month) (?:and |plus |और |aur )?(\d+) day more",
        r"\1 plus \2 day",
        spoken,
    )
    spoken = re.sub(
        r"(\d+) year (?:and |plus |aur |और )?(\d+) month",
        lambda m: f"{12 * int(m[1]) + int(m[2])} month",
        spoken,
    )
    spoken = re.sub(
        r"(\d+ (?:year|month)) (?:के बाद|के ऊपर|ke baad|and another|plus another) (?:(\d+) )?day",
        lambda m: f"{m[1]} plus {m[2] or 1} day",
        spoken,
    )
    spoken = re.sub(
        r"\b(\d+) (and|aur|और|vs|versus|or) (\d+ (month|year|day))\b",
        r"\1 \4 \2 \3",
        spoken,
    )
    spoken = re.sub(r"\brupaya\b", "rupees", spoken)
    spoken = re.sub(r"(\d+) (more|और|aur) (rupees?|rupaye)", r"\1 \3 \2", spoken)
    spoken = re.sub(
        r"(\d+) day (?:more than|after) (\d+(?:\.\d+)? (?:year|month))",
        r"\2 plus \1 day",
        spoken,
    )
    spoken = re.sub(
        r"(\d+ (?:year|month)) (?:से |se )?(\d+) day (?:more|अधिक|ज्यादा|ज़्यादा|zyada)",
        r"\1 plus \2 day",
        spoken,
    )
    roles = list(classify(spoken, age, quoted))
    if numbers is not None:
        numbers.extend(roles)
    amounts = [
        n.value
        for n in roles
        if n.role in ("principal", "proposed") and n.value is not None
    ]
    correction = re.search(
        r"\b(?:actually|i meant|instead|rather|sorry|nahi|correction)\b|नहीं|असल में|की जगह",
        q,
    )
    if amounts:
        changed = relative_amount(spoken, amounts, frame, operations)
        if changed is not None:
            frame["amount"] = [changed] if changed > 0 else []
        else:
            frame["amount"] = (
                amounts[-1:] if correction and not BOTH.search(q) else amounts
            )
    spans = []
    for m in TERM.finditer(spoken.replace(" more day", " day")):
        if (
            any(n.start == m.start() and n.role == "age" for n in roles)
            or m[2] == "year"
            and float(m[1]) >= 16
        ):
            continue
        try:
            d = duration(f"{m[1]} {m[2]}") + int(m[3] or 0)
        except ValueError:
            continue
        # Only a stand-alone increment uses the old term. A newly
        # specified base and increment always form a new absolute term.
        if not m[3] and len(frame.get("tenure", [])) == 1 and not spans:
            before = spoken[: m.start()].strip()
            after = spoken[m.end() :].strip()
            plus = re.search(
                r"\b(?:add|plus|increase|extend|badhao?)(?: the)?(?: term| tenure)?(?: just| by)?$|बढ़ा$",
                before,
            ) or re.match(
                r"(?:more|extra|longer|badha(?:o|na)?|बढ़ा|और|aur|jodo|जोड़)(?![\wऀ-ॣ])",
                after,
            )
            minus = re.search(
                r"\b(?:remove|subtract|minus|reduce)(?: by)?$", before
            ) or re.match(
                r"(?:less|shorter|hatao|ghata(?:o|na)?|हटा|घटा|कम|kam)(?![\wऀ-ॣ])", after
            )
            if (
                (plus or minus)
                and not BOTH.search(q)
                and not re.match(r"(?:और|aur) \d", after)
            ):
                d = frame["tenure"][0] + (-d if minus else d)
                operations.append(Operation.SUBTRACT if minus else Operation.ADD)
        spans.append(d)
    if re.search(
        r"first available|earliest available|shortest available|minimum term", q
    ):
        frame.pop("tenure", None)
    if (
        len(spans) == 1
        and not frame.get("tenure")
        and (
            re.search(
                r"(?:plus|add|subtract|minus|extend by) \d+ (?:day|month|year)", spoken
            )
            and len([n for n in roles if n.role == "tenure"]) == 1
            or re.search(
                r"^(?:and |aur |और )?\d+ (?:day|month|year) (?:more|less|extra|longer|और|aur|zyada|कम)(?![\wऀ-ॣ])",
                spoken,
            )
        )
    ):
        spans.clear()
    if spans:
        frame["tenure"] = spans[-1:] if correction and not BOTH.search(q) else spans
    return frame


def explicit(frame, text):
    """This turn's evidence only. Context can resolve an explicit relative change."""
    current = update({}, text)
    q = canonical(number_words(text))
    for name in ("tenure", "amount", "callable", "direction"):
        if name in current and name in frame:
            current[name] = frame[name]
    if REVERSE.search(q) and "direction" in frame:
        current["direction"] = frame["direction"]
    if (
        "amount" in frame
        and RELATIVE.search(q)
        and re.search(r"\d", digits(number_words(text)))
    ):
        current["amount"] = frame["amount"]
    if frame.get("variants") and (
        current.get("variants")
        or OTHER.search(q)
        or re.search(
            r"\b(?:plus|base|original|plain|instant|xpress|salary|nre|chartered accountant|company secretary)\b|प्लस|बेस|सीए|सीएस|सचिव|सेक्रेटरी|इंस्टेंट|चार्टर्ड",
            q,
        )
    ):
        current["variants"] = frame["variants"]
        if (
            "debit card" in frame.get("products", [])
            and current.get("products") == ["credit card"]
            and "credit" not in q
        ):
            current.pop("products")
    return current


SUBJECT_KEYS = ("products", "variants", "partners", "loan_product", "loan_partners")
EXTRA_PRODUCTS = {"upi", "sip", "demat", "fastag", "atm", "passbook"}


def subjects(previous, caller):
    """Project only closed public names. Do not bind amounts or query slots here."""
    from dialogue.questions import split

    spans = split(caller)
    if len(spans) != 1 or spans[0].private or CLEAR.fullmatch(caller):
        return {}
    q = canonical(caller)
    if re.search(
        r"\b(?:instead|correction|i meant|actually|nahi)\b|की जगह|नहीं", q
    ) and card_variants(q, {}):
        previous = {}
    _, current = product_frame(previous, re.sub(r"\blockers\b", "locker", q))
    if not PRODUCT.search(q) and (extra := ordered(EXTRA_PRODUCTS, q)):
        current = {"products": extra}
    return {k: current[k] for k in SUBJECT_KEYS if current.get(k)}


class CallState(list):
    """List interface for the existing bounded public exchange history.
    The agenda is never serialized to a prompt or appended to the history.
    """

    last_lookup = None

    def __init__(self, history=()):
        from dialogue.queries import Book

        super().__init__(history)
        self.queries = Book()
        self.frame = {}
        self.saved = None
        self.turn = 0
        self.numbers = []
        self.quoted = set()
        self.previous = {}
        self.request = resolve({}, {}, {}, "")
        self.items = []
        self.requests = {}
        self.held = []
        self.last_rows = ()
        self.prices = {}
        self.subjects = {}
        for caller, _ in history:
            self.apply(caller)
            self.subjects = subjects(self.subjects, caller)

    def clear_legacy(self):
        """No old comparisons or parsed conditions may cross a query-only turn."""
        self.frame = {}
        self.previous = {}
        self.numbers = []
        self.saved = None
        self.last_rows = ()
        self.quoted.clear()
        self.prices.clear()
        from dialogue.operations import Alternative, Request

        self.request = Request(Operation.CLEAR, {}, (Alternative(1, {}, {}, {}),), ())

    def remember(self, ids):
        self.last_rows = tuple(dict.fromkeys(ids))
        rows = [r for r in publication()["rows"] if r["id"] in self.last_rows]
        self.quoted = {
            r["value"] for r in rows if r["unit"] == "INR" and r["value"] is not None
        }
        if (
            len(rows) >= 2
            and len({(r["family"], r["attribute"], r["unit"]) for r in rows}) == 1
            and all(r["variant"] and r["unit"] in {"INR", "%"} for r in rows)
        ):
            self.prices = {key(r["variant"]): r["value"] for r in rows}

    def apply(self, caller):
        q = canonical(number_words(caller))
        operations = []
        self.turn += 1
        self.numbers = []
        frame = update(
            self.frame, caller, operations, numbers=self.numbers, quoted=self.quoted
        )
        op = operations[-1] if operations else None
        current = explicit(frame, caller)
        if CLEAR.fullmatch(q):
            frame = {}
            self.saved = None
            self.last_rows = ()
            op = Operation.CLEAR
        elif BACK.search(q) and self.previous:
            frame = update(self.previous, caller)
            op = Operation.RETURN
        elif self.saved and frame.get("products") == self.frame.get("products"):
            ref = reference(q, self.saved, self.frame)
            if ref and not set(ref).intersection(current):
                frame.update(ref)
                if "occurrence" not in self.frame:
                    frame.pop("occurrence", None)
                op = Operation.RETURN
        if frame.get("products") != self.frame.get("products"):
            self.prices = {}
            self.saved = None
        # An intervening request for clarification does not erase the
        # comparison. Resolve a relative reference from confirmed values.
        if len(self.prices) > 1 and set(frame.get("variants", [])) == set(self.prices):
            low = re.search(
                r"cheaper|lower|less expensive|कम है|kam hai", caller, re.IGNORECASE
            )
            high = re.search(
                r"costlier|higher|more expensive|ज़्यादा है|zyada hai",
                caller,
                re.IGNORECASE,
            )
            if bool(low) != bool(high):
                price = (min if low else max)(self.prices.values())
                names = [name for name, v in self.prices.items() if v == price]
                if len(names) == 1 and not re.search(
                    r"which|compare|दोनों|किसका|किसकी|dono", caller, re.IGNORECASE
                ):
                    frame["variants"] = names
        uncertain = set()
        if "tenure" not in frame and any(n.role == "tenure" for n in self.numbers):
            frame["tenure"] = []
            uncertain.add("tenure")
        if (
            "amount" in frame
            and any(n.role == "unassigned" for n in self.numbers)
            and not any(n.role == "principal" for n in self.numbers)
        ):
            uncertain.add("amount")
        # A projection from a stale or guessed parse has no caller evidence.
        for k in frame.keys() & self.frame.keys() - current.keys():
            if (
                frame[k] == self.frame[k]
                and not any(
                    a.conditions.get(k) == frame[k] for a in self.request.alternatives
                )
                and k not in self.request.axes
            ):
                uncertain.add(k)
        if words(
            r"(?:different|another|other|अलग|दूसरी|dusri|doosri) (?:customer )?(?:category|श्रेणी)",
            q,
        ):
            if "location_category" in self.frame and "location_category" not in current:
                frame["location_category"] = self.frame["location_category"]
                uncertain.add("location_category")
            if (
                "customer_category" in frame
                and self.frame.get("customer_category") == frame["customer_category"]
                and "customer_category" not in current
            ):
                uncertain.add("customer_category")
        if (
            words("alternative", q)
            and frame.get("variants")
            and "variants" not in current
        ):
            # An explicit request for an alternative supersedes the old variant.
            frame.pop("variants")
        if not any(n.role in ("principal", "proposed") for n in self.numbers):
            current.pop("amount", None)
        self.request = resolve(
            self.frame,
            frame,
            current,
            q,
            op,
            prior=self.request,
            turn=self.turn,
            uncertain=uncertain,
        )
        if self.request.axes and op != Operation.RETURN:
            self.saved = self.request
        self.previous = {} if op == Operation.CLEAR else self.frame
        self.frame = frame
        return self.frame
