"""Single public questions over options from the SIMULATED publication."""

import itertools

from dialogue.material import dimension
from dialogue.queries import domains
from dialogue.row_speech import choose


def alternatives(lang, items):
    items = list(dict.fromkeys(items))
    if len(items) < 2:
        return "".join(items)
    return ", ".join(items[:-1]) + choose(lang, " or ", " या ", " ya ") + items[-1]


def question(lang, key, family=None, candidates=(), book=None):
    def local(*text):
        return choose(lang, *text)

    def names(family, key):
        values = (
            {dimension(r, key) for r in candidates}
            if candidates
            else domains(family)[key]
        )
        if key == "currency":
            values = values - {"inr"}
        return alternatives(lang, [v.upper() for v in sorted(values) if v])

    if key == "direction":
        return local(
            "Are you sending the money or receiving it?",
            "आप पैसे भेज रहे हैं या आपके खाते में आ रहे हैं?",
            "Aap paise bhej rahe hain ya aapke account mein aa rahe hain?",
        )
    if key == "channel":
        options = names("transfer", key)
        return local(
            f"Which transfer are you using, {options}?",
            f"आप {options} में से कौन सा इस्तेमाल कर रहे हैं?",
            f"Aap {options} mein se kya use kar rahe hain?",
        )
    if key == "amount":
        edges = sorted(
            {
                r["conditions"]["amount_max"]
                for r in candidates
                if "amount_max" in r["conditions"]
            }
        )
        if edges:
            labels = [f"{edge:,}" for edge in edges]
            low = local(f"up to {labels[0]}", f"{labels[0]} तक", f"{labels[0]} tak")
            high = local(
                f"above {labels[-1]}", f"{labels[-1]} से अधिक", f"{labels[-1]} se zyada"
            )
            middle = [f"{a + 1:,}–{b:,}" for a, b in itertools.pairwise(edges)]
            bands = alternatives(lang, [low, *middle, high])
            return local(
                f"Which amount range applies, {bands}?",
                f"राशि किस सीमा में है, {bands}?",
                f"Rakam kis range mein hai, {bands}?",
            )
        return local(
            "What amount are you considering, in rupees or foreign currency?",
            "आप कितनी राशि सोच रहे हैं, रुपये में या विदेशी मुद्रा में?",
            "Aap kitni rakam soch rahe hain, rupees ya foreign currency mein?",
        )
    if key == "repeat":
        return local(
            "Are the items identical, or should I price each one separately?",
            "क्या सभी एक जैसे हैं या हर एक का शुल्क अलग निकालूँ?",
            "Sab ek jaise hain ya har ek ka charge alag nikalun?",
        )
    if key == "quantity":
        noun = (
            local("lockers", "लॉकर", "lockers")
            if family == "locker"
            else local("transfers", "लेनदेन", "transfers")
        )
        return local(
            f"How many {noun} should I include in the total?",
            f"कुल शुल्क में कितने {noun} जोड़ूँ?",
            f"Total mein kitne {noun} jodun?",
        )
    if key == "size":
        items = (
            domains("locker")["size"]
            if not candidates
            else {dimension(r, key) for r in candidates}
        )
        sizes = alternatives(
            lang,
            [
                local(en, hi, en)
                for en, hi in (
                    ("small", "छोटा"),
                    ("medium", "मीडियम"),
                    ("file", "फ़ाइल"),
                    ("large", "बड़ा"),
                    ("extra large", "एक्स्ट्रा लार्ज"),
                )
                if en in items
            ],
        )
        return local(
            f"Which locker size do you need, {sizes}?",
            f"आपको किस आकार का लॉकर चाहिए, {sizes}?",
            f"Kaunsa locker size chahiye, {sizes}?",
        )
    if key == "location_category":
        options = names("locker", key)
        return local(
            f"Which category is your branch in, {options}?",
            f"आपकी शाखा की श्रेणी कौन सी है, {options}?",
            f"Aapki branch kis category mein hai, {options}?",
        )
    if key == "currency":
        options = names("deposit", key)
        return local(
            f"Which FCNR currency do you mean, {options}?",
            f"FCNR किस मुद्रा में है, {options}?",
            f"FCNR kis currency mein hai, {options}?",
        )
    if key == "residency":
        options = names("deposit", key)
        return local(
            f"Which deposit do you mean, {options}?",
            f"आप किस जमा की बात कर रहे हैं, {options}?",
            f"Aap kaunsi FD ki baat kar rahe hain, {options}?",
        )
    if key == "tenure":
        return local(
            "How long is the deposit for, in days, months or years?",
            "जमा की अवधि कितने दिन, महीने या साल है?",
            "FD kitne din, mahine ya saal ki hai?",
        )
    if key in ("customer_category", "age"):
        return local(
            "Do you need the regular or senior citizen rate?",
            "आपको सामान्य या वरिष्ठ नागरिक की दर चाहिए?",
            "Regular rate chahiye ya senior citizen rate?",
        )
    if key == "callable":
        return local(
            "Do you want the option to withdraw early, or a non-callable FD?",
            "क्या आप समय से पहले निकासी का विकल्प चाहते हैं या नॉन-कॉलेबल एफडी?",
            "Premature withdrawal ka option chahiye ya non-callable FD?",
        )
    if book and key == "reference":
        from dialogue.query_executor import readback

        choices = book.choices(family)
        if len(choices) > 1:
            labels = alternatives(
                lang, [readback(m, lang, True) for m in choices.values()]
            )
            if labels:
                return local(
                    f"Which earlier choice did you mean, {labels}?",
                    f"आप पिछले किस विकल्प की बात कर रहे हैं, {labels}?",
                    f"Pehle ka kaunsa option, {labels}?",
                )
    if family == "deposit":
        return local(
            "Did you want the FD rate, minimum deposit or term?",
            "आपको एफडी की दर, न्यूनतम राशि या अवधि जाननी है?",
            "FD ka rate, minimum amount ya tenure chahiye?",
        )
    if family == "transfer":
        return question(lang, "channel")
    if family == "locker":
        return question(lang, "size")
    return local(
        "Did you mean a deposit rate, a transfer fee or locker rent?",
        "आप जमा की दर, पैसे भेजने का शुल्क या लॉकर का किराया पूछ रहे हैं?",
        "Aap FD rate, transfer fee ya locker rent pooch rahe hain?",
    )
