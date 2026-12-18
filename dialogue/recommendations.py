"""Reviewed needs and conditions pinned together to the approved publication."""

import re

from dialogue.answers import Reply, approved, approved_passages, grounded_numbers
from dialogue.cache_writer import public_only
from kb.search import DATE

FAMILIES = {
    "Cards": r"\bcards?\b",
    "Accounts": r"\baccounts?\b|\bsavings\b",
    "Deposits": r"\b(?:deposits?|fd|rd)\b",
    "Loans": r"\bloans?\b",
}
# The object being selected must be a product, not a feature of a product.
PRODUCT = r"(?:(?:debit|credit|savings|salary|personal|home|fixed|or|या|डेबिट) )*(?:cards?|accounts?|loans?|deposits?|fd|rd)\b"
CHOICE = re.compile(
    rf"\b(?:which|what|best|choose|suggest|recommend|looking for) (?:me )?(?:an? )?{PRODUCT}"
    rf"|\b{PRODUCT} (?:options?|suits? me|is (?:best|suitable) for me)\b"
    r"|\bwhat should i (?:choose|pick)\b"
)


def choosing(q):
    if re.search(
        r"\b(?:does|comes? with|issued with|linked to|included|variant|fd options|which of my|"
        r"kitni|kitna|how much|rates?|ke saath|milta hai|milti hai)\b|मिलता है|मिलती है",
        q,
    ):
        return False
    if re.search(
        rf"\b(?:which|what) {PRODUCT} (?:is (?:given|issued|provided)|do (?:i|you) get|"
        r"fees?|charges?|limits?|benefits?|covers?|applies|comes|goes with)\b",
        q,
    ):
        return False
    if CHOICE.search(q):
        return True
    # A direct request can omit 'which', but asking for information cannot.
    return bool(
        re.search(
            r"\b(?:i |we )?(?:need|want) (?!to know|details|information)| need[.?!।]*$",
            q,
        )
        and not re.search(
            r"\b(?:what|which|how|when|where|who|can i|do i|is there)\b", q
        )
        and re.search(
            r"zero.balance|lounge|paperless|eco.friendly|green|monthly savings", q
        )
    )


NEEDS = {
    "kids": ("Accounts Cards", r"\b(?:kid|child|minor|son|daughter|children)s?\b"),
    "salary": ("Accounts", r"salary|payroll"),
    "digital": (
        "Accounts",
        r"(?:zero|nil|no|without|cannot|can't|low)[ -].{0,28}balance|paperless|video kyc|open online",
    ),
    "lounge": ("Cards Accounts", r"lounge"),
    "shopping": ("Cards", r"online|e-?commerce"),
    "locker": ("Accounts", r"locker"),
    "monthly": ("Deposits", r"monthly|every month|each month|regular savings"),
    "green": ("Deposits", r"environment|green|sustainab|eco[ -]?friendly"),
    "foreign": (
        "Deposits",
        r"\b(?:usd|eur|gbp|cad|euros?|dollars?)\b|foreign currency",
    ),
    "liquid": (
        "Deposits",
        r"flexib|liquid|before maturity|without breaking|early access",
    ),
    "term": ("Deposits", r"\b(?:years?|months?|days?)\b|lump sum"),
    "topup": ("Loans", r"top[ -]?up|extra|additional"),
    "renovate": (
        "Loans",
        r"renovat|home repair|repairs to an existing home|home improvement",
    ),
    "personal": (
        "Loans",
        r"personal loan|wedding|education|debt consolidation|emergency",
    ),
}

# Each entry is a complete claim bundle. Never detach a condition from its benefit.
SOURCES = {
    "kids": "casa-p401 casa-p408 casa-p409 casa-p411 casa-p430 casa-p431 casa-p432",
    "digital": "casa-p159 casa-p162 casa-p183 casa-p189 casa-p190 casa-p191 casa-p192 rates-1-1-7",
    "salary": "casa-p159 rates-1-1-7",
    "lounge": "casa-p4 casa-p36 rates-6-0-5 rates-6-0-14",
    "locker": "casa-p5 casa-p19 casa-p20",
    "monthly": "casa-p951 casa-p953 casa-p956",
    "green": "casa-p976 casa-p979 casa-p980",
    "foreign": "casa-p958 casa-p961 casa-p962 casa-p963 casa-p964 casa-p967 casa-p968",
    "liquid": "casa-p969 casa-p971 casa-p972 casa-p974 casa-p975",
    "annual": "casa-p944 casa-p948 casa-p949 rates-2-0-9",
    "term": "casa-p944 casa-p948 casa-p949",
    "topup": "assets-p92 assets-p93",
    "renovate": "assets-p86 assets-p87",
    "personal": "assets-p1 assets-p9",
    "terms": "rates-3-1-15 assets-p38 assets-p44 assets-p45",
    "housing": "assets-p77 assets-p78 rates-3-1-3 rates-3-1-10",
}
EN = {
    "digital": "AU Digital Savings has no minimum balance and offers video KYC in eligible locations. You need to be an Indian citizen aged 18 or older with valid KYC documents.",
    "kids": "AU Kids Savings lets parents set debit card limits for children over 10. The child must live in India, be under 18 and have the required KYC documents.",
    "salary": "Salary alone doesn't determine the right account. Do you need a salary account or would AU Digital Savings with zero minimum balance suit you, subject to eligibility?",
    "lounge": "Do you prefer debit or credit, and what's your annual fee budget? Royale debit gives 8 free domestic airport lounge visits a year after ₹5,000 spent on that card in the previous calendar quarter, with a standard annual fee of ₹1,399 that Cards should confirm for your account.",
    "shopping": "The published benefits don't distinguish cards for online shopping. Would you prefer cashback or discounts, and should I connect you to Cards?",
    "locker": "Royale Savings offers half off locker rent for one locker per family group. The group needs a ₹1 lakh average monthly balance or a ₹20 lakh FD for at least 6 months.",
    "monthly": "An AU Recurring Deposit lets you save regularly starting at ₹100 a month.",
    "green": "The AU Planet First Green FD supports sustainable sectors and requires at least ₹5,000.",
    "foreign": "For NRIs, AU FCNR (B) keeps deposits in USD, EUR, GBP or CAD with a minimum of 500 units of the chosen currency.",
    "liquid": "An overdraft against an FD of at least ₹1,000 gives instant access to money without breaking the deposit. You pay interest only on what you use.",
    "annual": "An AU FD starts at ₹1,000 for 7 days to 10 years, and the published one-year domestic callable rates below ₹3 crore are 6.35% for regular customers and 6.85% for seniors, without a guaranteed quote. Are you a resident or an NRI, and a regular or senior customer?",
    "term": "An AU fixed deposit starts at ₹1,000 for 7 days to 10 years, with no rate guaranteed here. Are you a resident or an NRI, and a regular or senior customer?",
    "topup": "AU Home Top-Up provides extra funds if you have an existing home loan.",
    "renovate": "AU Home Improvement Loan is for repairs or upgrades to an existing home.",
    "personal": "An unsecured AU Personal Loan can cover education, weddings or emergencies with repayment over 12 to 60 months.",
    "profile": "Your actual terms depend on your profile, so a published maximum isn't a personal quote. Which product do you mean so I can connect you for an exact quote?",
    "terms": "AU Personal Loan interest is up to 30% a year and processing costs up to 4% of the approved amount, subject to a ₹2,000 minimum. Your exact terms depend on your profile, and Loans can confirm the quote and required documents.",
    "housing": "For a house or flat, AU Home Purchase Loan has a fixed rate ceiling of 22% for loans from ₹2 lakh to ₹500 lakh.",
    "quote": "Your terms depend on your profile — shall I connect you to Loans for an exact quote?",
    "missing": "I can't confirm a match for that need in the published terms. Would you like me to connect you to {team}?",
}
HI = {
    "digital": "AU Digital Savings में न्यूनतम बैलेंस रखने की ज़रूरत नहीं है। इसके लिए आपकी उम्र कम से कम 18 साल होनी चाहिए, आप भारतीय नागरिक हों और आपके पास मान्य केवाईसी दस्तावेज़ हों।",
    "kids": "AU Kids Savings में 10 साल से बड़े बच्चों को डेबिट कार्ड मिल सकता है और माता-पिता खर्च की सीमा तय कर सकते हैं। बच्चा भारत में रहता हो, 18 साल से छोटा हो और उसके केवाईसी दस्तावेज़ पूरे हों।",
    "salary": "सिर्फ़ वेतन से सही खाता तय नहीं होता। आपको सैलरी खाता चाहिए या पात्रता पूरी होने पर बिना न्यूनतम बैलेंस वाला AU Digital Savings खाता ठीक रहेगा?",
    "lounge": "आप डेबिट कार्ड चाहेंगे या क्रेडिट, और सालाना कितना शुल्क ठीक रहेगा? Royale डेबिट कार्ड पर पिछली कैलेंडर तिमाही में ₹5,000 खर्च करने पर साल में 8 बार घरेलू एयरपोर्ट लाउंज मुफ़्त है, और ₹1,399 के सामान्य सालाना शुल्क की पुष्टि अपने खाते के लिए Cards टीम से कर लें।",
    "shopping": "प्रकाशित जानकारी से ऑनलाइन खरीदारी के लिए कार्डों की तुलना नहीं हो पाती। आप कैशबैक चाहेंगे या छूट, और क्या मैं Cards टीम से बात कराऊँ?",
    "locker": "Royale Savings में परिवार के एक लॉकर का किराया आधा लगता है। परिवार का औसत मासिक बैलेंस ₹1 लाख या कम से कम 6 महीने की ₹20 लाख की एफडी होनी चाहिए।",
    "monthly": "हर महीने थोड़ी बचत के लिए AU Recurring Deposit में आप ₹100 महीने से शुरुआत कर सकते हैं।",
    "green": "AU Planet First ग्रीन एफडी से पर्यावरण के अनुकूल कामों को मदद मिलती है और न्यूनतम जमा ₹5,000 है।",
    "foreign": "एनआरआई के लिए AU FCNR (B) में डॉलर, यूरो, ब्रिटिश पाउंड या कनाडाई डॉलर रख सकते हैं। चुनी हुई मुद्रा की कम से कम 500 इकाइयाँ जमा करनी होंगी।",
    "liquid": "कम से कम ₹1,000 की एफडी पर ओवरड्राफ्ट लेकर आप एफडी तोड़े बिना तुरंत पैसे ले सकते हैं। ब्याज सिर्फ़ इस्तेमाल की गई रकम पर लगेगा।",
    "annual": "AU में ₹1,000 से 7 दिन से 10 साल तक की एफडी कर सकते हैं, और एक साल की ₹3 करोड़ से कम की घरेलू कॉलेबल एफडी की प्रकाशित दर सामान्य ग्राहकों के लिए 6.35% और वरिष्ठ नागरिकों के लिए 6.85% है। दर की गारंटी नहीं है, आप निवासी हैं या एनआरआई और सामान्य ग्राहक हैं या वरिष्ठ नागरिक?",
    "term": "AU की एफडी में 7 दिन से 10 साल के लिए कम से कम ₹1,000 जमा कर सकते हैं, लेकिन अभी किसी दर की गारंटी नहीं दे सकती। आप भारत में रहते हैं या एनआरआई हैं, और सामान्य श्रेणी में आते हैं या वरिष्ठ नागरिक हैं?",
    "topup": "मौजूदा होम लोन पर अतिरिक्त रकम चाहिए तो AU Home Top-Up काम आ सकता है।",
    "renovate": "मौजूदा घर की मरम्मत या उसमें सुधार के लिए AU Home Improvement Loan ले सकते हैं।",
    "personal": "शादी, पढ़ाई या अचानक आए खर्च के लिए बिना गिरवी वाला AU Personal Loan एक विकल्प है, जिसे चुकाने की अवधि 12 से 60 महीने है।",
    "profile": "आपकी असली दर आपकी प्रोफ़ाइल पर निर्भर करती है, इसलिए ज़रूरी नहीं कि अधिकतम दर ही लगे। आप किस उत्पाद की बात कर रहे हैं ताकि सही दर जानने के लिए मैं संबंधित टीम से बात करा सकूँ?",
    "terms": "AU Personal Loan पर सालाना ब्याज 30% तक और प्रोसेसिंग शुल्क मंज़ूर रकम का 4% तक है, जिसमें न्यूनतम शुल्क ₹2,000 है। असली शर्तें आपकी प्रोफ़ाइल पर निर्भर हैं और Loans टीम सही दर और ज़रूरी कागज़ात बता सकती है।",
    "housing": "घर या फ़्लैट के लिए AU Home Purchase Loan में ₹2 लाख से ₹500 लाख तक के ऋण पर तय ब्याज दर अधिकतम 22% है।",
    "quote": "आपकी शर्तें आपकी प्रोफ़ाइल पर निर्भर हैं, क्या सही दर के लिए Loans टीम से बात कराऊँ?",
    "missing": "उपलब्ध जानकारी में आपकी ज़रूरत से मेल खाता विकल्प नहीं मिला। क्या मैं {team} टीम से बात कराऊँ?",
}
MIX = {
    "digital": "AU Digital Savings mein minimum balance rakhna zaroori nahi hai. Aap Indian citizen hon, kam se kam 18 saal ke hon aur valid KYC documents hon.",
    "kids": "AU Kids Savings mein 10 saal se bade bachche ko debit card mil sakta hai aur parents spending limit tay kar sakte hain. Bachcha India mein rehta ho, 18 se chhota ho aur KYC documents poore hon.",
    "salary": "Sirf salary se account decide nahi hota. Salary account chahiye ya eligible hone par zero balance wala AU Digital Savings chalega?",
    "lounge": "Debit ya credit card chahiye, aur annual fee ka budget kya hai? Royale debit card par pichhle calendar quarter mein ₹5,000 spend kiya ho toh saal mein 8 domestic airport lounge visits free hain, aur standard annual fee ₹1,399 hai jo apne account ke liye Cards team se confirm kar lein.",
    "shopping": "Online shopping ke liye cards ka comparison available nahi hai. Cashback chahiye ya discounts, aur kya Cards team se baat karaun?",
    "locker": "Royale Savings mein family ke ek locker ka rent aadha hai. Family ka average monthly balance ₹1 lakh ho ya kam se kam 6 mahine ki ₹20 lakh ki FD ho.",
    "monthly": "Har mahine thoda bachana hai toh AU Recurring Deposit mein ₹100 mahine se shuru kar sakte hain.",
    "green": "AU Planet First Green FD sustainable projects ko support karti hai aur minimum deposit ₹5,000 hai.",
    "foreign": "NRI hain toh AU FCNR (B) mein USD, EUR, GBP ya CAD rakh sakte hain. Jo currency chunein uski kam se kam 500 units jama karni hongi.",
    "liquid": "Kam se kam ₹1,000 ki FD par overdraft se bina FD tode turant paise mil sakte hain. Interest sirf utne par lagega jitna aap use karein.",
    "annual": "AU FD ₹1,000 se 7 din se 10 saal tak ke liye hai, aur ₹3 crore se kam ki one-year domestic callable FD ka published rate regular ke liye 6.35% aur seniors ke liye 6.85% hai. Rate guaranteed nahi hai, aap resident hain ya NRI aur regular hain ya senior citizen?",
    "term": "AU FD mein ₹1,000 se shuru kar sakte hain, 7 din se 10 saal tak ke liye, lekin abhi rate guarantee nahi kar sakti. Aap resident hain ya NRI, aur regular customer hain ya senior citizen?",
    "topup": "Agar pehle se home loan hai toh extra funds ke liye AU Home Top-Up dekh sakte hain.",
    "renovate": "Apne maujooda ghar ki repairs ya upgrades ke liye AU Home Improvement Loan dekh sakte hain.",
    "personal": "Shaadi, padhai ya emergency ke liye unsecured AU Personal Loan ek option hai, jise 12 se 60 mahine mein chuka sakte hain.",
    "profile": "Actual rate aapki profile par depend karta hai, maximum rate zaroori nahi ki aapka ho. Kaunsa product hai, taaki exact quote ke liye sahi team se connect kar sakun?",
    "terms": "AU Personal Loan ka interest saalana 30% tak aur processing fee approved amount ki 4% tak hai, minimum fee ₹2,000 hai. Actual terms aapki profile par depend karti hain aur Loans team exact quote aur documents confirm kar sakti hai.",
    "housing": "Ghar ya flat ke liye AU Home Purchase Loan mein ₹2 lakh se ₹500 lakh tak ke loan par fixed rate 22% tak hai.",
    "quote": "Terms aapki profile par depend karti hain, exact quote ke liye Loans team se connect karun?",
    "missing": "Published details mein aapki zaroorat ka match nahi mila. Kya {team} team se baat karaun?",
}
TEXT = {"en": EN, "hi": HI, "hinglish": MIX}

# Normalize only for the needs matcher. Neither the caller nor history is rewritten.
ALIASES = {
    "which": r"कौन\s*स[ाीे]|किस तरह|\bk[ao]u?n\s*s[aei]\b|चुन|सुझा|बेहतर|सही रहेगा|\bsahi\b",
    "card": "कार्ड",
    "account": "खात[ाे]|अकाउंट",
    "deposit": "जमा योजना|डिपॉज़िट",
    "fd": "एफडी|एफ़डी",
    "loan": "लोन|ऋण",
    "home": "होम|घर|मकान",
    "extra": "और रकम|अतिरिक्त|aur pais[ae]",
    "buy": "खरीद|kharid",
    "renovate": "मरम्मत|marammat",
    "personal": "पर्सनल",
    "wedding": "शादी|shaadi",
    "education": "पढ़ाई|padhai",
    "child": "बेट[ीे]|बच्च|bachch|bacch",
    "monthly": "हर महीने|हर माह|har mahine|har mahina",
    "salary": "वेतन|सैलरी|tankhwa",
    "zero balance": r"बैलेंस.{0,25}नहीं|balance.{0,25}(?:नहीं|nahi)|(?:बिना|शून्य|जीरो).{0,12}बैलेंस|bina balance",
    "lounge": "लाउंज",
    "online": "ऑनलाइन",
    "green": "पर्यावरण|ग्रीन",
    "foreign currency": "विदेशी मुद्रा|यूरो|डॉलर",
    "before maturity": "maturity से पहले|maturity se pehle|बिना तोड़े|tode bina|तोड़ना नहीं",
    "year": "साल|saal",
    "rate": "ब्याज|दर",
    "profile": "प्रोफ़ाइल|प्रोफाइल",
    "need": "चाहिए|chahiye|चाहता|चाहती|ज़रूरत",
    "document": "दस्तावेज|कागज़",
    "credit": "क्रेडिट",
    "locker": "लॉकर",
}


def normalize(q):
    for term, pattern in ALIASES.items():
        q = re.sub(pattern, " " + term + " ", q)
    return " ".join(q.split())


ASK = {
    "profile",
    "personal",
    "housing",
    "annual",
    "term",
    "salary",
    "lounge",
    "shopping",
    "missing",
}


def select(q):
    # A prospective quote is different from an existing loan or a tariff lookup.
    if (
        not any(re.search(pattern, q) for pattern in FAMILIES.values())
        and re.search(r"rate|limit|eligibility", q)
        and re.search(r"profile|fixed for everyone|same for everyone", q)
    ):
        return "profile", "General"
    if (
        re.search(
            r"(?:need|want|apply for|looking for|recommend) (?:a |an )?personal loan|personal loan(?: hai)? need",
            q,
        )
        and "personal loan" in q
        and re.search(r"interest|rate|fee|document", q)
    ):
        return "terms", "Loans"
    if not choosing(q) or "credit card" in q:
        return None
    if re.search("buy|purchase", q) and re.search("home|house|flat", q) and "loan" in q:
        return "housing", "Loans"

    teams = [t for t, pattern in FAMILIES.items() if re.search(pattern, q)]
    if not teams:
        return None
    team = teams[0]
    if re.search(
        r"lifetime|for life|आजीवन",
        q,
    ):
        return "missing", team
    for key, (allowed, pattern) in NEEDS.items():
        if team in allowed.split() and re.search(pattern, q):
            if re.search(
                r"international lounge|without (?:any )?spend|no spend|unlimited|guaranteed|crypto|no annual fee|free lounge.*no fee",
                q,
            ):
                return "missing", team
            if key == "topup" and "home" not in q:
                continue
            if key == "term" and re.search(r"\b(?:one|1|ek|एक)[ -]year|12 months", q):
                return "annual", team
            return key, team
    return None


def recommend(q, lang, *, standalone=False):
    if lang not in TEXT or len(q) > 600:
        return None
    caller = public_only(q, planning=True)
    if re.search(
        r"मेर[ाीे] (?:बैलेंस|कार्ड|खात)|mera balance|meri emi|my (?:savings|loan) balance",
        caller,
    ):
        return None
    if not caller or re.search(
        r"\b(?:block|unblock|disable|enable|outstanding|emi|statement|transactions?|ending|my balance|my card|my account)\b",
        caller,
    ):
        return None
    match = select(normalize(caller))
    if not match:
        return None
    key, team = match
    text = TEXT[lang][key].format(team=team)
    if key in {"personal", "housing"}:
        text += " " + TEXT[lang]["quote"]
    ids = SOURCES.get(key, "").split()
    if ids:
        if not approved():
            return Reply(lang, "clarify", TEXT[lang]["missing"].format(team=team))
        sources = tuple(approved_passages().get(k) for k in ids)
        if not all(
            p
            and p["source"]
            and p["section"]
            and (not p["page"] or p["effective_date"] == DATE)
            for p in sources
        ) or not grounded_numbers(text, sources):
            return Reply(lang, "clarify", TEXT[lang]["missing"].format(team=team))
    else:
        sources = ()
    # The rules-only Session contract includes the publication date in speech
    # and treats a sourced answer with a follow-up as an answer.
    if standalone and any(p["page"] for p in sources):
        text = f"{DATE} — {text}"
    if standalone and key in {"missing", "shopping"}:
        return Reply(lang, "handoff", text, queue=team)
    return Reply(
        lang,
        "clarify" if key in ASK and not (standalone and sources) else "answer",
        text,
        queue="Loans" if key == "terms" else None,
        citations=sources,
    )
