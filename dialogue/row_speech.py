"""SIMULATED public speech. The writer supplies syntax, the publication supplies facts."""

import re

from dialogue.tariffs import labels

# A closed set of function words lets the writer choose word order, emphasis
# and register. Every substantive noun, qualifier, unit and figure is a slot.
LINKS = {
    "en": "a an the for on with your this that here in case of to is comes would be it applies you pay get charged have at as works out costs amounts stands and if choose use using that's it's",
    "hi": "इस उस पर में के की का लिए आपको आपका आपकी आपके इसमें उसमें यहाँ यहां तो बात करें अगर आप चुनते चुनती हैं है लगेगा लगता लगती लगेगी देना होगा होगी पड़ता पड़ती पड़ेंगे बनता बनती मिलता मिलती मिलेगा मिलेगी रहता रहती चुकाना आता आती आएगा आएगी इस्तेमाल करने से",
    "hinglish": "is us ke ki ka liye ko par pe mein me aap aapko aapka aapki aapke toh to yahan yahaan usmein ismein hai hain agar chunein baat karein lagta lagti lagega lagegi dena hoga hogi padta padti banta banti milta milti milega milegi rahega rahegi hota hoti aata aati aayega aayegi use karne se",
}
SLOTS = ("{product}", "{attribute}", "{value}")


def checked_sentence(text, lang):
    """Reject the whole scaffold on any literal fact. Never sanitize by deletion."""
    if not isinstance(text, str) or len(text) > 180 or not text.endswith((".", "।")):
        return False
    if not all(
        text.count(token) == 1
        and re.search(r"(?<!\S)" + re.escape(token) + r"(?=[\s,.।])", text)
        for token in SLOTS
    ):
        return False
    rest = text[:-1]
    for token in SLOTS:
        rest = rest.replace(token, " ")
    words = rest.replace(",", " ").casefold().split()
    return 0 < len(words) <= 18 and set(words) <= set(LINKS[lang].split())


def choose(lang, en, hi, mix):
    return {"en": en, "hi": hi, "hinglish": mix}[lang]


def period(text, lang):
    text = text.lower()
    if match := re.fullmatch(r"for (\d+ years?) \(maximum\)", text):
        text = match[1]
    if match := re.fullmatch(r"(.+?)(?: & above but < | to less than )(.+)", text):
        lo, hi = (period(endpoint, lang) for endpoint in match.groups())
        return choose(
            lang,
            f"at least {lo} but less than {hi}",
            f"{lo} या उससे अधिक लेकिन {hi} से कम",
            f"{lo} ya usse zyada lekin {hi} se kam",
        )
    if lang == "en":
        return text
    replacements = {
        "months": ("महीने", "mahine"),
        "month": ("महीना", "mahina"),
        "days": ("दिन", "din"),
        "day": ("दिन", "din"),
        "years": ("साल", "saal"),
        "year": ("साल", "saal"),
        "to": ("से", "se"),
    }
    return re.sub(
        r"\b(months?|days?|years?|to)\b",
        lambda m: replacements[m[0].lower()][lang == "hinglish"],
        text,
        flags=re.IGNORECASE,
    )


def band(r, lang):
    """Translate each endpoint as a whole, keeping strict and inclusive bounds."""
    src = r["condition_sources"]
    lo = src.get("amount_above") or src.get("amount_min")
    hi = src.get("amount_below") or src.get("amount_max")

    def currency(value):
        if lang == "hi":
            value = (
                value.replace("crore", "करोड़")
                .replace("thousand", "हज़ार")
                .replace("Lakh", "लाख")
            )
        if r["conditions"].get("currency"):
            return r["conditions"]["currency"].upper() + " " + value
        return "₹" + value

    parts = []
    if lo:
        v = currency(lo)
        if "amount_above" in src:
            parts.append(choose(lang, f"above {v}", f"{v} से ज़्यादा", f"{v} se zyada"))
        else:
            parts.append(choose(lang, f"from {v}", f"{v} से शुरू", f"{v} se shuru"))
    if hi:
        v = currency(hi)
        if "amount_below" in src:
            parts.append(choose(lang, f"below {hi}", f"{v} से कम", f"{v} se kam"))
        else:
            parts.append(choose(lang, f"up to {v}", f"{v} तक", f"{v} tak"))
    return choose(lang, " and ", " और ", " aur ").join(parts)


def values(r, lang):
    facts = labels(r)
    product = r["product"]
    variant = r["variant"]
    attr = r["attribute"]
    price = r["display_text"].rstrip(".")
    if attr == "limit":
        price = re.sub("^Loan amount available ", "", price, flags=re.IGNORECASE)
    if attr == "tenure":
        price = period(price.removeprefix("Flexible tenure from "), lang)
    if attr == "uplift":
        price = price.removeprefix("Senior citizens receive ").removesuffix(
            " additional interest"
        )
    if attr == "minimum investment":
        price = price.removeprefix("Investment can start from as low as ")
    if product in ("fd", "rd", "fcnr", "lap"):
        product = product.upper()
    if r["family"] == "loan":
        product += " loan"
        if "tenure" in facts:
            product += " (" + facts["tenure"] + ")"
    if r["unit"] == "INR":
        if re.fullmatch(
            r"\((?:Annual|Monthly) fee\)\s*[-–]\s*[\d,]+", price, re.IGNORECASE
        ):
            price = "₹" + re.split(r"[-–]\s*", price)[-1]
        elif re.fullmatch(r"[\d,]+(?: A[MQ]B)?", price):
            price = "₹" + price
    price = re.sub(r"^Annual Card Membership Fee - ", "", price)
    if attr in ("monthly fee", "annual fee"):
        price = re.sub(
            r"^Rs\.\s*([\d,]+)(?: monthly fee| per annum)$",
            r"₹\1",
            price,
            flags=re.IGNORECASE,
        )
        if price.lower() in {"lifetime free card", "lifetime free"}:
            price = choose(lang, "waived for life", "आजीवन शून्य", "lifetime zero")
    if "period" in facts and facts["period"].rstrip(".").lower() not in price.lower():
        if facts["period"] == "Daily":
            price += choose(lang, " per day", " प्रतिदिन", " har din")
        else:
            price += " (" + facts["period"] + ")"
    if "rate_type" in facts:
        product = facts["rate_type"].lower() + "-rate " + product
    if r["display_text"].casefold() in {"no fee", "free", "₹ 0"}:
        price = choose(lang, "zero", "शून्य", "zero")
    if r["family"] in {"credit", "debit"}:
        if attr == "emi conversion":
            product = variant
            if lang != "en":
                price = price.replace(
                    "per transaction",
                    choose(lang, "", "प्रति ट्रांज़ैक्शन", "har transaction par"),
                ).replace("of amount", choose(lang, "", "राशि का", "of amount"))
                price = re.sub(r"^([\d.]+%) राशि का", r"राशि का \1", price).replace(
                    "Min ", choose(lang, "", "कम से कम ", "minimum ")
                )
        elif variant:
            if variant.lower() == "other":
                product = choose(
                    lang,
                    "other " + product + "s",
                    "बाकी " + product,
                    "baaki " + product + "s",
                )
            elif variant.lower().endswith(" account"):
                product = variant
            else:
                product = (
                    variant if "card" in variant.lower() else variant + " " + product
                )
        if "occurrence" in facts:
            product += " (" + facts["occurrence"] + ")"
    elif r["product"] == "transfer":
        channel = facts["channel"]
        direction = facts["direction"].lower()
        slab = band(r, lang)
        product = choose(
            lang,
            f"{direction.title()} {channel} transfers",
            f"{channel} से पैसे " + ("भेजने" if direction == "outward" else "मँगाने"),
            f"{channel} se paise "
            + ("bhejne" if direction == "outward" else "mangane"),
        )
        if slab:
            product = choose(
                lang,
                f"{product} {slab}",
                f"{channel} से {slab} भेजने",
                f"{channel} se {slab} bhejne",
            )
        if r["value"]:
            price = re.sub(r"/\s*transaction", "", price).strip() + choose(
                lang, " per transaction", " प्रति ट्रांज़ैक्शन", " har transaction par"
            )
        else:
            price = choose(lang, "Nil", "शून्य", "zero")
    elif attr == "rate" and r["family"] == "deposit":
        if "currency" in facts:
            product = facts["currency"] + " " + product
        else:
            residence = facts["residency"]
            if residence == "Domestic":
                residence = choose(lang, "domestic", "घरेलू", "domestic")
            category = (
                choose(lang, "senior citizen", "वरिष्ठ नागरिक", "senior citizen")
                if facts["customer_category"] == "senior"
                else choose(lang, "regular", "सामान्य", "regular")
            )
            product = f"{category} {residence} {facts['callable']} FD"
        price += choose(lang, " per annum", " सालाना", " saalana")

    elif attr == "rent":
        product = (
            facts["size"]
            + " locker "
            + choose(lang, "at a ", "के लिए ", "ke liye ")
            + facts["location_category"]
            + choose(lang, " branch", " शाखा", " branch")
        )
        attr = "annual rent"
    else:
        if variant:
            product = variant + " " + product
        if "channel" in facts:
            product += " " + facts["channel"].lower()
        if "vehicle" in facts:
            product = facts["vehicle"] + " " + product
        if "residency" in facts:
            product = facts["residency"] + " " + product
        if "location_category" in facts:
            product += " (" + facts["location_category"] + ")"
        if "direction" in facts:
            product = facts["direction"] + " " + product
        if "occurrence" in facts:
            product += " (" + facts["occurrence"] + ")"
        if r["product"] == "rd" and attr == "minimum deposit":
            attr = "minimum monthly installment"
    names = {
        "rate": ("interest rate", "ब्याज दर", "byaaj ki dar"),
        "annual fee": ("annual fee", "सालाना शुल्क", "saalana fee"),
        "monthly fee": ("monthly fee", "मासिक शुल्क", "monthly fee"),
        "fee": ("fee", "शुल्क", "charge"),
        "markup": ("foreign currency markup", "फ़ॉरेक्स मार्कअप", "forex markup"),
        "uplift": (
            "additional interest for senior citizens",
            "वरिष्ठ नागरिकों के लिए अतिरिक्त ब्याज",
            "senior citizens ka extra interest",
        ),
        "tenure": ("available tenure", "अवधि", "tenure"),
        "limit": ("loan limit", "लोन की सीमा", "loan limit"),
        "late payment": (
            "late payment charge",
            "देर से भुगतान का शुल्क",
            "late payment charge",
        ),
        "overdue interest": (
            "overdue interest",
            "बकाया राशि पर अतिरिक्त ब्याज",
            "overdue interest",
        ),
        "emi conversion": ("conversion fee", "कन्वर्ज़न शुल्क", "conversion charge"),
        "minimum balance": ("minimum balance", "न्यूनतम बैलेंस", "minimum balance"),
        "minimum deposit": ("minimum deposit", "न्यूनतम जमा राशि", "minimum deposit"),
        "minimum monthly installment": (
            "minimum monthly installment",
            "न्यूनतम मासिक किस्त",
            "minimum monthly instalment",
        ),
        "replacement fee": (
            "replacement fee",
            "कार्ड बदलने का शुल्क",
            "replacement charge",
        ),
        "processing fee": ("processing fee", "प्रोसेसिंग शुल्क", "processing fee"),
        "annual rent": ("annual rent", "सालाना किराया", "saalana kiraya"),
        "revolving interest": (
            "interest on revolving credit",
            "रिवॉल्विंग क्रेडिट पर ब्याज",
            "revolving credit ka interest",
        ),
    }
    return {
        "product": product,
        "attribute": choose(lang, *names[attr]) if attr in names else attr,
        "value": price,
    }


def sentence(r, lang, proposed=None):
    line = main_clause(r, lang, proposed)
    if r["family"] == "deposit" and r["attribute"] == "rate":
        term = period(labels(r)["tenure"], lang)
        amount = band(r, lang)
        if lang == "en":
            size = f" on deposits {amount}" if amount else ""
            return line.rstrip(".।") + f" for terms of {term}{size}."
        condition = choose(
            lang,
            "",
            f"यह दर {term} की अवधि के लिए है",
            f"Yeh rate {term} ke liye hai",
        )
        if amount:
            condition += choose(
                lang,
                "",
                f", जब जमा राशि {amount} हो",
                f", jab rakam {amount} ho",
            )
        line += " " + condition + ("।" if lang == "hi" else ".")
    return line


def main_clause(r, lang, proposed=None):
    """Realize only approved slots. Old recordings have no writer scaffold."""
    slots = values(r, lang)
    if checked_sentence(proposed, lang):
        return proposed.format_map(slots)
    product, attr, value = slots.values()
    # Older recordings have no slots. Preserve the source tariff terminology
    # for the direction, unit and billing cycle in their readback.
    if r["product"] == "transfer" and lang != "en":
        direction = labels(r)["direction"].title()
        channel = r["conditions"]["channel"].upper()
        slab = band(r, lang)
        product = f"{direction} {channel}"
        if not r["value"]:
            return choose(
                lang, "", f"{product} का शुल्क Nil है।", f"{product} ka charge Nil hai."
            )
        return choose(
            lang,
            "",
            f"{product} में {slab} भेजने पर हर transaction का शुल्क {r['display_text'].split('/')[0].strip()} है।",
            f"{product} mein {slab} bhejne par har transaction ka charge {r['display_text'].split('/')[0].strip()} hai.",
        )
    if r["attribute"] == "rent":
        attr = "annual rent"
    if r["display_text"].casefold() in {"no fee", "free", "₹ 0"}:
        return choose(
            lang,
            f"There is no {attr} for the {product}.",
            f"{product} पर कोई {attr} नहीं लगता।",
            f"{product} par koi {attr} nahi lagta.",
        )
    if r["product"] == "transfer":
        return choose(
            lang,
            f"The fee for {product} is {value}.",
            f"{product} पर {value} शुल्क लगता है।",
            f"{product} par {value} charge lagta hai.",
        )
    if r["family"] == "deposit" and r["attribute"] == "rate":
        return choose(
            lang,
            f"The rate for a {product} is {value}.",
            f"{product} पर आपको {value} ब्याज मिलता है।",
            f"{product} par aapko {value} byaaj milta hai.",
        )
    if r["attribute"] == "markup":
        return choose(
            lang,
            f"The {product} carries a {value} foreign currency markup.",
            f"{product} से विदेशी मुद्रा में भुगतान करने पर {value} मार्कअप लगता है।",
            f"{product} se foreign currency mein payment karne par {value} markup lagta hai.",
        )
    if lang == "en" and (
        r["product"] == "personal"
        and r["attribute"] == "limit"
        or r["attribute"] in ("tenure", "uplift", "minimum investment")
    ):
        return r["display_text"]
    return choose(
        lang,
        f"The {attr} for the {product} is {value}.",
        f"{product} के लिए {attr} {value} है।",
        f"{product} ke liye {attr} {value} hai.",
    )


def exception_pair(first, second):
    """Only actual exceptions in the same published card tariff may be joined."""
    if (
        first["family"] not in ("credit", "debit")
        or first["attribute"] != second["attribute"]
        or first["source_passages"][0] != second["source_passages"][0]
    ):
        return False
    if first["value"] == second["value"] or first["conditions"] != second["conditions"]:
        return False
    base = first["variant"].casefold()
    specific = second["variant"].casefold()
    if not base or not specific:
        return False
    if (
        first["attribute"] == "annual fee"
        and first["family"] == "debit"
        and specific.endswith(" account")
    ):
        from dialogue.answers import approved_passages

        # The left-hand cell is the card, not necessarily the account name.
        heading = (
            approved_passages()[first["source_passages"][0]]["text"]
            .split("|")[0]
            .casefold()
        )
        if base in heading and specific not in heading:
            return True
    return specific.startswith(base + " ") or base.startswith(("other", "all other"))


def exception_sentence(base, exceptions, lang, template=None):
    """The writer's main clause and all applicable exceptions share one sentence."""
    main = sentence(base, lang, template).rstrip(".।")
    suffix = []
    for r in exceptions:
        name = r["variant"]
        value = values(r, lang)["value"]
        if r["unit"] == "INR" and r["value"] == 0:
            clause = choose(
                lang,
                f"there's no charge for {name}",
                f"{name} पर कोई शुल्क नहीं लगता",
                f"{name} par koi charge nahi lagta",
            )
        else:
            clause = choose(
                lang,
                f"for {name} it's {value}",
                f"{name} पर यह {value} है",
                f"{name} par yeh {value} hai",
            )
        suffix.append(clause)
    return (
        main
        + choose(lang, ", but ", ", लेकिन ", ", lekin ")
        + choose(lang, ", and ", ", और ", ", aur ").join(suffix)
        + ("।" if lang == "hi" else ".")
    )


def query_sentence(r, lang):
    """Use local spoken units in executed tariffs, leaving legacy tapes intact."""
    if lang == "en":
        return sentence(r, lang)
    c = r["conditions"]
    if r["product"] == "locker":
        size = c["size"]
        category = c["location_category"].upper()
        price = values(r, lang)["value"]
        hindi = {
            "small": "छोटे",
            "medium": "मीडियम",
            "large": "बड़े",
            "extra large": "एक्स्ट्रा लार्ज",
            "file": "फ़ाइल",
        }[size]
        return choose(
            lang,
            "",
            f"श्रेणी {category} की शाखा में {hindi} लॉकर का सालाना किराया {price} है।",
            f"Branch category {category} mein {size.title()} locker ka saalana kiraya {price} hai.",
        )
    if r["product"] == "transfer" and lang == "hi":
        direction = "भेजने" if c.get("direction", "outward") == "outward" else "प्राप्त करने"
        price = values(r, lang)["value"].replace("ट्रांज़ैक्शन", "लेनदेन")
        slab = band(r, lang)
        return f"{c['channel'].upper()} से {slab + ' ' if slab else ''}पैसे {direction} का शुल्क {price} है।"
    line = sentence(r, lang)
    if lang == "hi":
        line = (
            line.replace("non-callable", "नॉन-कॉलेबल")
            .replace("callable", "कॉलेबल")
            .replace("units of currency", "मुद्रा इकाइयाँ")
        )
    return line
