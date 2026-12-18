"""Speak checked table cells without attributing an unlabelled rate to a product."""

import re
from dataclasses import replace

FIELDS = re.compile(
    r"\||(?<!\d )=|\b(?:Feature|Parameter|Column|Row)\s*:", re.IGNORECASE
)
GENERIC = {
    "benefit",
    "coverage",
    "details",
    "availability",
    "requirement",
    "particulars",
    "description",
    "amount",
    "value of benefit",
}
UNKNOWN = {
    "en": "I can't confirm how those figures apply. Which product should I check?",
    "hi": "इन आँकड़ों की शर्तें स्पष्ट नहीं हैं। आप किस उत्पाद की बात कर रहे हैं?",
    "hinglish": "In figures ki conditions clear nahi hain. Kaunsa product check karun?",
}


def row(line, lang):
    cells = [
        re.split(r"\s*=\s*", c.strip(" .।"), maxsplit=1)
        for c in re.split(r"\s*\|\s*", line)
    ]
    if len(cells[0]) != 2 or not all(cells[0]):
        return UNKNOWN[lang]
    heading, feature = cells[0]
    product = heading.casefold() in {
        "product",
        "account type",
        "plan type",
        "component",
    }
    lines = []
    for cell in cells[1:]:
        if len(cell) != 2 or not all(cell) or any(FIELDS.search(v) for v in cell):
            continue
        name, value = cell
        subject, attribute = (feature, name) if product else (name, feature)
        if name.casefold() in GENERIC:
            subject, attribute = "", feature
        if feature.lower() in {"lounge access", "airport lounge access"}:
            attribute = {
                "hi": "लाउंज की सुविधा",
                "hinglish": "lounge access",
                "en": "lounge access",
            }[lang]
            if count := re.fullmatch(r"(\d+)/year", value, re.IGNORECASE):
                lines.append(
                    {
                        "en": f"{subject} includes {count[1]} lounge visits per year.",
                        "hi": f"{subject} में साल में {count[1]} बार लाउंज जा सकते हैं।",
                        "hinglish": f"{subject} mein saal mein {count[1]} lounge visits milti hain.",
                    }[lang]
                )
                continue
        prefix = (
            (subject + " ")
            if subject
            else {"hi": "इसमें ", "hinglish": "Ismein ", "en": ""}[lang]
        )
        status = value.casefold()
        if status == "not mentioned":
            en = f"{attribute} isn't mentioned" + (
                f" for {subject}." if subject else "."
            )
            hi = f"{prefix}{'में ' if subject else ''}{attribute} का ज़िक्र नहीं है।"
            mix = (
                f"{prefix}{'mein ' if subject else ''}{attribute} ka mention nahi hai."
            )
        elif status in {"yes", "no", "not highlighted"}:
            verb = {
                "en": {
                    "yes": "offers",
                    "no": "doesn't include",
                    "not highlighted": "doesn't specify",
                },
                "hi": {
                    "yes": "मिलता है",
                    "no": "नहीं मिलता",
                    "not highlighted": "का ज़िक्र नहीं है",
                },
                "hinglish": {
                    "yes": "milta hai",
                    "no": "nahi milta",
                    "not highlighted": "ka zikr nahi hai",
                },
            }[lang][status]
            en = f"{subject or 'This product'} {verb} {attribute}."
            hi = f"{prefix}{'में ' if subject else ''}{attribute} {verb}।"
            if attribute.endswith("सुविधा"):
                hi = hi.replace("मिलता", "मिलती")
            mix = f"{prefix}{'mein ' if subject else ''}{attribute} {verb}."
        else:
            value = re.sub(
                r"/year\b",
                {"en": " per year", "hi": " सालाना", "hinglish": " saal mein"}[lang],
                value,
                flags=re.IGNORECASE,
            )
            en = (f"For {subject}, " if subject else "") + f"{attribute} is {value}."
            hi = (f"{subject} में " if subject else "") + f"{attribute} {value} है।"
            mix = (f"{subject} mein " if subject else "") + f"{attribute} {value} hai."
        lines.append({"en": en, "hi": hi, "hinglish": mix}[lang])
    return " ".join(lines) or UNKNOWN[lang]


# Writers may join checked rows with spaces, pipes or punctuation.
ROW_START = re.compile(
    r"(?:\s*[,;|]\s*|\s+)(?=(?:Benefit|Feature|Parameter|Product|Plan Type|Account Type)\s*=)",
    re.IGNORECASE,
)


def spoken(text, lang, citations=()):
    if not FIELDS.search(text):
        return text
    # A raw section header may precede a fully rendered rate without punctuation.
    # Keep the scoped sentence, never synthesize an extra rate from the headings.
    if "|" in text:
        from dialogue.answers import approved_passages

        for passage in approved_passages().values():
            header = passage["text"]
            if "|" in header and "=" not in header and text.startswith(header + " "):
                remainder = text[len(header) :].strip()
                if re.match(r"The (?:rate|fee|charge) |दर |ब्याज |Rate ", remainder):
                    return spoken(remainder, lang)
    # Recover omitted column labels only for an exact value pair in a cited row.
    for source in citations:
        raw = source.get("text", "")
        pair = re.fullmatch(r"Benefit = ([^|]+) \| Coverage = ([^|]+)", raw)
        if pair:
            text = text.replace(f"{pair[1]} | {pair[2]}", raw)
    text = ROW_START.sub("\n", text)
    lines = []
    for sentence in re.split(r"(?<=[?!।])\s+|(?<!Rs\.)(?<=\.)\s+(?=[A-Z])|\n+", text):
        if not sentence:
            continue
        rendered = row(sentence, lang) if FIELDS.search(sentence) else sentence
        if rendered != UNKNOWN[lang]:
            lines.append(rendered)
    return " ".join(lines) or UNKNOWN[lang]


def render_table(reply):
    text = spoken(reply.text, reply.language, reply.citations)
    return replace(reply, text=text) if text != reply.text else reply
