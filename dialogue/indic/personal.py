"""Local rendering of checked SIMULATED sentences. Never translate bank data remotely."""

import calendar
import re

from app.languages import column
from dialogue.indic import phrases as p

ACCOUNT = column("অ্যাকাউন্ট|ખાતું|ಖಾತೆ|അക്കൗണ്ട്|खाते|ਖਾਤਾ|கணக்கு|ఖాతా")
BALANCE = column("ব্যালেন্স|બેલેન્સ|ಬಾಕಿ ಮೊತ್ತ|ബാലൻസ്|शिल्लक|ਬਕਾਇਆ|இருப்பு|నిల్వ")
DEBIT = column(
    "ডেবিট কার্ড|ડેબિટ કાર્ડ|ಡೆಬಿಟ್ ಕಾರ್ಡ್|ഡെബിറ്റ് കാർഡ്|डेबिट कार्ड|ਡੈਬਿਟ ਕਾਰਡ|டெபிட் கார்டு|డెబిట్ కార్డు"
)
CREDIT = column(
    "ক্রেডিট কার্ড|ક્રેડિટ કાર્ડ|ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್|ക്രെഡിറ്റ് കാർഡ്|क्रेडिट कार्ड|ਕ੍ਰੈਡਿਟ ਕਾਰਡ|கிரெடிட் கார்டு|క్రెడిట్ కార్డు"
)
LOAN = column("ঋণ|લોન|ಸಾಲ|വായ്പ|कर्ज|ਕਰਜ਼ਾ|கடன்|రుణం")
DUE = column(
    "প্রদেয় তারিখ|ચુકવણી તારીખ|ಪಾವತಿ ದಿನಾಂಕ|അടയ്ക്കേണ്ട തീയതി|देय तारीख|ਭੁਗਤਾਨ ਦੀ ਤਾਰੀਖ|செலுத்த வேண்டிய தேதி|గడువు తేదీ"
)
BILL = column(
    "বিলের তারিখ|બિલ તારીખ|ಬಿಲ್ ದಿನಾಂಕ|ബിൽ തീയതി|बिलाची तारीख|ਬਿੱਲ ਦੀ ਤਾਰੀਖ|பில் தேதி|బిల్లు తేదీ"
)
MATURITY = column(
    "মেয়াদ শেষ|પાકતી તારીખ|ಮುಕ್ತಾಯ ದಿನಾಂಕ|കാലാവധി തീരുന്ന തീയതി|मुदतपूर्ती|ਮਿਆਦ ਪੂਰੀ|முதிர்வு தேதி|మెచ్యూరిటీ తేదీ"
)
RATE = column("সুদের হার|વ્યાજ દર|ಬಡ್ಡಿ ದರ|പലിശ നിരക്ക്|व्याज दर|ਵਿਆਜ ਦਰ|வட்டி விகிதம்|వడ్డీ రేటు")
OWED = column("বকেয়া|બાકી|ಬಾಕಿ|കുടിശ്ശിക|बाकी|ਬਕਾਇਆ|நிலுவை|బకాయి")
PAID = column("পরিশোধিত|ચૂકવેલ|ಪಾವತಿಸಿದ|അടച്ചത്|भरलेले|ਅਦਾ ਕੀਤੇ|செலுத்தியவை|చెల్లించినవి")
LIMIT = column(
    "নির্ধারিত সীমা|ફાળવેલ મર્યાદા|ನಿಗದಿತ ಮಿತಿ|അനുവദിച്ച പരിധി|मंजूर मर्यादा|ਨਿਰਧਾਰਤ ਹੱਦ|ஒதுக்கப்பட்ட வரம்பு|కేటాయించిన పరిమితి"
)
TOTAL = column(
    "মোট সঞ্চয় ও FD|કુલ બચત અને FD|ಒಟ್ಟು ಉಳಿತಾಯ ಮತ್ತು FD|ആകെ സമ്പാദ്യവും FD യും|एकूण बचत आणि FD|ਕੁੱਲ ਬਚਤ ਅਤੇ FD|மொத்த சேமிப்பு மற்றும் FD|మొత్తం పొదుపు మరియు FD"
)
RECENT = column(
    "শুধু সাম্প্রতিক লেনদেন দেখতে পাই।|ફક્ત તાજેતરના વ્યવહાર દેખાય છે.|ಇತ್ತೀಚಿನ ವಹಿವಾಟುಗಳು ಮಾತ್ರ ಕಾಣುತ್ತವೆ.|സമീപകാല ഇടപാടുകൾ മാത്രമേ കാണൂ.|फक्त अलीकडचे व्यवहार दिसतात.|ਸਿਰਫ਼ ਹਾਲੀਆ ਲੈਣ-ਦੇਣ ਦਿਸਦੇ ਹਨ।|சமீபத்திய பரிவர்த்தனைகள் மட்டுமே தெரியும்.|ఇటీవలి లావాదేవీలు మాత్రమే కనిపిస్తాయి."
)
IN = column("জমা|જમા|ಜಮೆ|വരവ്|जमा|ਜਮ੍ਹਾਂ|வரவு|జమ")
OUT = column("খরচ|ઉપાડ|ಕಡಿತ|ചെലവ്|वजा|ਕਟੌਤੀ|பற்று|తగ్గింపు")
SALARY = column("বেতন|પગાર|ಸಂಬಳ|ശമ്പളം|पगार|ਤਨਖਾਹ|சம்பளம்|జీతం")
UNKNOWN = column(
    "এই তথ্য নথিতে নেই।|આ વિગતો નોંધાયેલી નથી.|ಈ ಮಾಹಿತಿ ದಾಖಲಾಗಿಲ್ಲ.|ഈ വിവരം രേഖപ്പെടുത്തിയിട്ടില്ല.|ही माहिती नोंदलेली नाही.|ਇਹ ਵੇਰਵਾ ਦਰਜ ਨਹੀਂ ਹੈ।|இந்த விவரம் பதிவில் இல்லை.|ఈ వివరాలు నమోదుకాలేదు."
)
ON = column("চালু|ચાલુ|ಸಕ್ರಿಯ|സജീവം|चालू|ਚਾਲੂ|இயக்கம்|ఆన్")
OFF = column("বন্ধ|બંધ|ನಿಷ್ಕ್ರಿಯ|നിഷ്ക്രിയം|बंद|ਬੰਦ|நிறுத்தம்|ఆఫ్")
HOLDINGS = column(
    "আপনার পণ্য|તમારા ઉત્પાદનો|ನಿಮ್ಮ ಉತ್ಪನ್ನಗಳು|നിങ്ങളുടെ ഉൽപ്പന്നങ്ങൾ|तुमची उत्पादने|ਤੁਹਾਡੇ ਉਤਪਾਦ|உங்கள் தயாரிப்புகள்|మీ ఉత్పత్తులు"
)
CURRENT = column(
    "ব্লক নেই|બ્લૉક નથી|ನಿರ್ಬಂಧವಿಲ್ಲ|ബ്ലോക്കില്ല|ब्लॉक नाही|ਬਲਾਕ ਨਹੀਂ|தடை இல்லை|బ్లాక్ లేదు"
)


def change(lang, action, label, applied=False):
    if action in ("temporary_block", "permanent_block", "unblock"):
        name = {
            "temporary_block": p.TEMP,
            "permanent_block": p.PERM,
            "unblock": p.UNBLOCK,
        }[action][lang]
        effect = p.SAVED if action == "unblock" else p.STOP
    else:
        verb, channel = action.split("_")
        name = channel.upper() + " " + (ON if verb == "enable" else OFF)[lang]
        effect = p.OTHER
    prefix = f"{DEBIT[lang]} {label}. {name}"
    if applied:
        return f"{prefix}. {p.APPLIED[lang]}"
    return f"{prefix}? {effect[lang]} {p.CONFIRM[lang]}"


def dates(text, lang):
    for old, new in zip(calendar.month_name[1:], p.MONTHS[lang].split(), strict=True):
        text = text.replace(old, new)
    return text


def sentence(line, k):
    # Input is a checked, rendered bank sentence, never caller text.
    line = dates(line, k)
    if m := re.fullmatch(
        r"(?:Your account|Account) ending (\d{4}) has (₹[\d,.]+)", line
    ):
        return f"{ACCOUNT[k]} {m[1]}, {BALANCE[k]} {m[2]}"
    if m := re.fullmatch(
        r"On (.+), (₹[\d,.]+) was (credited to|debited from) your account for (.+)",
        line,
    ):
        return f"{m[1]}, {m[4]}, {(IN if m[3] == 'credited to' else OUT)[k]} {m[2]}"
    if m := re.fullmatch(r"You've paid (\S+) EMIs and have (\S+) remaining", line):
        return f"EMI {PAID[k]} {m[1]}, {OWED[k]} {m[2]}"
    if m := re.fullmatch(
        r"Your assigned limit is (\S+) and your outstanding balance is (\S+)", line
    ):
        return f"{LIMIT[k]} {m[1]}, {OWED[k]} {m[2]}"
    if line.startswith("You have ") and "EMIs" not in line:
        products = line[9:]
        for original, local in (
            ("a fixed deposit", "FD"),
            ("a loan", LOAN[k]),
            ("a debit card ending", DEBIT[k]),
            ("a credit card ending", CREDIT[k]),
            ("savings accounts ending", ACCOUNT[k]),
            ("savings account ending", ACCOUNT[k]),
            (" and ", ", "),
            ("two ", "2 "),
            ("three ", "3 "),
            ("a ", ""),
        ):
            products = products.replace(original, local)
        return HOLDINGS[k] + " — " + products
    if line.startswith("Your debit card ending "):
        for original, local in (
            ("Your debit card ending", DEBIT[k]),
            ("temporarily blocked", p.TEMP[k]),
            ("permanently blocked", p.PERM[k]),
            ("unblocked", CURRENT[k]),
            (" is ", ", "),
            (" has ", ", "),
            (" and ", ", "),
            ("enabled", ON[k]),
            ("disabled", OFF[k]),
        ):
            line = line.replace(original, local)
        return line
    if "only see your recent" in line:
        return RECENT[k]
    for prefix, local in (
        ("Your salary was credited on ", SALARY[k] + " " + IN[k]),
        ("Your recorded UPI payments total ", "UPI " + OUT[k]),
        ("Your savings and fixed deposit together come to ", TOTAL[k]),
        ("Your fixed deposit matures on ", "FD " + MATURITY[k]),
        ("The due date on your credit card statement is ", CREDIT[k] + " " + DUE[k]),
        ("Your EMI is scheduled for ", "EMI " + DUE[k]),
        ("Your credit card bill date is ", CREDIT[k] + " " + BILL[k]),
        ("Your credit card outstanding balance is ", CREDIT[k] + " " + OWED[k]),
        ("You owe ", LOAN[k] + " " + OWED[k]),
        ("Your outstanding loan balance is ", LOAN[k] + " " + OWED[k]),
        ("Your fixed deposit balance is ", "FD " + BALANCE[k]),
        ("Your fixed deposit earns ", "FD " + RATE[k]),
        ("Your EMI of ", "EMI"),
        ("You have ", "EMI " + OWED[k]),
        ("Your savings account type is ", ACCOUNT[k]),
        ("Your second account has ", "2 " + ACCOUNT[k] + " " + BALANCE[k]),
    ):
        if line.startswith(prefix):
            value = (
                line[len(prefix) :]
                .replace(" is scheduled for ", ", " + DUE[k] + " ")
                .removesuffix(" on your loan")
                .removesuffix(" interest")
                .removesuffix(" EMIs remaining")
                .replace(" and ", ", ")
            )
            return local + " " + value
    return UNKNOWN[k]


def read(text, lang):
    return (
        ". ".join(
            sentence(s, lang)
            for s in re.split(r"\.\s+", text.rstrip("."))
            if not s.startswith("Would you like")
        )
        + "."
    )
