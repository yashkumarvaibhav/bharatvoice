"""Evidence selection and speech for the pinned SIMULATED publication.

A row ID proposes a cell. Resolve caller evidence against the published siblings first. Neither prices nor labels are extracted from proposed speech.
"""

import re
from decimal import Decimal
from functools import cache

from dialogue.answers import approved_passages
from dialogue.binding import attributes
from dialogue.cache_checks import literal
from dialogue.calculation import compare, eligibility, quantity, threshold
from dialogue.call_state import BOTH, DIMENSIONS
from dialogue.conditions import CARDS, DANGER
from dialogue.grounding import Rejected
from dialogue.quantities import number_words, supported
from dialogue.row_speech import checked_sentence, exception_pair, sentence
from dialogue.tariffs import clarify, labels, number
from kb.rate_slots import digits
from kb.rate_table import key, matches, publication
from kb.retrieve import UNSAFE, canonical


@cache
def index():
    by_id, by_source = {}, {}
    for row in publication()["rows"]:
        by_id[row["id"]] = row
        by_source.setdefault(row["source_passages"][0], []).append(row)
    return by_id, by_source


def catalogue(p):
    rows = index()[1].get(p["id"], [])
    if not rows:
        return ""

    def label(r):
        c = labels(r)
        if r["product"] == "fd":
            c.pop("tenure", None)
            c.pop("amount", None)
        return " ".join(
            [
                r["id"].split(":")[-1],
                r["product"],
                r["attribute"],
                *c.values(),
                str(r["value"] if r["value"] is not None else "-"),
            ]
        )

    return " # " + " / ".join(map(label, rows))


def intent_attributes(q):
    tags = attributes(q)
    if "foreclosure" in tags:
        tags.add("pre-closure")
    if re.search(r"overdue|arrears|past due|बकाया|अतिरिक्त ब्याज", q):
        tags.add("overdue interest")
    for pattern, attr in [
        (
            r"(?:(?:annual|yearly|सालाना|वार्षिक) (?:membership |card )?(?:fee|charge|फीस|शुल्क)|membership fee)",
            "annual fee",
        ),
        (r"minimum balance|\b[am]qb\b|\bamb\b|न्यूनतम बैलेंस", "minimum balance"),
        (r"revolv", "revolving interest"),
        (r"cash advance|atm cash", "cash advance"),
        (r"monthly (?:fee|membership)", "monthly fee"),
        (r"minimum deposit|minimum instal", "minimum deposit"),
        (r"overlimit", "overlimit"),
        (r"late (?:payment|fee)", "late payment"),
        (r"interest|\brate\b|ब्याज|दर", "rate"),
        (r"emi conversion", "emi conversion"),
        (r"redemption|redeem", "reward redemption fee"),
    ]:
        if re.search(pattern, q):
            tags.add(attr)
    if "overdue interest" in tags:
        tags.discard("rate")
    return tags


def relevant(rows, q):
    tags = intent_attributes(canonical(q))
    return [r for r in rows if any(r["attribute"].startswith(a) for a in tags)]


def variant_options(rows, variants):
    if not variants:
        return rows
    found = []
    for name in variants:
        exact = [r for r in rows if key(r["variant"]) == name]
        named = exact or [r for r in rows if name in key(r["variant"]).split()]
        if not named and name in CARDS:
            named = [
                r
                for r in rows
                if r["variant"].lower().startswith(("all other", "other"))
            ]
        found.extend(named)
    if not found and set(variants) & {"ace", "ultra", "xcite"}:
        found = [r for r in rows if "xcite" in key(r["variant"])]
    # A different named tariff is not a default for an unlisted card.
    if (
        not found
        and set(variants) & CARDS
        and rows
        and all(r["family"] == "credit" and r["variant"] for r in rows)
        and all(
            r["attribute"] in {"annual fee", "monthly fee", "joining fee", "markup"}
            for r in rows
        )
    ):
        return []
    return found or rows


def applicable(r, frame):
    if (
        r["family"] == "loan"
        and frame.get("loan_product")
        and key(r["product"]) not in frame["loan_product"]
    ):
        return False
    c = r["conditions"]
    for name in (*DIMENSIONS, "amount", "tenure", "callable", "occurrence"):
        if name not in frame:
            continue
        if not (
            name in c
            or name in ("amount", "tenure")
            or name == "direction"
            and c.get("channel") == "imps"
        ):
            continue
        if not any(matches(r, {name: value}) for value in frame[name]):
            return False
    return True


def scope(rows, frame):
    eligible = [r for r in rows if applicable(r, frame)]
    return variant_options(eligible, frame.get("variants"))


def identity(r):
    """A slab, applicability category or period distinguishes legitimate prices."""
    return (
        r["family"],
        key(r["product"]),
        key(r["variant"]),
        r["attribute"],
        tuple(sorted(r["conditions"].items())),
    )


@cache
def contradictions():
    groups = {}
    for r in index()[0].values():
        groups.setdefault(identity(r), []).append(r)
    return {
        k: g for k, g in groups.items() if len({(r["value"], r["unit"]) for r in g}) > 1
    }


def conflicting_publication(row, lang):
    from dialogue.answers import say

    name = row["variant"] or row["product"]
    attribute = row["attribute"]
    return say(
        lang,
        "clarify",
        f"The published terms disagree on the {attribute} for {name}. Would you like to check a different variant or speak to a specialist?",
        f"{name} के लिए {attribute} की जानकारी मेल नहीं खाती। क्या आप दूसरा विकल्प देखना चाहेंगे या किसी प्रतिनिधि से बात करेंगे?",
        f"{name} ke {attribute} ki details match nahi karti. Doosra variant dekhein ya kisi representative se baat karein?",
    )


def issue(events, reason, decision, rows, fields=()):
    events.append(
        {
            "reason": reason,
            "decision": decision,
            "rows": [r["id"] for r in rows],
            "fields": sorted(fields),
        }
    )


def options(rows, lang):
    from dialogue.answers import say

    if rows and (prompt := clarify(rows, lang)):
        return prompt
    return say(
        lang,
        "clarify",
        "I found conflicting terms. Should I check another variant or connect you to the team?",
        "शर्तों में अंतर है। कोई दूसरा विकल्प देखूँ या आपको टीम से जोड़ूँ?",
        "Sharton mein farak hai. Doosra variant dekhun ya team se jodun?",
    )


def unavailable(row, lang, events, fields, edge=None):
    from dialogue.answers import Reply

    issue(events, "publication_exclusion", "unavailable", [row], fields)
    text = local(
        lang,
        "That combination is not available in the published table.",
        "यह संयोजन प्रकाशित तालिका में उपलब्ध नहीं है।",
        "Yeh combination published table mein available nahi hai.",
    )
    if edge:
        facts = labels(edge)
        name = facts.get("currency") or facts.get("residency", "")
        term = facts["tenure"]
        text += " " + local(
            lang,
            f"That term is outside the listed range. The nearest {name} term is {term}.",
            f"यह अवधि सीमा से बाहर है। निकटतम {name} अवधि {term} है।",
            f"Yeh term range ke bahar hai. Sabse paas ka {name} term {term} hai.",
        )
    return (
        [],
        False,
        Reply(
            lang,
            "answer",
            text,
            citations=tuple(approved_passages()[pid] for pid in row["source_passages"]),
        ),
    )


def uncertain_question(rows, field, lang):
    """One material distinction. Do not read transfer amounts or slab endpoints as prices."""
    from dialogue.answers import say

    label = "variant" if field == "variants" else field
    choices = list(dict.fromkeys(labels(r).get(label) for r in rows))
    choices = [c for c in choices if c]
    if len(choices) < 2 or field in {"amount", "tenure"}:
        if field == "amount":
            choices = ["the same amount", "a different amount"]
        elif field == "tenure":
            choices = ["the same tenure", "a different tenure"]
        else:
            return options(rows, lang)
    first, last = ", ".join(choices[:-1]), choices[-1]
    return say(
        lang,
        "clarify",
        f"Which applies, {first} or {last}?",
        f"कौन सा लागू है, {first} या {last}?",
        f"Kaunsa hai, {first} ya {last}?",
    )


def uncertain_scope(rows, frame, lang, events):
    for field in frame.get("_uncertain", ()):
        if field == "age":
            continue  # category carries the same evidence
        label = "variant" if field == "variants" else field
        if not any(label in labels(r) for r in rows):
            continue
        choices = scope(rows, frame)
        issue(events, "uncertain_condition", "clarify", choices, [field])
        return uncertain_question(choices or rows, field, lang)
    return None


def fd_scope(pool, current):
    """The standard offer is a labelled conditional quote. Never use a default
    to override a condition or to prove absence. A special deposit minimum
    needs evidence of the amount or an explicit request for that offer.
    """
    allowed = scope(pool, current)
    if len(allowed) <= 1:
        return allowed
    if "residency" not in current:
        allowed = [r for r in allowed if r["conditions"].get("residency") == "domestic"]
    if "amount" not in current and "callable" not in current:
        allowed = [r for r in allowed if "amount_min" not in r["conditions"]]
    return allowed


def direct(row, current, frame, q, lang, multiple, events):
    """Only caller-confirmed dimensions and published defaults constrain a cell."""
    family, product, attr = (row[k] for k in ("family", "product", "attribute"))
    siblings = [
        r
        for r in index()[0].values()
        if r["family"] == family and r["product"].casefold() == product.casefold()
    ]
    requested = relevant(siblings, q)
    attrs = {r["attribute"] for r in requested}
    fields = {
        name
        for name in (*DIMENSIONS, "tenure", "amount", "callable", "occurrence")
        if name in current and not applicable(row, {name: current[name]})
    }
    if (
        len(attrs) == 1
        and attr not in attrs
        and not multiple
        and attr != "gst"
        and not re.search(
            r"cheaper|costlier|lower|higher|कम है|ज़्यादा है|kam hai", q, re.IGNORECASE
        )
        and not ("interest" in attr and "rate" in attrs)
    ):
        fields.add("attribute")
    else:
        attrs = {attr}
    pool = [r for r in siblings if r["attribute"] in attrs]
    if prompt := uncertain_scope(pool, current, lang, events):
        return [], False, prompt
    variants = current.get("variants", [])
    if multiple and frame.get("comparison") and variants:
        variants = list(dict.fromkeys([*variants, *frame["comparison"]]))
    if variants and row["variant"] and row not in variant_options(pool, variants):
        # A base name may introduce its own exceptions. It does not
        # explicitly negate a more specific variant named by the writer.
        broad = (
            (multiple or re.search(r"waiver|exemption|छूट", q))
            and not frame.get("_member")
            and any(key(row["variant"]).startswith(v + " ") for v in variants)
        )
        general = multiple and any(
            exception_pair(row, other) for other in variant_options(pool, variants)
        )
        if not broad and not general:
            fields.add("variant")
    if (
        product == "fd"
        and attr == "rate"
        and not current.get("amount")
        and (
            current.get("callable") == [False]
            or "callable" not in current
            and row["conditions"].get("callable") is False
        )
        and q
    ):
        issue(events, "special_minimum", "clarify", [row], ["amount"])
        from dialogue.answers import say

        return (
            [],
            False,
            say(
                lang,
                "clarify",
                "What amount should I check for the non-callable deposit, or do you want to keep early withdrawal?",
                "बिना समयपूर्व निकासी वाली जमा के लिए कितनी राशि जाँचूँ, या आप निकासी की सुविधा रखना चाहते हैं?",
                "Non-callable deposit ka amount kya hai, ya aap early withdrawal rakhna chahenge?",
            ),
        )
    if product in {"fd", "fcnr"} and attr == "rate" and current.get("amount"):
        minimum = max(
            r["value"] for r in siblings if r["attribute"] == "minimum deposit"
        )
        if any(v < minimum for v in current["amount"]):
            minimum_row = next(
                r
                for r in siblings
                if r["attribute"] == "minimum deposit" and r["value"] == minimum
            )
            return unavailable(minimum_row, lang, events, ["amount"])
    if (
        fields
        and multiple
        and not frame.get("_member")
        and re.search(
            r"\b(?:compare|versus|vs|difference|cheaper|and|aur)\b|तुलना|अंतर|और",
            q,
            re.IGNORECASE,
        )
        and fields
        & {
            "size",
            "channel",
            "direction",
            "variants",
            "variant",
            "currency",
            "customer_category",
            "vehicle",
        }
    ):
        # When one leg is unknown, do not use the parsed leg to rewrite
        # the other proposal. Ask for the missing distinction instead.
        issue(events, "incomplete_comparison", "clarify", [row], fields)
        return [], False, options(pool, lang)
    if fields:
        case = dict(current)
        allowed = (
            fd_scope(pool, case)
            if product == "fd" and attr == "rate"
            else scope(pool, case)
        )
        if case.get("residency") and any("residency" in r["conditions"] for r in pool):
            # A generic domestic tariff cannot fill an overseas column.
            allowed = [
                r
                for r in allowed
                if r["conditions"].get("residency") in case["residency"]
            ]
        if (
            fields == {"residency"}
            and len(allowed) > 1
            and all("location_category" in r["conditions"] for r in allowed)
        ):
            # A branch-independent tariff is unambiguous only when all
            # locations have the identical published terms. Keep both labels.
            signatures = {
                (
                    r["variant"],
                    r["display_text"],
                    r["unit"],
                    r["effective_date"],
                    tuple(
                        sorted(
                            (k, v)
                            for k, v in r["conditions"].items()
                            if k != "location_category"
                        )
                    ),
                )
                for r in allowed
            }
            if len(signatures) == 1:
                issue(
                    events,
                    "uniform_branch_tariff",
                    "resolved",
                    [row, *allowed],
                    fields,
                )
                return allowed, True, None
        if len(allowed) == 1:
            issue(events, "independent_resolution", "resolved", [row, *allowed], fields)
            return allowed, True, None
        if (
            not allowed
            and product in ("fd", "fcnr")
            and attr == "rate"
            and not scope(pool, current)
            and len(current.get("tenure", [])) == 1
        ):
            edge = boundary(pool, case)
            if (
                edge
                or case.get("tenure")
                and any(
                    k in fields
                    for k in (
                        "customer_category",
                        "amount",
                        "callable",
                        "residency",
                        "tenure",
                    )
                )
            ):
                return unavailable(edge or row, lang, events, fields, edge)
        issue(events, "current_constraint", "clarify", [row, *allowed], fields)
        return [], False, options(allowed or [row, *pool], lang)
    if "variants" in frame.get("_obsolete", ()):
        issue(events, "superseded_variant", "kept", [row], ["variants"])
    if not multiple or frame.get("_member"):
        missing = (
            product == "locker"
            and not {"size", "location_category"} <= frame.keys()
            or product == "transfer"
            and (not frame.get("direction") or not frame.get("amount"))
            or product == "cheque return"
            and frame.get("direction") == ["inward"]
            and not frame.get("occurrence")
            or product == "fd"
            and attr == "rate"
            and not frame.get("tenure")
            and not re.search(
                "first available|earliest available|shortest available", q
            )
            or product == "fcnr"
            and attr == "rate"
        )
        if missing:
            allowed = scope(pool, current)
            if len(allowed) > 1 and (prompt := clarify(allowed, lang)):
                issue(events, "missing_dimension", "clarify", allowed)
                return [], False, prompt
    return [row], False, None


def select(c, frame, question, lang, multiple, events):
    """Return row(s), a correction bit and at most one local clarification."""
    by_id, by_source = index()
    rid = c.get("row_id")
    if rid:
        if rid not in by_id:
            raise Rejected("row_id")
        row = by_id[rid]
        if c.get("passage_id") and row["source_passages"][0] != c["passage_id"]:
            raise Rejected("source")
        cited = [row]
    else:
        cited = by_source.get(c["passage_id"], [])
    if not cited:
        return [], False, None
    current = frame
    if not rid and (prompt := uncertain_scope(cited, frame, lang, events)):
        return [], False, prompt
    # Only quote-only proposals need implicit column selection.
    frame = dict(frame)
    if not rid and cited[0]["product"] == "fd" and cited[0]["attribute"] == "rate":
        if frame.get("residency", ["domestic"]) == ["domestic"]:
            frame.setdefault("customer_category", ["regular"])
        frame.setdefault("callable", [True])
    family = cited[0]["family"]
    product = cited[0]["product"]
    products = current.get("products", [])
    hard = {
        "credit card",
        "debit card",
        "transfer",
        "cheque return",
        "locker",
        "fd",
        "rd",
        "fcnr",
    }
    if (
        product in hard
        and (
            rid or len(products) == 1 and not re.search(r"\band\b|और|\baur\b", question)
        )
        and products
        and set(products) <= hard
        and product not in products
    ):
        raise Rejected("product")
    if rid and products and len(products) == 1:
        expected = {
            "loan": "loan",
            "mutual fund": "investment",
            "fd": "deposit",
            "fcnr": "deposit",
            "rd": "deposit",
            "locker": "locker",
            "credit card": "credit",
            "debit card": "debit",
            "transfer": "payment",
            "cheque return": "payment",
        }
        if products[0] in expected and family != expected[products[0]]:
            raise Rejected("product")
    if family == "loan" and products == ["loan"]:
        if current.get("loan_product") and key(product) not in current["loan_product"]:
            raise Rejected("product")
        named = {
            key(r["product"])
            for r in by_id.values()
            if r["family"] == "loan"
            and key(r["product"])
            and re.search(
                r"\b" + re.escape(key(r["product"])) + r" loan\b", canonical(question)
            )
        }
        if named and key(product) not in named:
            raise Rejected("product")
    attrs = {r["attribute"] for r in cited}
    if rid:
        if c.get("product") and key(c["product"]) != key(product):
            raise Rejected("product")
        if c.get("attribute") and c["attribute"] not in attrs:
            raise Rejected("attribute")
        return direct(row, current, frame, question, lang, multiple, events)
    pool = [
        r
        for r in by_id.values()
        if r["family"] == family and r["product"].casefold() == product.casefold()
    ]
    if c.get("product") and key(c["product"]) != key(product):
        raise Rejected("product")
    if c.get("attribute") and c["attribute"] not in attrs:
        raise Rejected("attribute")
    pool = [r for r in pool if r["attribute"] in attrs]
    if (
        frame.get("partners")
        and len(frame.get("variants", [])) == 1
        and re.search(
            r"same|compare|and |both|as |other|kam|more|less|lower|higher",
            question,
            re.IGNORECASE,
        )
    ):
        frame["variants"] = frame["partners"]
    if product == "fd" and "rate" in attrs:
        minimum = max(
            (
                r["value"]
                for r in by_id.values()
                if r["product"] == "fd" and r["attribute"] == "minimum deposit"
            ),
            default=0,
        )
        if any(value < minimum for value in frame.get("amount", [])):
            raise Rejected("below_minimum")
        frame.setdefault("residency", ["domestic"])
    allowed = scope(pool, frame)
    ids = {r["id"] for r in allowed}
    picked = [r for r in cited if r["id"] in ids]
    corrected = False
    if not picked:
        edge = (
            boundary(pool, frame) if not allowed and not scope(pool, current) else None
        )
        if edge and edge in cited:
            return unavailable(edge, lang, events, ["tenure"], edge)
        else:
            corrected = True
            picked = allowed if len(allowed) == 1 else []
            issue(
                events,
                "quote_scope",
                "corrected" if picked else "clarify",
                cited + picked,
            )
            if not picked:
                return [], False, options(allowed or cited, lang)
    # Quote recordings identify a passage and a verbatim span.
    exact = [r for r in picked if literal(r["display_text"]) in literal(c["quote"])]
    picked = exact or picked
    if (not exact or len(exact) > 1) and not (
        len({r["attribute"] for r in picked}) > 1
        and (multiple or len(exact) == len(cited) and "and" in question)
    ):
        picked = relevant(picked, question) or picked
    if len(picked) > 1:
        same = (
            len(
                {
                    (r["attribute"], r["unit"], r["value"], r["display_text"])
                    for r in picked
                }
            )
            == 1
        )
        compared = BOTH.search(canonical(question)) or any(
            isinstance(v, list) and len(v) > 1
            for k, v in frame.items()
            if k not in ("partners", "recent_variants")
        )
        separate = len({r["attribute"] for r in picked}) > 1
        if not same and not (not corrected and (compared or separate)):
            prompt = clarify(picked, lang)
            if prompt:
                return [], False, prompt
            raise Rejected("conflict")
    return picked, corrected, None


FINANCE = re.compile(
    r"[%₹$€£]|\b(?:rs|inr|usd|gbp|eur|cad|paisa|paise|rupees?|rupay[ae]|percent\w*|pratishat|lakh\w*|crore\w*|thousand|hundred|million|free|nil|waiv\w*|zero)\b|रुप[यए]|पैस[ेा]|प्रतिशत|लाख|करोड़|ह[ज़ज]ा|मुफ्त|शून्य",
    re.IGNORECASE,
)
RESTRICT = re.compile(
    r"\b(?:eligib\w*|qualif\w*|only|up ?to|min(?:imum)?|max(?:imum)?|at least|at most|less than|more than|above|below|subject to|not|no|never|except\w*|unless|if|without|may|must|cannot|unavailable|select(?:ed)?|certain|depending|required|limited|restricted|excluding|applicable|per|once|provided|conditional|contingent|capped|valid until|upon approval)\b",
    re.IGNORECASE,
)
AFFIRM = re.compile(
    r"^(?:(?:yes|haan|han|ji|हाँ|हां|जी)(?=\s|[,!.।:—-]|$)[\s,!.।:—-]*)+", re.IGNORECASE
)


def description(p, c, caller, history, lang):
    """Preserve the complete source restriction even if a short quote elides it."""
    body = p["text"].strip()
    proposed = AFFIRM.sub("", c.get("say", "").strip())
    if UNSAFE.search(body):
        raise Rejected("unsafe")
    if (
        not proposed
        or FINANCE.search(body)
        or RESTRICT.search(body)
        or FINANCE.search(proposed)
        or p["page"]
    ):
        # A complete approved sentence, including its qualifiers, is the
        # authority. No model paraphrase can narrow or expand the promise.
        if lang == "en" and re.match(r"^.+(?<! is) available in ", body):
            return body.replace(" available in ", " is available in ", 1)
        return body
    if DANGER.search(proposed) or UNSAFE.search(proposed):
        raise Rejected("unsafe")
    if re.search(r"\d", body + digits(number_words(proposed))):
        # Keep nonfinancial durations and ages in the caller's language.
        if re.search(
            r"fees?|charges?|cost|interest|limits?|balance|amount|price|दर|शुल्क|ब्याज|रकम|कीमत|पैसा|दाम",
            proposed,
            re.IGNORECASE,
        ) or not re.search(r"months?|years?|days?|age", body, re.IGNORECASE):
            return body
        _, missing = supported(
            proposed, literal(c["quote"]), [caller, *[q for q, _ in history]]
        )
        if missing:
            raise Rejected("number")
    if re.search(
        r"\b(?:everywhere|always|guaranteed|unlimited|never|without|not|no|nahi)\b|नहीं|हर जगह",
        proposed,
        re.IGNORECASE,
    ):
        return body
    return proposed


def local(lang, en, hi, mix):
    return {"en": en, "hi": hi, "hinglish": mix}[lang]


def render(r, lang, template=None):
    return sentence(r, lang, template)


def derived(rows, q, frame, lang, op=""):
    """Only like-for-like flat tariffs and stated percentage bases."""
    if len(rows) == 1 and rows[0]["attribute"] == "non-maintenance charges":
        rule = rows[0]["display_text"]
        condition = re.fullmatch(
            r"waived if customer has an? ([a-z ]+) with (au)(?: sfb)?",
            rule,
            re.IGNORECASE,
        )
        if (
            condition
            and re.search(
                r"\b"
                + re.escape(condition[1])
                + r" (?:at|with|from) "
                + condition[2]
                + r"\b",
                q,
                re.IGNORECASE,
            )
            and not re.search(
                r"\b(?:no|not|inactive|without|expired|nahi|closed)\b|नहीं",
                q,
                re.IGNORECASE,
            )
        ):
            return local(
                lang,
                "Under that condition the charge is waived.",
                "इस शर्त पर शुल्क माफ़ है।",
                "Is shart par charge maaf hai.",
            )
    if len(rows) >= 2:
        return compare(rows, q, lang, op)
    if (
        len(rows) != 1
        or rows[0]["unit"] not in ("INR", "%")
        or rows[0]["value"] is None
    ):
        return ""
    r = rows[0]
    display = r["display_text"]
    price = Decimal(str(r["value"]))
    total = None
    detail = ""
    count = quantity(r, q)
    if count > 1 and r["unit"] == "INR":
        total = price * count
    if result := threshold(r, frame, lang):
        return result
    if (
        r["unit"] == "%"
        and not re.search(
            r"minimum|maximum|पहले से|कम से कम|at least|flat fee", q, re.IGNORECASE
        )
        and len(frame.get("amount", [])) == 1
        and r["attribute"]
        in {
            "late payment",
            "payment return",
            "cash advance",
            "emi conversion",
            "overlimit",
        }
    ):
        total = price * frame["amount"][0] / 100
        if r["attribute"] in ("emi conversion", "cash advance"):
            principal = number(frame["amount"][0])
            detail = f"{number(price)}% × ₹{principal} = ₹{number(total)}. "
        if r["attribute"] == "cash advance" and r["variant"] == "other":
            detail += local(
                lang,
                "Only Zenith+ and Traverse (NRI) have zero cash advance fees. Standard Zenith is outside this waiver. ",
                "केवल Zenith+ और Traverse (NRI) पर नकद निकासी शुल्क शून्य है। सामान्य Zenith पर यह छूट नहीं है। ",
                "Sirf Zenith+ aur Traverse (NRI) par cash advance fee zero hai. Standard Zenith par yeh waiver nahi hai. ",
            )
        for label, limit in re.findall(
            r"(min(?:imum)?|maximum|or)\s*₹\s*([\d,]+)", display, re.IGNORECASE
        ):
            total = (min if label.lower() == "maximum" else max)(
                total, Decimal(limit.replace(",", ""))
            )
    if (
        r["unit"] == "%"
        and r["attribute"] == "processing fee"
        and len(frame.get("amount", [])) == 1
        and "loan amount" in display.lower()
        and re.search(
            r"example|calculate|how much|kitna|उदाहरण|कितना", q, re.IGNORECASE
        )
    ):
        amount = "₹" + number(price * frame["amount"][0] / 100)
        return local(
            lang,
            f"At that percentage alone, the amount would be {amount}.",
            f"केवल उस प्रतिशत पर राशि {amount} होगी।",
            f"Sirf us percentage par amount {amount} hoga.",
        )
    if total is None:
        return ""
    value = "₹" + number(total)
    if "gst" in display.lower():
        value += (
            local(lang, " before GST", " जीएसटी से पहले", " GST se pehle")
            if re.search(
                r"before (?:tax|gst)|pre[ -]?tax|बिना|से पहले|se pehle", q, re.IGNORECASE
            )
            else " + GST"
        )
    if count > 1:
        value = f"{count} × ₹{number(price)} = {value}"
    return detail + local(
        lang, f"That comes to {value}.", f"कुल {value} है।", f"Total {value} hai."
    )


# Concrete service names only. Generic product words, prices and attributes
# are handled separately by the applicability and row selection checks.
SERVICES = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"(?:emi|instal+ment|किस्त).{0,16}(?:date|तारीख).{0,15}(?:change|shift|बदल)|reschedul|change.{0,15}(?:emi|instal+ment) date",
        r"\bpass[ -]?books?\b|पास\s*बुक",
        r"\b(?:cheque|check)[ -]?books?\b|चेक\s*बुक",
        r"\b(?:demand draft|bank draft)s?\b|डिमांड ड्राफ्ट",
        r"\b(?:duplicate|physical|paper) statements?\b|\bstatement duplication\b|डुप्लिकेट स्टेटमेंट",
        r"\bstop[ -]?payment\b|स्टॉप पेमेंट",
        r"\b(?:sms|text) alerts?\b|एसएमएस अलर्ट",
        r"\b(?:e[ -]?statements?|electronic statements?)\b|ई[ -]?स्टेटमेंट",
    )
)
EMPLOYEE = re.compile(
    r"\b(?:employees?|staff|workers?|karmachari\w*)\b|कर्मचार[ीि]\w*|स्टाफ", re.IGNORECASE
)
BENEFIT = re.compile(
    r"\b(?:discounts?|concessions?|waivers?|special|preferential|rebates?|ch[h]?oot)\b|छूट|रियायत|डिस्काउंट|विशेष",
    re.IGNORECASE,
)


def mentions_subject(question, passages):
    evidence = " ".join(" ".join([*p["section"], p["text"]]) for p in passages)
    named = [s for s in SERVICES if s.search(question)]
    if len(named) == 1 and not named[0].search(evidence):
        return False
    if BENEFIT.search(question) and (group := EMPLOYEE.search(question)):
        if not EMPLOYEE.search(evidence):
            return False
        # A benefit for one employer cannot establish another's eligibility.
        before = question[: group.start()].casefold().split()
        if before and before[-1] not in {
            "for",
            "to",
            "an",
            "the",
            "do",
            "are",
            "as",
            "bank",
            "के",
            "की",
            "ko",
            "kya",
            "क्या",
        }:
            return before[-1] in evidence.casefold().split()
    return True


def subject_supported(question, claim):
    row = index()[0].get(claim.get("row_id"))
    ids = row["source_passages"] if row else [claim.get("passage_id")]
    passages = [approved_passages()[pid] for pid in ids if pid in approved_passages()]
    return not passages or mentions_subject(question, passages)


def bind(c, frame, q, lang, history, multiple=False, events=None, *, subject_span=None):
    subject_span = subject_span or q
    if events is None:
        events = []
    if not c.get("row_id"):
        p = approved_passages().get(c["passage_id"])
        quote = literal(c["quote"])
        if not p or not quote:
            raise Rejected("quote")
        if quote not in literal(p["text"]):
            # A complete verbatim paragraph can identify its own unique
            # source within the same product. Never infer a table or price.
            candidates = [
                v
                for v in approved_passages().values()
                if v["source"] == p["source"]
                and v["section"][:1] == p["section"][:1]
                and not v["page"]
                and v["id"] not in index()[1]
                and len(quote) >= 24
                and literal(v["text"]) == quote
                and not FINANCE.search(v["text"])
            ]
            if len(candidates) != 1:
                raise Rejected("quote")
            p = candidates[0]
            if not mentions_subject(subject_span, [p]):
                raise Rejected("subject")
            return [p["text"]], [p["id"]], [], None
    if not subject_supported(subject_span, c):
        raise Rejected("subject")
    try:
        rows, corrected, prompt = select(c, frame, q, lang, multiple, events)
    except Rejected as exc:
        rid = c.get("row_id")
        if rid and rid in index()[0]:
            issue(events, str(exc), "clarify", [index()[0][rid]])
            return [], [], [], options([], lang)
        raise
    if prompt:
        if prompt.kind == "answer":
            return [prompt.text], [p["id"] for p in prompt.citations], [], None
        if not c.get("row_id"):
            issue(
                events, "quote_options", "clarify", index()[1].get(c["passage_id"], [])
            )
        return [], [], [], prompt
    if not rows:
        lines = [description(p, c, q, history, lang)]
        # Adjacent opening instructions carry an explicit verification method.
        if re.search(r"online|digitally", p["text"], re.IGNORECASE) and re.search(
            r"open|application|खोल|khol", q, re.IGNORECASE
        ):
            from kb.chunks import parent, sections

            related = [
                s
                for s in sections()[parent(p)]
                if re.search(r"video kyc", s["text"], re.IGNORECASE)
                and not UNSAFE.search(s["text"])
            ]
            if len(related) == 1 and related[0] != p:
                step = related[0]
                return (
                    [p["text"].rstrip(".") + " — " + step["text"]],
                    [p["id"], step["id"]],
                    [],
                    None,
                )
        if conclusion := eligibility(p, q, lang):
            lines.append(conclusion)
        return lines, [p["id"]], [], None
    for r in rows:
        if conflict := contradictions().get(identity(r)):
            issue(events, "conflicting_publication", "clarify", conflict)
            return [], [], [], conflicting_publication(r, lang)
    ids = list(dict.fromkeys(s for r in rows for s in r["source_passages"]))
    if not mentions_subject(subject_span, [approved_passages()[pid] for pid in ids]):
        raise Rejected("subject")
    traces = []
    lines = []
    for r in rows:
        template = c.get("say") if c.get("row_id") else None
        if template and not checked_sentence(template, lang):
            issue(events, "unsafe_wording", "rendered_from_row", [r])
            template = None
        line = render(r, lang, template)
        if (
            r["product"] in ("fd", "fcnr")
            and frame.get("tenure")
            and not applicable(r, {"tenure": frame["tenure"]})
            and (
                not c.get("row_id")
                or any(
                    event["reason"] == "published_boundary" and r["id"] in event["rows"]
                    for event in events
                )
            )
        ):
            line = (
                local(
                    lang,
                    "That term is outside the listed range. ",
                    "यह अवधि सूची में नहीं है। ",
                    "Woh tenure listed nahi hai. ",
                )
                + line
            )
        lines.append(line)
        traces.append(
            {
                "row": r["id"],
                "requested": None if c.get("_omitted") else c.get("row_id"),
                "decision": "completed"
                if c.get("_omitted")
                else "resolved"
                if corrected
                else "accepted",
                "template": template,
                "corrected": corrected,
                "text": line,
                "language": lang,
            }
        )
    return lines, ids, traces, None


def question(text, lang):
    from dialogue.answers import Reply

    text = re.split(r"(?<=[?？])", text, maxsplit=1)[0].strip()
    if (
        text.endswith(("?", "？"))
        and len(text) <= 180
        and not (
            FINANCE.search(text)
            or DANGER.search(text)
            or UNSAFE.search(text)
            or re.search(r"\d", digits(number_words(text)))
        )
    ):
        return Reply(lang, "clarify", text)
    return None


def compact(rows, frame, q, lang):
    if lang != "en" or not rows:
        return ""
    if (
        len(rows) == 1
        and rows[0]["product"] == "fd"
        and rows[0]["attribute"] == "rate"
        and all(
            len(frame.get(k, [])) == 1
            for k in ("residency", "tenure", "amount", "callable", "customer_category")
        )
        and applicable(rows[0], frame)
    ):
        return f"The rate is {rows[0]['display_text']} per year."
    if (
        all(r["attribute"] == "revolving interest" for r in rows)
        and "monthly" in q
        and not re.search("annual|year|difference|how much more", q)
    ):
        variants = frame.get("variants", [])
        if {key(r["variant"]) for r in rows} == set(variants):
            ordered = sorted(rows, key=lambda r: variants.index(key(r["variant"])))
            return (
                " and ".join(
                    f"{r['variant']} charges {r['display_text'].split(' (')[0]}"
                    for r in ordered
                )
                + "."
            )
    return ""


def boundary(rows, frame):
    if (
        not rows
        or len(frame.get("tenure", [])) != 1
        or not all("tenure_min_days" in r["conditions"] for r in rows)
    ):
        return None
    term = frame["tenure"][0]
    candidates = scope(rows, {k: v for k, v in frame.items() if k != "tenure"})
    if not candidates:
        return None
    low = min(r["conditions"]["tenure_min_days"] for r in candidates)
    high = max(r["conditions"]["tenure_max_days"] for r in candidates)
    if low <= term <= high:
        return None
    limits = [
        r for r in candidates if matches(r, {"tenure": low if term < low else high})
    ]
    return limits[0] if len(limits) == 1 else None


def outside_term(last_rows, previous, frame, question):
    """Use a prior cited rate only to state a verified boundary on a changed term."""
    if (
        len(last_rows) != 1
        or len(frame.get("tenure", [])) != 1
        or len(question.split()) > 12
    ):
        return False
    r = index()[0][last_rows[0]]
    if (
        r["product"] not in ("fd", "fcnr")
        or r["attribute"] != "rate"
        or frame.get("products") != previous.get("products")
    ):
        return False
    if not any(
        frame.get(k) != previous.get(k)
        for k in ("tenure", "residency", "callable", "currency")
    ):
        return False
    if re.search(
        r"charge|fee|penalty|tax|renew|insurance|eligib|process|शुल्क|टैक्स",
        question,
        re.IGNORECASE,
    ):
        return False
    case = {k: v for k, v in frame.items() if k != "tenure"}
    if r["product"] == "fd":
        for name in ("residency", "customer_category", "callable"):
            case.setdefault(name, [r["conditions"][name]])
    rows = scope(
        [
            v
            for v in index()[0].values()
            if v["product"] == r["product"] and v["attribute"] == "rate"
        ],
        case,
    )
    return boundary(rows, case | {"tenure": frame["tenure"]})


def missing_dimension(rows, frame, question, lang):
    """Two different prices for one unspecified condition are not a comparison."""
    if (
        len(rows) < 2
        or len({(r["product"], r["attribute"], r["variant"]) for r in rows}) != 1
    ):
        return None
    if (
        len({r["value"] for r in rows}) == 1
        or BOTH.search(canonical(question))
        or re.search(
            r"slabs?|branches|categories|range|अलग-अलग|सभी", question, re.IGNORECASE
        )
    ):
        return None
    for name in ("vehicle", "location_category", "size", "direction", "occurrence"):
        choices = {r["conditions"].get(name) for r in rows}
        if name not in frame and None not in choices and len(choices) > 1:
            return clarify(rows, lang)
    return None


def conflicting_basis(last_rows, rows, question, lang):
    """A benefit mentioned for a different residency need not change the deposit."""
    if len(last_rows) != 1 or len(rows) != 1:
        return None
    previous = index()[0][last_rows[0]]
    current = rows[0]
    if not all(
        r["product"] == "fd" and r["attribute"] == "rate" for r in (previous, current)
    ):
        return None
    if previous["conditions"]["residency"] == current["conditions"]["residency"]:
        return None
    q = canonical(question)
    if re.search(
        r"\b(?:extra|additional|bonus|uplift)\b|अतिरिक्त|अधिक ब्याज", q
    ) and not re.search(
        r"\b(?:switch|replace|instead|make|change|shift|assume)\b|बदल|की जगह", q
    ):
        return clarify([previous, current], lang)
    return None


def checked_context(request, context):
    status = request.alternatives[0].status
    weak = [k for k, v in status.items() if v == "uncertain"]
    obsolete = [k for k, v in status.items() if v == "obsolete"]
    return {k: v for k, v in context.items() if k not in weak} | {
        "_uncertain": weak,
        "_obsolete": obsolete,
    }


def operands(claims, request, context):
    """Assign by applicability, independent of proposal order. Recover omitted
    members only from a unique published cell of the requested tariff.
    """
    context = checked_context(request, context)
    plain = [(c, context, None) for c in claims]
    if not request.axes or not claims:
        return plain
    rows = index()[0]
    cited = [rows.get(c.get("row_id")) for c in claims]
    if not all(cited):
        return plain
    if request.axes == ("loan_product",) and all(r["family"] == "loan" for r in cited):
        grouped = []
        for c, row in zip(claims, cited, strict=True):
            members = [
                a
                for a in request.alternatives
                if applicable(row, {"loan_product": a.conditions["loan_product"]})
            ]
            if len(members) != 1:
                return plain
            a = members[0]
            grouped.append(
                (
                    c,
                    checked_context(request, a.confirmed()) | {"_member": True},
                    a.position,
                )
            )
        return grouped
    if len({(r["product"], r["attribute"]) for r in cited}) != 1:
        return plain
    first = cited[0]
    pool = [
        r
        for r in rows.values()
        if (r["product"], r["attribute"]) == (first["product"], first["attribute"])
    ]
    if not all(
        k in ("variants", "tenure", "amount") or any(k in r["conditions"] for r in pool)
        for k in request.axes
    ):
        return plain
    if "variants" in request.axes and not any(r["variant"] for r in pool):
        return plain
    pending = list(range(len(cited)))
    assigned = {}
    cases = []
    for a in request.alternatives:
        case = checked_context(request, a.confirmed())
        allowed = scope(pool, case)
        cases.append((a, case, allowed))
        for i in pending:
            if cited[i] in allowed:
                assigned[a.position] = claims[i]
                pending.remove(i)
                break
    result = []
    for a, case, allowed in cases:
        c = assigned.get(a.position)
        if c is None:
            if pending:
                c = claims[pending.pop(0)]
            elif len(allowed) == 1:
                c = {"row_id": allowed[0]["id"], "_omitted": True}
            else:
                # Let the normal local resolver ask for the missing qualifier.
                c = {"row_id": first["id"], "_omitted": True}
        result.append((c, case | {"_member": True}, a.position))
    # Other genuine exceptions and additional clauses retain their own evidence.
    result.extend(
        plain[i]
        for i in pending
        if cited[i] not in [rows.get(c.get("row_id")) for c, _, _ in result]
    )
    return result


def prefer_sheet(claims, frame, q, events):
    """Find dated equivalents by product, attribute and variant, never by value.
    Keep product-only rules distinct from the dated tariff.
    """
    rows, by_source = index()
    output = []
    for c in claims:
        source = approved_passages().get(c.get("passage_id"))
        row = rows.get(c.get("row_id"))
        if not row and source and len(by_source.get(source["id"], [])) == 1:
            row = by_source[source["id"]][0]
        if row and row["effective_date"] or not row and not source:
            output.append(c)
            continue
        if row:
            product, attribute, variant = (
                row["product"],
                row["attribute"],
                key(row["variant"]),
            )
            source = approved_passages()[row["source_passages"][0]]
        else:
            heading = key(source["section"][0]) if source["section"] else ""
            if not (
                "savings" in heading
                and "shortfall" not in source["text"].casefold()
                and re.search(
                    r"\b(?:A[QM]B|average (?:monthly|quarterly) balance|balance requirement)\b",
                    source["text"],
                    re.IGNORECASE,
                )
            ):
                output.append(c)
                continue
            product, attribute, variant = (
                "savings",
                "minimum balance",
                heading.removesuffix(" savings"),
            )
        if product == "savings" and attribute in {
            "average monthly balance (amb)",
            "savings account balance",
            "amb requirement",
        }:
            attribute = "minimum balance"
        if product == "savings" and attribute in {
            "annual debit card fee",
            "debit card fee",
        }:
            product, attribute, variant = (
                "debit card",
                "annual fee",
                variant + " savings",
            )
        peers = [
            r
            for r in rows.values()
            if r["effective_date"]
            and r["product"] == product
            and r["attribute"] == attribute
            and key(r["variant"]) == variant
            and applicable(r, frame)
        ]
        if not peers:
            output.append(c)
            continue
        same = len({(r["unit"], r["display_text"]) for r in peers}) == 1
        if not same:
            output.append(c)
            continue
        text = source["text"]
        alternatives = re.search(
            r"\b(?:alternative|eligibility|qualify|instead|fd|criteria|option)\b|विकल्प|पात्रता",
            q,
            re.IGNORECASE,
        )
        if peers[0]["value"] == 0 and re.search(
            r"no minimum balance|zero balance", text, re.IGNORECASE
        ):
            output.extend({"row_id": r["id"]} for r in peers)
            output.append(c)
            continue
        if (
            not alternatives
            and any(
                tag in text.upper() and tag in peers[0]["display_text"]
                for tag in ("AMB", "AQB")
            )
            and str(peers[0]["value"]) in re.findall(r"\d+", text.replace(",", ""))
        ):
            output.extend({"row_id": r["id"]} for r in peers)
            output.append(c)
            continue
        issue(events, "dated_tariff", "preferred", peers)
        output.extend({"row_id": r["id"]} for r in peers)
        if alternatives and re.search(
            r"\b(?:FD|alternative|eligibility)\b", text, re.IGNORECASE
        ):
            output.append(c | {"_criterion": True})
    return output
