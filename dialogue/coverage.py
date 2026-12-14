"""Conservative lexical coverage over the selected, validated evidence bundle."""

import re

from kb.search import NUMBERS

# Function words and ordinary request framing. Keep domain constraints
# local to a reviewed answer family, including its translated paraphrases.
FRAME = set(
    """
a an the and or of for at to from with in on by per about if is are am was will
be would can could should may might i me my you your we it that this what which
how much do does did have has please tell show give get need want know available
currently now also only just actually best more first around very m s t
का की के को से में पर लिए और या मुझे मैं मेरे मेरा मेरी आप यह एक है हैं हूँ भी
तो क्या कौन सा सी से कितनी कितना बताओ बताइए बताएं अभी सबसे अच्छा सिर्फ मुझे चाहिए
होगा होगी होंगे मिल मिलेगा मिलती मिलता सकती सकता करते करता करने कर रहे रही रहा
ka ki ke ko se mein me par liye aur ya mujhe mera meri mere aap hai hain kya
kaunsa kitna kitni batao bataiye chahiye milega milta sakta hoon please
rupee rupees rs inr lakh lakhs lac thousand amount dedh sawa लाख रुपये सवा हजार
""".split()  # noqa: SIM905
)
DEPOSIT = """fd fds fixed deposit deposits term tenure interest rate rates options option
earn return returns invest keep safely रखूँ rakhu toh hoga regular senior citizen domestic nre nro callable
year years yr yrs months month days day saal mahine din byaj byaaj
एफडी सावधि जमा ब्याज दर दरें साल महीने माह वर्ष दिन वरिष्ठ नागरिक सुरक्षित रखने
निवेश करूँ इन्वेस्ट ऑप्शन्स अवेलेबल इंटरेस्ट रेट"""
ACCOUNT = (
    """savings saving account accounts bank balance au बचत खाता खाते बैंक अकाउंट बैलेंस"""
)
ALIASES = {
    "fd": DEPOSIT,
    "compare": DEPOSIT
    + " "
    + ACCOUNT
    + """ difference different compare versus vs between money next week
    access liquidity soon अगर जल्द पैसे agar jaldi paise अंतर फर्क अंतर बताइये farak antar""",
    "penalty": DEPOSIT
    + """ early close closure premature penalty penalties withdrawal charges
    don not before maturity बंद नहीं करनी जानने पहले जुर्माना निकासी""",
    "liquidity": DEPOSIT
    + """ money before maturity gives flexibility flexible overdraft against liquidity
    पहले पैसे जरूरत पड़ ज्यादा रहेगी मैच्योरिटी फ्लेक्सिबल""",
    "minimum": ACCOUNT + " minimum amb bsbda न्यूनतम",
    "salary": ACCOUNT
    + """ receive salary month monthly suitable suit fit वेतन करीब महीने रहेगा सही""",
    "zero": ACCOUNT
    + """ zero digital minimum monthly opening cannot maintain suit no
    शून्य पहली बार खोल नहीं सही रहेगा""",
    "loan": """personal loan interest rate processing fee fees documents required
    पर्सनल लोन ऋण व्यक्तिगत ब्याज दर प्रोसेसिंग शुल्क इंटरेस्ट रेट फी""",
    "lounge": """royale debit card lounge airport access travel air flight times year offers
    without high charges visits spend unlocks चार पाँच कार्ड लाउंज एयरपोर्ट साल बार करता कम
    चार्जेस एक्सेस फ्लाइट ट्रैवल वाला""",
}


def words(text):
    return set(re.findall(r"[a-z]+|[ऀ-ॣ॰-ॿ]+", text.casefold()))


def covered(question, kind, sources):
    if not sources:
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
