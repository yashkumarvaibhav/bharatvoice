"""Speak checked table cells without attributing an unlabelled rate to a product."""

import re
from dataclasses import replace

FIELDS = re.compile(
    r"\||(?<!\d )=|\b(?:Feature|Parameter|Column|Row)\s*:", re.IGNORECASE
)
GENERIC = {
    "benefit",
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
    if len(cells) < 2 or not all(len(c) == 2 and all(c) for c in cells):
        return UNKNOWN[lang]
    heading, feature = cells[0]
    product = heading.casefold() in {
        "product",
        "account type",
        "plan type",
        "component",
    }
    lines = []
    for name, value in cells[1:]:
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
        if status in {"yes", "no", "not highlighted"}:
            verb = {
                "en": {
                    "yes": "includes",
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
            en = f"{subject or 'The guide'} {verb} {attribute}."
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
    result = " ".join(lines)
    return UNKNOWN[lang] if FIELDS.search(result) else result


def spoken(text, lang):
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
    # Preserve unrelated checked sentences (including verification and handoff).
    return " ".join(
        row(s, lang) if FIELDS.search(s) else s
        for s in re.split(r"(?<=[?!।])\s+|(?<!Rs\.)(?<=\.)\s+(?=[A-Z])|\n+", text)
    )


def render_table(reply):
    text = spoken(reply.text, reply.language)
    return replace(reply, text=text) if text != reply.text else reply
