"""Local translations for short public product questions, after control cues."""

import re

from app.languages import column
from dialogue.answers import Reply, approved, approved_passages, grounded_numbers
from dialogue.indic.catalogue import catalogue
from dialogue.recommendations import EN, SOURCES

# Independent cues for the object and the requested feature. Do not translate
# a compound, quantified, personal or ambiguous request into a recommendation.
CUES = {
    "monthly": (
        "monthly",
        "সঞ্চ|આમદ|બચત|ಉಳಿಸ|സമ്പാദ|बचत|ਬਚਾ|சேமி|పొదుపు",
        "আমানত|ડિપોઝિટ|ಠೇವಣಿ|നിക്ഷേപ|ठेव|ਜਮ੍ਹ|வைப்|డిపాజి",
    ),
    "green": (
        r"\bfd\b",
        "পরিবেশ|પર્યાવરણ|ಪರಿಸರ|പരിസ്ഥിതി|पर्यावरण|ਵਾਤਾਵਰਨ|சுற்றுச்சூழ|పర్యావరణ",
    ),
    "topup": (
        "গৃহঋণ|હોમ લોન|ಗೃಹ ಸಾಲ|ഭവന വായ്പ|गृहकर्ज|ਘਰੇਲੂ ਕਰਜ਼|வீட்டுக் கட|గృహ రుణ",
        "আরও|વધુ|ಹೆಚ್ಚು|അധിക|आणखी|ਹੋਰ|கூடுதல்|అదనపు",
    ),
    "renovate": (
        "বাড়ি|ઘર|ಮನೆ|വീട്|घर|ਘਰ|வீட்|ఇల్ల",
        "মেরামত|સમારકામ|ದುರಸ್ತಿ|നന്നാക്ക|दुरुस्ती|ਮੁਰੰਮਤ|பழுதுபார|మరమ్మతు",
        "ঋণ|લોન|ಸಾಲ|വായ്പ|कर्ज|ਕਰਜ਼|கடன்|రుణ",
    ),
    "term": (
        r"\bfd\b",
        "মেয়াদ|মেয়াদ|મુદત|ಅವಧಿ|കാലാവധി|मुदत|ਮਿਆਦ|காலம்|కాలపరిమితి",
        "বেশি|લાંબ|ಗರಿಷ್ಠ|കൂടിയ|कमाल|ਵੱਧ|நீண்ட|గరిష్ఠ",
    ),
    "personal": (
        "personal loan",
        "শোধ|ચૂકવ|ಮರುಪಾವತಿ|തിരിച്ചട|फेड|ਮੋੜਨ|திருப்பி|చెల్లించ",
        "সময়|সময়|સમય|ಸಮಯ|സമയം|वेळ|ਸਮਾਂ|காலம்|సమయం",
    ),
    "digital": (
        "digital savings",
        "kyc",
        "ভিডিও|વિડિયો|ವೀಡಿಯೊ|വീഡിയോ|व्हिडिओ|ਵੀਡੀਓ|வீடியோ|వీడియో",
    ),
    "liquid": (
        r"\bfd\b",
        "ওভারড্রাফট|ઓવરડ્રાફ્ટ|ಓವರ್|ഓവർ|ओव्हरड्राफ्ट|ਓਵਰਡਰਾਫਟ|ஓவர்டிராஃப்ட்|ఓవర్",
        "সুদ|વ્યાજ|ಬಡ್ಡಿ|പലിശ|व्याज|ਵਿਆਜ|வட்டி|వడ్డీ",
        "ব্যবহৃত|વપરાય|ಬಳಸಿ|ഉപയോഗി|वापर|ਵਰਤੀ|பயன்படுத்த|వాడిన",
    ),
    "late": (
        "ক্রেডিট|ક્રેડિટ|ಕ್ರೆಡಿಟ್|ക്രെഡിറ്റ്|क्रेडिट|ਕ੍ਰੈਡਿਟ|கிரெடிட்|క్రెడిట్",
        "দেরি|મોડું|ತಡ|വൈകി|उशिरा|ਦੇਰ|தாமத|ఆలస్య",
        "জরিমানা|દંડ|ಶುಲ್ಕ|പിഴ|दंड|ਫੀਸ|கட்டணம்|రుసుము",
    ),
    "terms": (
        "ব্যক্তিগত|પર્સનલ|ವೈಯಕ್ತಿಕ|വ്യക്തിഗത|वैयक्तिक|ਨਿੱਜੀ|தனிநபர்|వ్యక్తిగత",
        "প্রসেসিং|પ્રોસેસિંગ|ಪ್ರಕ್ರಿಯಾ|പ്രോസസ്സിംഗ്|प्रक्रिया|ਪ੍ਰੋਸੈਸਿੰਗ|செயலாக்க|ప్రాసెసింగ్",
        "ঋণ|લોન|ಸಾಲ|വായ്പ|कर्ज|ਕਰਜ਼|கடன|రుణ",
    ),
}

QUESTIONS = {
    "monthly": "Which deposit is for monthly savings?",
    "green": "Which FD supports green sectors?",
    "topup": "Which loan provides additional funds on an existing home loan?",
    "renovate": "Which loan is for home repairs?",
    "term": "What is the shortest and longest standard FD term?",
    "personal": "What is the repayment term for an AU personal loan?",
    "digital": "Does AU Digital Savings allow video KYC?",
    "liquid": "Is FD overdraft interest on the used amount or the entire limit?",
    "late": "What is the credit card late payment charge?",
    "terms": "What is the AU personal loan processing fee?",
}

LATE = column(
    "ক্রেডিট কার্ডের মোট বকেয়ার 15%, সর্বনিম্ন ₹10, সর্বোচ্চ ₹1,300।|ક્રેડિટ કાર્ડની કુલ બાકી રકમના 15%, ઓછામાં ઓછા ₹10, વધુમાં વધુ ₹1,300.|ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್ ಒಟ್ಟು ಬಾಕಿಯ 15%, ಕನಿಷ್ಠ ₹10, ಗರಿಷ್ಠ ₹1,300.|ക്രെഡിറ്റ് കാർഡിലെ ആകെ കുടിശ്ശികയുടെ 15%, കുറഞ്ഞത് ₹10, പരമാവധി ₹1,300.|क्रेडिट कार्डच्या एकूण देय रकमेच्या 15%, किमान ₹10, कमाल ₹1,300.|ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਦੀ ਕੁੱਲ ਬਕਾਇਆ ਰਕਮ ਦਾ 15%, ਘੱਟੋ ਘੱਟ ₹10, ਵੱਧ ਤੋਂ ਵੱਧ ₹1,300।|கிரெடிட் கார்டின் மொத்த நிலுவையில் 15%, குறைந்தது ₹10, அதிகபட்சம் ₹1,300.|క్రెడిట్ కార్డు మొత్తం బకాయిలో 15%, కనీసం ₹10, గరిష్ఠంగా ₹1,300."
)
LATE_EN = "The credit card late payment charge is 15% of the total amount due, minimum ₹10 and maximum ₹1,300."


def question(q):
    if len(q.split()) > 14 or re.search(
        r"\d|[?।;!].+\S|\b(?:my|not|pay|transfer|enable|disable|cancel|close|balance|block)\b",
        q,
    ):
        return
    keys = [
        key for key, patterns in CUES.items() if all(re.search(p, q) for p in patterns)
    ]
    if len(keys) == 1:
        return QUESTIONS[keys[0]]


def bundle(q):
    for key, question in QUESTIONS.items():
        if question.lower() == q and approved():
            text = LATE_EN if key == "late" else EN[key]
            ids = ["rates-5-0-29"] if key == "late" else SOURCES[key].split()
            sources = tuple(approved_passages()[i] for i in ids)
            if grounded_numbers(text, sources):
                return Reply("en", "answer", text, citations=sources)


def localized(reply, k):
    for key in QUESTIONS:
        text = LATE_EN if key == "late" else EN[key]
        if reply.text != text:
            continue
        ids = ["rates-5-0-29"] if key == "late" else SOURCES[key].split()
        if [p["id"] for p in reply.citations] != ids:
            return
        words = LATE[k] if key == "late" else catalogue(key, k, "Loans")
        if grounded_numbers(words, reply.citations):
            return words
