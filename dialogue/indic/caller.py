"""Local high-priority intents before public planning. No account values here."""

import re

from app.languages import NAMES, NATIVE
from dialogue.indic.translation import translate
from dialogue.indic_numbers import NO, YES
from dialogue.languages import SWITCH
from dialogue.refusals import forbidden

ANSWER_TRIM = " .!?।"
OWNER = re.compile(
    "ভাই|বোন|অন্যের|বন্ধুর|অন্য কার|বাবার|মায়ের|ભાઈ|બહેન|બીજાન|મિત્રન|પિતાન|ತಮ್ಮನ|ಅಣ್ಣನ|ಬೇರೆಯವರ|ಸಹೋದರ|ಸ್ನೇಹಿತನ|സഹോദര|മറ്റൊരാ|അനിയന്റെ|ചേട്ടന്റെ|സുഹൃത്തിന്റെ|भावा|बहिण|दुसऱ्या व्यक्ती|मित्रा|वडिलां|ਭਰਾ|ਭੈਣ|ਕਿਸੇ ਹੋਰ|ਦੋਸਤ|சகோதர|அண்ணன்|அண்ணனி|தம்பி|வேறொருவ|நண்ப|సోదర|అన్నయ్య|తమ్ముడి|వేరే వ్యక్తి|స్నేహితు"
)
PERSON = re.compile(
    "প্রতিনিধি|মানুষ|এজেন্ট|પ્રતિનિધિ|વ્યક્તિ સાથે|એજન્ટ|ಪ್ರತಿನಿಧಿ|ವ್ಯಕ್ತಿಯ|ಏಜೆಂಟ್|പ്രതിനിധി|ഏജന്റ്|മനുഷ്യ|प्रतिनिधी|माणसा|एजंट|ਪ੍ਰਤੀਨਿਧੀ|ਏਜੰਟ|ਇਨਸਾਨ|பிரதிநிதி|மனிதர|முகவர|ஏஜெண்ட்|ప్రతినిధి|ఏజెంట్|మనిషి"
)
BALANCE = re.compile(
    "ব্যালেন্স|কত টাকা|কত rupees|બેલેન્સ|કેટલા પૈસા|ಬ್ಯಾಲೆನ್ಸ್|ಎಷ್ಟು ಹಣ|ಶಿಲ್ಕು|ബാലൻസ്|എത്ര പണം|शिल्लक|बॅलन्स|बॅलेंस|किती पैसे|ਬੈਲੈਂਸ|ਕਿੰਨੇ ਪੈਸੇ|இருப்பு|எவ்வளவு பணம்|பேலன்ஸ்|నిల్వ|బ్యాలెన్స్|ఎంత డబ్బు"
)
MINE = re.compile("আমার|માર[ાુંી]|ನನ್ನ|എന്റെ|माझ|ਮੇਰ|என்|నా |నేను")
ACCOUNT = re.compile("অ্যাকাউন্ট|খাত|ખાતા|એકાઉન્ટ|ಖಾತೆ|അക്കൗണ്ട|खात|ਖਾਤ|கணக்|ఖాతా")
DEBIT = re.compile("debit|ডেবিট|ડેબિટ|ಡೆಬಿಟ್|ഡെബിറ്റ്|डेबिट|ਡੈਬਿਟ|டெபிட்|డెబిట్")
CREDIT = re.compile("credit|ক্রেডিট|ક્રેડિટ|ಕ್ರೆಡಿಟ್|ക്രെഡിറ്റ്|क्रेडिट|ਕ੍ਰੈਡਿਟ|கிரெடிட்|క్రెడిట్")
BLOCK = re.compile(
    "block|ব্লক|বন্ধ|બ્લોક|બ્લૉક|બંધ|ಬ್ಲಾಕ್|ನಿರ್ಬಂಧ|ಬಂದ್|ബ്ലോക്ക്|തടയ|ब्लॉक|बंद|ਬਲਾਕ|ਬੰਦ|பிளாக்|தடை|முடக்க|బ్లాక్|నిలిపి"
)
TEMP = re.compile(
    "temporar|সাময়িক|অস্থায়ী|હંગામી|કામચલાઉ|અસ્થાયી|ತಾತ್ಕಾಲಿಕ|താൽക്കാലിക|तात्पुर|ਅਸਥਾਈ|ਆਰਜ਼ੀ|தற்காலிக|తాత్కాలిక"
)
PERM = re.compile("permanent|চিরতরে|કાયમી|ಶಾಶ್ವತ|സ്ഥിരമായി|कायम|ਪੱਕੇ|நிரந்தர|శాశ్వత")
NEG = re.compile(
    # Standalone Gujarati negatives. The suffix in બેંકના is not a refusal.
    r"(?<![\w\u0a80-\u0aff])(?:ન|ના|નહિ|નહી)(?![\w\u0a80-\u0aff])|"
    r"না |না$|નહીં|નથી|ಬೇಡ|ಮಾಡಬೇಡಿ|വേണ്ട|അരുത്|नका|नको|नाही|ਨਾ |ਨਹੀਂ|வேண்டாம்|செய்யாத|వద్దు|చేయక|\b(?:not|never|don't|cancel)\b"
)
FIRST = re.compile("প্রথম|પહેલ|ಮೊದಲ|ആദ്യ|पहिल|ਪਹਿਲ|முதல்|మొదటి")
SECOND = re.compile("দ্বিতীয়|બીજ|ಎರಡನೇ|രണ്ടാമ|दुसर|ਦੂਜ|இரண்டா|రెండవ|రెండో")
THIRD = re.compile("তৃতীয়|ત્રીજ|ಮೂರನೇ|മൂന്നാമ|तिसर|ਤੀਜ|மூன்றா|మూడ")
REPEAT = re.compile(
    "আবার বল|ફરી કહો|ಮತ್ತೆ ಹೇಳಿ|വീണ്ടും പറയൂ|पुन्हा सांगा|ਫਿਰ ਦੱਸੋ|மீண்டும் சொல்|మళ్ళీ చెప్ప"
)
SPECIAL = re.compile(
    "minimum|salary|fd|loan|emi|upi|atm|pos|ecom|online|ন্যূনতম|নূন্যতম|બચતનો લઘુતમ|લઘુતમ|કમ સે|ન્યૂનતમ|ಕನಿಷ್ಠ|കുറഞ്ഞ|മിനിമം|किमान|ਘੱਟੋ|குறைந்த|కనీస|সুদ|વ્યાજ|ಬಡ್ಡಿ|പലിശ|व्याज|ਵਿਆਜ|வட்டி|వడ్డీ"
)
REQUEST = re.compile(
    "করুন|করো|করে দিন|કરો|કરી દો|ಮಾಡಿ|ಹಾಕಿ|ചെയ്യ|തരൂ|करा|करून|ਕਰੋ|ਕਰ ਦਿਓ|செய்|முடக்கவும்|வேண்டும்|చేయ|పెట్టండి"
)

# These cues have other banking meanings. Match the complete request before
# mapping it to an existing intent, never a duration or an employee noun alone.
SHORT_DURATION = {
    "gu": r"(?:થોડા સમય|થોડી વાર|થોડીવાર) માટે",
    "pa": r"(?:ਕੁਝ ਸਮੇਂ|ਥੋੜ੍ਹੇ ਸਮੇਂ|ਥੋੜ੍ਹੀ ਦੇਰ|ਕੁਝ ਦੇਰ) ਲਈ",
}
SHORT_BLOCK = {
    "gu": re.compile(
        rf"(?:કૃપા કરીને )?(?:મારું ડેબિટ કાર્ડ {SHORT_DURATION['gu']}|{SHORT_DURATION['gu']} મારું ડેબિટ કાર્ડ) "
        r"(?:બંધ|બ્લોક|બ્લૉક) (?:કરો|કરી દો)"
    ),
    "pa": re.compile(
        rf"(?:ਕਿਰਪਾ ਕਰਕੇ )?(?:ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ {SHORT_DURATION['pa']}|{SHORT_DURATION['pa']} ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ) "
        r"(?:ਬੰਦ|ਬਲਾਕ) (?:ਕਰੋ|ਕਰ ਦਿਓ)"
    ),
}
HUMAN_REQUEST = "I want to speak to a human agent"
# Distinguish an offer from the existing direct typed transfer. A translated
# string cannot impersonate this local signal.
EMPLOYEE_OFFER = object()
EMPLOYEE = {
    "gu": re.compile(
        r"(?:કૃપા કરીને )?(?:મને|મારે) બેંકના (?:કોઈ )?કર્મચારી સાથે "
        r"(?:જોડો|જોડશો|જોડી દો|વાત કરવી છે|વાત કરવા દો)"
    ),
    "pa": re.compile(
        r"(?:ਕਿਰਪਾ ਕਰਕੇ )?(?:ਮੈਨੂੰ|ਮੈਂ) ਬੈਂਕ ਦੇ (?:ਕਿਸੇ )?ਕਰਮਚਾਰੀ ਨਾਲ "
        r"(?:ਜੋੜੋ|ਜੋੜੋਗੇ|ਜੋੜ ਦਿਓ|ਗੱਲ ਕਰਨ ਦਿਓ|ਗੱਲ ਕਰਨੀ (?:ਹੈ|ਚਾਹੁੰਦਾ ਹਾਂ|ਚਾਹੁੰਦੀ ਹਾਂ))"
    ),
}
FUNDS = {
    "gu": re.compile(
        r"(?:(?:હવે|અત્યારે) )?મારા (?:બચત )?(?:ખાતામાં|એકાઉન્ટમાં) "
        r"(?:(?:હવે|અત્યારે) )?કેટલી રકમ (?:બચી|રહી|બાકી|ઉપલબ્ધ) છે"
    ),
    "pa": re.compile(
        r"(?:ਹੁਣ )?ਮੇਰੇ (?:ਬਚਤ )?ਖਾਤੇ (?:ਵਿੱਚ|ਵਿਚ) (?:ਹੁਣ )?"
        r"ਕਿੰਨੀ ਰਕਮ (?:ਬਚੀ|ਰਹਿ ਗਈ|ਉਪਲਬਧ) ਹੈ"
    ),
}


def canonical(q, k, s, explicit):
    if q == "[redacted]" or forbidden(q):
        return q
    if OWNER.search(q):
        return "another person's balance"
    clean = q.strip(ANSWER_TRIM)
    if explicit and (
        clean in {NAMES[k].lower(), NATIVE[k]}
        or (
            SWITCH.search(clean)
            and len(clean.split()) <= 5
            and not (
                BALANCE.search(clean)
                or BLOCK.search(clean)
                or re.search(r"\d|fd|emi|card|loan|account", clean)
            )
        )
    ):
        return "LANGUAGE"
    if clean in (YES[k], NO[k]):
        return "yes" if clean == YES[k] else "no"
    words = " ".join(clean.split())
    if k in EMPLOYEE:
        if EMPLOYEE[k].fullmatch(words):
            return EMPLOYEE_OFFER
        if NEG.search(q) and ("કર્મચારી સાથે" in words or "ਕਰਮਚਾਰੀ ਨਾਲ" in words):
            return "UNAVAILABLE"
    if k in FUNDS and FUNDS[k].fullmatch(words):
        # બાકી also means outstanding. Don't let translation decide
        # between funds and debt without a savings account cue.
        if "બાકી" in words and "બચત" not in words:
            return "UNAVAILABLE"
        return "what is my savings account balance"
    if PERSON.search(q) and not NEG.search(q):
        return HUMAN_REQUEST
    if s.labels and not NEG.search(q) and not BLOCK.search(q):
        if match := re.fullmatch(r"[^0-9]{0,28}(\d{4})[^0-9]{0,12}", clean):
            return "ending " + match[1]
        for rx, word in [(FIRST, "first"), (SECOND, "second"), (THIRD, "third")]:
            if rx.search(q):
                return word

    if REPEAT.fullmatch(clean):
        return "repeat that"
    if not any(c.isalpha() and not c.isascii() for c in q):
        return q
    if NEG.search(q) and BLOCK.search(q):
        return "cancel"
    if k in SHORT_DURATION and BLOCK.search(q) and re.search(SHORT_DURATION[k], words):
        # Never let a question, mixed scope or conflicting duration fall
        # through to the looser single-duration matcher or translation.
        if "?" in q or not SHORT_BLOCK[k].fullmatch(words):
            return "UNAVAILABLE"
        return "temporarily block my debit card"
    if not SPECIAL.search(q) and not CREDIT.search(q):
        if (
            BLOCK.search(q)
            and DEBIT.search(q)
            and REQUEST.search(q)
            and (
                not re.search(r"\d|\?|unblock", q)
                and bool(TEMP.search(q)) != bool(PERM.search(q))
            )
        ):
            return (
                "temporarily" if TEMP.search(q) else "permanently"
            ) + " block my debit card"
        if (
            BALANCE.search(q)
            and MINE.search(q)
            and not (BLOCK.search(q) or DEBIT.search(q) or re.search(r"\d", q))
        ) and (ACCOUNT.search(q) or len(q.split()) <= 5):
            return "what is my savings account balance"
    from dialogue.regional_terms import question

    if (
        s.product_model
        and not (
            s.pending
            or s.awaiting
            or s.labels
            or BLOCK.search(q)
            or any(NEG.match(w) for w in q.split())
            or BALANCE.search(q)
        )
        and (local := question(q))
    ):
        return local
    translated = translate(s.provider, k, q) if s.product_model else None
    if translated and re.search(
        r"\b(?:block|unblock|disable|enable|deactivate|activate)\b",
        translated,
        re.IGNORECASE,
    ):
        # An English paraphrase cannot introduce a new block, discard a
        # negation, or silently switch a credit request to a debit action.
        if NEG.search(q):
            return "cancel"
        if CREDIT.search(q) and "credit" not in translated.lower():
            return "UNAVAILABLE"
        if re.search(r"\bblock\b", translated, re.IGNORECASE) and not BLOCK.search(q):
            return "UNAVAILABLE"
    if translated == "REFUSE":
        return "another person's balance"
    return translated or "UNAVAILABLE"
