"""Reviewed financial relationships over the digest-pinned KB.

The writer can select a relation. It cannot supply a number to the renderer.
Keep product, attribute, value and conditions together, including exceptions.
"""

import re
from dataclasses import dataclass

from kb.retrieve import body, canonical, terms
from kb.search import months, slab_id


@dataclass(frozen=True)
class Fact:
    subject: str
    attribute: str
    value: str
    qualifiers: str
    speech: tuple[str, str, str]

    def spoken(self, lang):
        return self.speech[("en", "hi", "hinglish").index(lang)]

    def slots(self):
        return [self.subject, self.attribute, self.value, self.qualifiers]


# Relationships whose conditions span cells, or which require non-literal translation.
# The ID and corpus digest pin each reviewed translation to the organiser's wording.
REVIEWED = {
    "rates-5-0-29": Fact(
        "credit card",
        "late payment",
        "15%",
        "total due; min ₹10 max ₹1300",
        (
            "Late payment costs 15% of the total amount due, with a ₹10 floor and a ₹1,300 cap.",
            "देर से भुगतान पर कुल बकाया का 15% लगता है, न्यूनतम ₹10 और अधिकतम ₹1,300।",
            "Late payment par total due ka 15% lagta hai, minimum ₹10 aur maximum ₹1,300.",
        ),
    ),
    "rates-5-0-27": Fact(
        "credit card",
        "cash advance",
        "2.5% or ₹500",
        "higher; Zenith+ and Traverse NRI exempt",
        (
            "Cash advances cost 2.5% of the withdrawal or ₹500, whichever is higher. Zenith+ and Traverse NRI have no withdrawal fee.",
            "नकद निकासी पर रकम का 2.5% या ₹500, जो अधिक हो, लगता है। Zenith+ और Traverse NRI पर यह शुल्क नहीं है।",
            "Cash withdrawal par 2.5% ya ₹500, jo zyada ho, lagta hai. Zenith+ aur Traverse NRI par ye fee nahi hai.",
        ),
    ),
    "rates-5-0-30": Fact(
        "credit card",
        "overlimit",
        "2.5%",
        "excess amount; minimum ₹500",
        (
            "The overlimit fee is 2.5% of the excess amount, with a ₹500 minimum.",
            "लिमिट से ऊपर की राशि का 2.5% शुल्क लगता है, न्यूनतम ₹500।",
            "Limit se upar ki rakam ka 2.5% lagta hai, minimum ₹500.",
        ),
    ),
    "rates-5-0-35": Fact(
        "credit card",
        "reward redemption",
        "₹99",
        "plus GST per successful redemption",
        (
            "Each successful reward redemption costs ₹99 plus GST.",
            "हर सफल रिवॉर्ड रिडेम्प्शन पर ₹99 और GST लगता है।",
            "Har successful reward redemption par ₹99 plus GST lagta hai.",
        ),
    ),
    "rates-5-0-37": Fact(
        "credit card",
        "duplicate statement",
        "₹100",
        "per physical copy",
        (
            "Each duplicate paper statement costs ₹100.",
            "स्टेटमेंट की हर डुप्लीकेट पेपर कॉपी का शुल्क ₹100 है।",
            "Har duplicate paper statement ka charge ₹100 hai.",
        ),
    ),
    "rates-5-0-38": Fact(
        "credit card",
        "outstation cheque processing",
        "₹25",
        "per cheque",
        (
            "Processing an outstation cheque costs ₹25 per cheque.",
            "हर बाहरी चेक की प्रोसेसिंग पर ₹25 लगते हैं।",
            "Har outstation cheque ki processing ke ₹25 lagte hain.",
        ),
    ),
    "rates-7-0-13": Fact(
        "all accounts",
        "cheque book issue",
        "nil",
        "all accounts",
        (
            "Cheque books are issued free for all accounts.",
            "सभी खातों में चेक बुक जारी करने का शुल्क शून्य है।",
            "Sabhi accounts mein cheque book issue karna free hai.",
        ),
    ),
    "rates-7-0-15": Fact(
        "no dues certificate",
        "duplicate",
        "₹500",
        "duplicate only",
        (
            "A duplicate no dues certificate costs ₹500.",
            "डुप्लीकेट नो ड्यूज़ सर्टिफिकेट का शुल्क ₹500 है।",
            "Duplicate no dues certificate ki fee ₹500 hai.",
        ),
    ),
    "assets-p7": Fact(
        "personal loan",
        "amount",
        "₹15 lakh",
        "up to",
        (
            "Personal loans go up to ₹15 lakh.",
            "पर्सनल लोन की अधिकतम राशि ₹15 लाख है।",
            "Personal loan ki maximum rakam ₹15 lakh hai.",
        ),
    ),
    "assets-p9": Fact(
        "personal loan",
        "tenure",
        "12–60 months",
        "repayment",
        (
            "Personal loan repayment runs from 12 to 60 months.",
            "पर्सनल लोन चुकाने की अवधि 12 से 60 महीने है।",
            "Personal loan ki repayment 12 se 60 mahine ki hai.",
        ),
    ),
    "assets-p29": Fact(
        "personal loan",
        "age",
        "21 years",
        "minimum at application",
        (
            "Applicants must be at least 21 years old.",
            "आवेदन के समय न्यूनतम उम्र 21 साल है।",
            "Apply karte waqt minimum age 21 saal hai.",
        ),
    ),
    "assets-p30": Fact(
        "personal loan",
        "age",
        "65 years",
        "maximum at maturity",
        (
            "The maximum age at maturity is 65 years.",
            "लोन की मैच्योरिटी पर अधिकतम उम्र 65 साल है।",
            "Maturity par maximum age 65 saal hai.",
        ),
    ),
    "assets-p14": Fact(
        "personal loan",
        "collateral",
        "none",
        "unsecured",
        (
            "A personal loan requires no collateral.",
            "पर्सनल लोन में कुछ गिरवी रखने की ज़रूरत नहीं है।",
            "Personal loan ke liye collateral nahi chahiye.",
        ),
    ),
    "assets-p554": Fact(
        "gold loan",
        "amount",
        "₹20,000",
        "minimum against eligible ornaments",
        (
            "Gold loans start at ₹20,000 against eligible ornaments.",
            "पात्र गहनों पर गोल्ड लोन ₹20,000 से शुरू होता है।",
            "Eligible jewellery par gold loan ₹20,000 se shuru hota hai.",
        ),
    ),
    "assets-p562": Fact(
        "gold loan",
        "age",
        "18–70 years",
        "eligibility",
        (
            "Gold loan applicants must be 18 to 70 years old.",
            "गोल्ड लोन के लिए उम्र 18 से 70 साल होनी चाहिए।",
            "Gold loan ke liye age 18 se 70 saal honi chahiye.",
        ),
    ),
    "assets-p565": Fact(
        "gold loan",
        "purity",
        "18–22 carats",
        "pledged jewellery",
        (
            "Pledged gold jewellery must be 18 to 22 carats.",
            "गिरवी रखे सोने के गहने 18 से 22 कैरेट के होने चाहिए।",
            "Girvi rakhi gold jewellery 18 se 22 carat ki honi chahiye.",
        ),
    ),
    "casa-p190": Fact(
        "digital savings",
        "age",
        "18 years",
        "minimum",
        (
            "Digital Savings applicants must be at least 18.",
            "डिजिटल बचत खाते के लिए न्यूनतम उम्र 18 साल है।",
            "Digital Savings ke liye minimum age 18 saal hai.",
        ),
    ),
    "casa-p307": Fact(
        "Vikaas savings",
        "debit card fee",
        "₹200",
        "annual",
        (
            "The Vikaas debit card costs ₹200 a year.",
            "विकास डेबिट कार्ड का सालाना शुल्क ₹200 है।",
            "Vikaas debit card ka yearly charge ₹200 hai.",
        ),
    ),
    "casa-p359": Fact(
        "Swadesh savings",
        "cash withdrawal",
        "₹2,00,000",
        "daily debit card limit",
        (
            "The Swadesh debit card cash withdrawal limit is ₹2,00,000 a day.",
            "स्वदेश डेबिट कार्ड से रोज़ ₹2,00,000 तक नकद निकाल सकते हैं।",
            "Swadesh debit card ki daily cash withdrawal limit ₹2,00,000 hai.",
        ),
    ),
    "casa-p948": Fact(
        "FD",
        "tenure",
        "7 days to 10 years",
        "standard",
        (
            "FD tenures range from 7 days to 10 years.",
            "एफडी की अवधि 7 दिन से 10 साल तक है।",
            "FD ka tenure 7 din se 10 saal tak hai.",
        ),
    ),
    "casa-p956": Fact(
        "RD",
        "instalment",
        "₹100",
        "minimum monthly",
        (
            "The minimum monthly RD instalment is ₹100.",
            "आरडी की न्यूनतम मासिक किस्त ₹100 है।",
            "RD ki minimum monthly kist ₹100 hai.",
        ),
    ),
    "casa-p967": Fact(
        "FCNR",
        "deposit",
        "500 units",
        "minimum in selected currency",
        (
            "The FCNR minimum is 500 units of your chosen currency.",
            "FCNR में चुनी हुई मुद्रा की कम से कम 500 यूनिट चाहिए।",
            "FCNR mein chosen currency ki minimum 500 units chahiye.",
        ),
    ),
    "mf-p14": Fact(
        "mutual fund",
        "investment",
        "₹100",
        "minimum in certain schemes only",
        (
            "Some mutual fund schemes allow an investment starting at ₹100.",
            "कुछ म्यूचुअल फंड योजनाओं में निवेश ₹100 से शुरू हो सकता है।",
            "Kuch mutual fund schemes mein ₹100 se investment shuru ho sakta hai.",
        ),
    ),
}

EMI = [
    Fact(
        "Xpress EMI",
        "conversion",
        "1%",
        "of amount; min ₹99 plus GST",
        (
            "Xpress EMI conversion costs 1% of the amount, minimum ₹99 plus GST.",
            "Xpress EMI पर राशि का 1% लगता है, न्यूनतम ₹99 और GST।",
            "Xpress EMI conversion par amount ka 1% lagta hai, minimum ₹99 plus GST.",
        ),
    ),
    Fact(
        "Instant EMI",
        "conversion",
        "₹199",
        "plus GST per transaction",
        (
            "Instant EMI conversion costs ₹199 plus GST per transaction.",
            "Instant EMI पर प्रति लेनदेन ₹199 और GST लगता है।",
            "Instant EMI conversion par har transaction ke ₹199 plus GST lagte hain.",
        ),
    ),
]

OUTWARD = {
    "NEFT": (
        "₹2 up to ₹1 lakh, ₹10 above",
        (
            "Outward NEFT costs ₹2 per transaction up to ₹1 lakh and ₹10 above that.",
            "NEFT भेजने पर प्रति लेनदेन ₹1 लाख तक ₹2 और उससे ऊपर ₹10 लगते हैं।",
            "NEFT bhejne par per transaction ₹1 lakh tak ₹2 aur usse upar ₹10 lagte hain.",
        ),
    ),
    "RTGS": (
        "₹10 per transaction",
        (
            "Outward RTGS costs ₹10 per transaction.",
            "RTGS भेजने पर हर लेनदेन के ₹10 लगते हैं।",
            "Outward RTGS ke ₹10 per transaction lagte hain.",
        ),
    ),
    "IMPS": (
        "₹2.50 up to ₹10,000, ₹5 through ₹1 lakh, ₹15 above",
        (
            "IMPS costs ₹2.50 up to ₹10,000, ₹5 above ₹10,000 through ₹1 lakh, and ₹15 above ₹1 lakh.",
            "IMPS पर ₹10,000 तक ₹2.50, उससे अधिक और ₹1 लाख तक ₹5, फिर ₹15 लगते हैं।",
            "IMPS par ₹10,000 tak ₹2.50, usse upar ₹1 lakh tak ₹5, aur uske baad ₹15 lagte hain.",
        ),
    ),
}


REVIEWED.update(
    {
        "casa-p5": Fact(
            "Royale savings",
            "locker discount",
            "50%",
            "one per family group; eligibility and availability",
            (
                "Royale offers 50% off the rent for one locker per family group, subject to continued eligibility and locker availability.",
                "Royale में पात्रता बनी रहने और लॉकर उपलब्ध होने पर हर परिवार समूह को एक लॉकर के किराये में 50% छूट मिलती है।",
                "Royale ki eligibility maintain ho aur locker available ho to har family group ko ek locker ke rent par 50% discount milta hai.",
            ),
        ),
        "casa-p4": Fact(
            "Royale savings",
            "lounge",
            "8 domestic visits",
            "annual; ₹5,000 previous calendar quarter on Royale debit",
            (
                "Royale Savings offers 8 domestic lounge visits a year with ₹5,000 spent on the Royale debit card in the previous calendar quarter.",
                "Royale डेबिट कार्ड पर पिछली कैलेंडर तिमाही में ₹5,000 खर्च करने पर साल में 8 घरेलू लाउंज विज़िट मिलती हैं।",
                "Royale debit card par pichhli calendar quarter mein ₹5,000 spend karne par saal mein 8 domestic lounge visits milti hain.",
            ),
        ),
        "casa-p195": Fact(
            "Digital Savings",
            "documents",
            "Aadhaar and PAN",
            "opening",
            (
                "Digital Savings requires Aadhaar and PAN cards.",
                "डिजिटल बचत खाता खोलने के लिए Aadhaar और PAN कार्ड चाहिए।",
                "Digital Savings kholne ke liye Aadhaar aur PAN cards chahiye.",
            ),
        ),
        "casa-p961": Fact(
            "FCNR",
            "deposit currency",
            "USD EUR GBP CAD",
            "available",
            (
                "FCNR deposits are available in USD, EUR, GBP and CAD.",
                "FCNR जमा USD, EUR, GBP और CAD में उपलब्ध है।",
                "FCNR deposit USD, EUR, GBP aur CAD mein available hai.",
            ),
        ),
        "mf-p11": Fact(
            "mutual funds",
            "redemption",
            "business days",
            "generally prevailing NAV",
            (
                "Mutual fund units can be redeemed on business days, generally at the prevailing NAV.",
                "म्यूचुअल फंड यूनिट का रिडेम्प्शन कामकाजी दिनों में आम तौर पर उस समय के NAV पर होता है।",
                "Mutual fund units business days par redeem kar sakte hain, usually prevailing NAV par.",
            ),
        ),
        "casa-p972": Fact(
            "FD overdraft",
            "interest",
            "utilized amount",
            "only",
            (
                "FD overdraft interest applies only to the amount used.",
                "एफडी ओवरड्राफ्ट पर ब्याज सिर्फ इस्तेमाल की गई रकम पर लगता है।",
                "FD overdraft ka interest sirf use ki gayi amount par lagta hai.",
            ),
        ),
        "casa-p957": Fact(
            "RD",
            "suitability",
            "salaried or disciplined saving",
            "profile",
            (
                "An RD can suit salaried people or those building a savings habit.",
                "आरडी वेतन पाने वालों या नियमित बचत की आदत बनाने वालों के लिए उपयोगी हो सकती है।",
                "RD salaried logon ya regular saving ki aadat banane walon ke liye suitable ho sakti hai.",
            ),
        ),
        "casa-p358": Fact(
            "Swadesh savings",
            "debit card",
            "RuPay Platinum",
            "included",
            (
                "Swadesh Savings includes an AU RuPay Platinum debit card.",
                "स्वदेश बचत खाते में AU RuPay Platinum डेबिट कार्ड मिलता है।",
                "Swadesh Savings mein AU RuPay Platinum debit card milta hai.",
            ),
        ),
        "assets-p564": Fact(
            "gold loan",
            "ownership",
            "applicant",
            "pledged jewellery",
            (
                "The applicant must own the jewellery being pledged.",
                "गिरवी रखे जाने वाले गहने आवेदक के अपने होने चाहिए।",
                "Girvi rakhi jewellery ka owner applicant hi hona chahiye.",
            ),
        ),
        "casa-p979": Fact(
            "green FD",
            "purpose",
            "environmentally sustainable sectors",
            "Planet First",
            (
                "Planet First supports environmentally sustainable sectors.",
                "Planet First पर्यावरण को ध्यान में रखकर काम करने वाले टिकाऊ क्षेत्रों को समर्थन देती है।",
                "Planet First environmentally sustainable sectors ko support karti hai.",
            ),
        ),
    }
)


REVIEWED.update(
    {
        "assets-p552": Fact(
            "gold loan",
            "income proof",
            "up to ₹10 lakh",
            "may not require statements or income proof",
            (
                "For a gold loan up to ₹10 lakh, income proof or bank statements may not be needed.",
                "₹10 लाख तक के गोल्ड लोन के लिए आय का प्रमाण या बैंक स्टेटमेंट ज़रूरी नहीं भी हो सकता है।",
                "₹10 lakh tak ke gold loan ke liye income proof ya bank statement ki zaroorat shayad na pade.",
            ),
        ),
        "assets-p544": Fact(
            "gold loan",
            "LTV",
            "up to 84%",
            "eligible ornaments; product and regulatory guidelines",
            (
                "Funding can reach 84% of the value of eligible gold ornaments, subject to product and regulatory guidelines.",
                "उत्पाद और नियामक नियमों के अनुसार पात्र सोने के गहनों की कीमत का 84% तक लोन मिल सकता है।",
                "Product aur regulatory guidelines ke hisaab se eligible gold ornaments ki value ka 84% tak loan mil sakta hai.",
            ),
        ),
        "casa-p504": Fact(
            "Women Savings",
            "opening",
            "discontinued",
            "existing holders only",
            (
                "Women Savings is closed to new customers. Existing holders can continue under the applicable schedule of charges.",
                "महिला बचत खाते में नए ग्राहक नहीं जोड़े जा रहे हैं। मौजूदा ग्राहक लागू शुल्कों के अनुसार खाता जारी रख सकते हैं।",
                "Women Savings mein new onboarding band hai. Existing customers applicable charges ke saath account continue kar sakte hain.",
            ),
        ),
        "casa-p409": Fact(
            "Kids Savings",
            "debit card age",
            "above 10 years",
            "may be issued",
            (
                "A Kids Savings debit card may be issued to children over 10 years old.",
                "किड्स बचत खाते में 10 साल से अधिक उम्र के बच्चों को डेबिट कार्ड मिल सकता है।",
                "Kids Savings mein 10 saal se zyada age ke bachchon ko debit card mil sakta hai.",
            ),
        ),
        "casa-p431": Fact(
            "Kids Savings",
            "age eligibility",
            "under 18",
            "resident of India; government KYC",
            (
                "The child must be an Indian resident under 18 with government-issued KYC documents.",
                "बच्चा भारत का निवासी हो, उम्र 18 साल से कम हो और सरकारी KYC दस्तावेज़ हों।",
                "Bachcha India ka resident ho, age 18 saal se kam ho aur government-issued KYC documents hon.",
            ),
        ),
        "casa-p649": Fact(
            "senior citizen savings",
            "age eligibility",
            "60 years or older",
            "Indian resident",
            (
                "Senior Citizen Savings requires Indian residency and a minimum age of 60.",
                "वरिष्ठ नागरिक बचत खाते के लिए भारत का निवासी होना और उम्र कम से कम 60 साल होना ज़रूरी है।",
                "Senior Citizen Savings ke liye Indian resident hona aur age kam se kam 60 saal hona zaroori hai.",
            ),
        ),
        "casa-p282": Fact(
            "Vikaas savings",
            "ATM withdrawals",
            "up to 5 free",
            "AU and other banks",
            (
                "Vikaas includes up to 5 free ATM withdrawals across AU and other banks.",
                "विकास खाते में एयू और दूसरे बैंकों के एटीएम से 5 तक मुफ्त निकासी मिलती हैं।",
                "Vikaas mein AU aur doosre banks ke ATMs par 5 tak free withdrawals milte hain.",
            ),
        ),
        "casa-p309": Fact(
            "Vikaas savings",
            "non-maintenance fee",
            "6% of AMB shortfall",
            "₹50 cap; monthly credit or scheme waiver",
            (
                "Vikaas charges 6% of the AMB shortfall, capped at ₹50. There's no charge with a ₹5,000 monthly credit or an active PMJJBY, PMSBY or APY.",
                "विकास में AMB की कमी का 6%, अधिकतम ₹50 शुल्क है। ₹5,000 मासिक क्रेडिट या सक्रिय PMJJBY, PMSBY या APY होने पर शुल्क नहीं है।",
                "Vikaas mein AMB shortfall ka 6%, maximum ₹50 lagta hai. ₹5,000 monthly credit ya active PMJJBY, PMSBY ya APY ho to charge nahi hai.",
            ),
        ),
        "casa-p315": Fact(
            "Vikaas savings",
            "cash deposit fee",
            "5 transactions or ₹50,000 monthly",
            "first limit; then ₹5 per ₹1,000 minimum ₹100",
            (
                "Vikaas monthly cash deposits are free up to 5 transactions or ₹50,000, whichever comes first. Then it's ₹5 per ₹1,000, minimum ₹100.",
                "विकास में महीने में 5 लेनदेन या ₹50,000, जो पहले हो, तक नकद जमा मुफ्त है। फिर हर ₹1,000 पर ₹5, न्यूनतम ₹100 लगते हैं।",
                "Vikaas mein monthly 5 transactions ya ₹50,000, jo pehle ho, tak cash deposit free hai. Phir ₹5 per ₹1,000, minimum ₹100 lagte hain.",
            ),
        ),
        "casa-p812": Fact(
            "NRO to NRE",
            "transfer limit",
            "USD 1 million",
            "per calendar year subject to regulations",
            (
                "Subject to regulations, transfers from NRO to NRE can total up to USD 1 million per calendar year.",
                "नियमों के अधीन NRO से NRE में प्रति कैलेंडर वर्ष 10 लाख अमेरिकी डॉलर तक भेज सकते हैं।",
                "Regulations ke hisaab se NRO se NRE mein per calendar year USD 1 million tak transfer kar sakte hain.",
            ),
        ),
        "rates-7-0-9": Fact(
            "savings",
            "cheque return fee",
            "₹200 outward; ₹500 then ₹550 inward",
            "per outward cheque; first and later inward returns",
            (
                "For savings accounts, outward returns cost ₹200 per cheque. Inward returns cost ₹500 for the first transaction and ₹550 thereafter.",
                "बचत खाते में आउटवर्ड रिटर्न पर ₹200 प्रति चेक, इनवर्ड में पहले लेनदेन पर ₹500 और फिर ₹550 लगते हैं।",
                "Savings mein outward return par ₹200 per cheque, inward mein pehli transaction par ₹500 aur phir ₹550 lagte hain.",
            ),
        ),
        "rates-6-0-11": Fact(
            "debit card",
            "replacement fee",
            "₹300",
            "ivy ₹0, Shakti ₹280; GST 18%",
            (
                "Debit card replacement costs ₹300, except ₹0 for ivy and ₹280 for Shakti. GST applies at 18% on charges.",
                "डेबिट कार्ड बदलने का शुल्क ₹300 है, ivy में ₹0 और Shakti में ₹280। शुल्क पर 18% GST लागू है।",
                "Debit card replacement charge ₹300 hai, ivy mein ₹0 aur Shakti mein ₹280. Charges par 18% GST lagta hai.",
            ),
        ),
        "rates-6-0-5": Fact(
            "Royale debit card",
            "fee",
            "₹1,399",
            "Savings Royale ₹499; listed exemptions; 18% GST",
            (
                "The Royale debit card fee is ₹1,399, or ₹499 for Savings Royale. Royale CA, Company Secretary, NRE, Salary and Current accounts pay no fee. Charges attract 18% GST.",
                "Royale डेबिट कार्ड का शुल्क ₹1,399, Savings Royale में ₹499 है। Royale CA, Company Secretary, NRE, Salary और Current खातों में शुल्क नहीं है। शुल्क पर 18% GST लगता है।",
                "Royale debit card fee ₹1,399 hai, Savings Royale mein ₹499. Royale CA, Company Secretary, NRE, Salary aur Current accounts mein fee nahi hai. Charges par 18% GST lagta hai.",
            ),
        ),
        "rates-5-0-36": Fact(
            "credit card",
            "payment return fee",
            "2% of total due or ₹500",
            "higher; cheque ECS NACH autopay failure",
            (
                "For cheque, ECS, NACH or autopay failure, the payment return charge is 2% of total due or ₹500, whichever is higher.",
                "चेक, ECS, NACH या ऑटोपे विफल होने पर कुल बकाया का 2% या ₹500, जो अधिक हो, लगता है।",
                "Cheque, ECS, NACH ya autopay fail ho to total due ka 2% ya ₹500, jo zyada ho, lagta hai.",
            ),
        ),
        "rates-5-0-28": Fact(
            "credit card",
            "revolving interest",
            "Zenith+ 1.99%; AU CA 2.99%; other retail 3.75%",
            "monthly",
            (
                "Monthly revolving interest is 1.99% for Zenith+, 2.99% for AU CA and 3.75% for other AU retail cards.",
                "रिवॉल्विंग क्रेडिट पर मासिक ब्याज Zenith+ में 1.99%, AU CA में 2.99% और बाकी AU रिटेल कार्ड पर 3.75% है।",
                "Monthly revolving interest Zenith+ par 1.99%, AU CA par 2.99% aur baaki AU retail cards par 3.75% hai.",
            ),
        ),
    }
)


def relations(p, q):
    """Enumerate applicable fields from one pinned passage, never from caller numbers."""
    key = p["id"]
    keys = terms(q)
    cells = [s.strip() for s in body(p).split("|")]
    if key in REVIEWED:
        yield REVIEWED[key]
    elif key in {
        "rates-6-0-3",
        "rates-6-0-4",
        "rates-6-0-7",
        "rates-6-0-9",
        "rates-6-0-10",
    }:
        name, value = cells
        yield Fact(
            name,
            "fee",
            value,
            "18% GST on charges",
            (
                f"The listed fee for {name} is {value}. GST applies at 18% on charges.",
                f"{name} का शुल्क {value} है। शुल्क पर 18% GST लागू है।",
                f"{name} ki fee {value} hai. Charges par 18% GST lagta hai.",
            ),
        )
    elif key == "rates-5-0-32":
        for variants, rate in (
            (
                [
                    "Altura",
                    "Altura Plus",
                    "LIT",
                    "Business Cashback",
                    "AU KOSMO",
                    "AU SPONT",
                    "Xcite",
                ],
                "3.49%",
            ),
            (["Vetta"], "2.99%"),
            (["ABC Pro", "AU CA", "Zenith"], "1.99%"),
            (["Zenith+", "NOMO", "Traverse"], "0.99%"),
            (["ABC Flex", "ABC Nxt", "ABC Biz"], "3.5%"),
            (["ixigo"], "NIL"),
        ):
            for name in variants:
                if terms(name) and terms(name) <= keys:
                    yield Fact(
                        name,
                        "foreign currency markup",
                        rate,
                        "credit card",
                        (
                            f"The foreign currency markup for {name} is {rate}.",
                            f"{name} पर विदेशी मुद्रा मार्कअप {rate} है।",
                            f"{name} ka foreign currency markup {rate} hai.",
                        ),
                    )
    elif key == "rates-5-0-34":
        for fact in EMI:
            if not keys & {"instant", "xpress"} or keys & terms(fact.subject) & {
                "instant",
                "xpress",
            }:
                yield fact
    elif key in {"rates-7-0-5", "rates-7-0-6", "rates-7-0-7"}:
        name = cells[0].split()[0]
        if "inward" in keys or "outward" not in keys:
            yield Fact(
                name,
                "inward",
                "nil",
                "incoming",
                (
                    f"Inward {name} is free.",
                    f"{name} से पैसा पाने का शुल्क शून्य है।",
                    f"Inward {name} free hai.",
                ),
            )
        if "outward" in keys or "inward" not in keys:
            value, speech = OUTWARD[name]
            yield Fact(name, "outward", value, "outgoing", speech)
    elif key in {"casa-p949", "casa-p974", "casa-p980", "casa-p986"}:
        name = p["section"][1].split(". ", 1)[1]
        value = "₹" + body(p).split("Rs ")[-1].rstrip(".")
        yield Fact(
            name,
            "deposit amount",
            value,
            "minimum",
            (
                f"The minimum deposit for {name} is {value}.",
                f"{name} के लिए न्यूनतम जमा {value} है।",
                f"{name} ke liye minimum deposit {value} hai.",
            ),
        )
    elif key in {"casa-p563", "casa-p564"}:
        destination = body(p).split()[2]
        yield Fact(
            "Platinum World",
            destination + " lounge",
            "4",
            "per year",
            (
                f"Platinum World includes 4 complimentary {destination} lounge visits a year.",
                f"Platinum World में सालाना 4 {destination} लाउंज विज़िट मुफ्त हैं।",
                f"Platinum World mein saal mein 4 {destination} lounge visits free hain.",
            ),
        )
    elif key.startswith("rates-4-1-") and len(cells) == 5 and cells[1].isdigit():
        size = cells[0]
        if not terms(size) <= keys or ("extra" in keys and size == "Large"):
            return
        column = re.search(
            r"(?i)(?:category|class|type|श्रेणी|वर्ग)\s*([abcd])\b|\b([abcd])\s*(?:श्रेणी|वर्ग)",
            q,
        )
        if column:
            c = (column[1] or column[2]).upper()
            value = "₹" + cells[1 + "ABCD".index(c)]
            yield Fact(
                size + " locker",
                "rent",
                value,
                "annual " + c,
                (
                    f"Annual rent for a {size} locker in category {c} is {value}.",
                    f"श्रेणी {c} में {size} लॉकर का सालाना किराया {value} है।",
                    f"Category {c} mein {size} locker ka annual rent {value} hai.",
                ),
            )
    elif (
        key.startswith("rates-5-0-")
        and len(cells) == 2
        and p["section"][-1] == "Annual fees"
    ):
        name, fee = cells
        if re.search("lifetime free", fee, re.IGNORECASE) and "customizable" not in fee:
            yield Fact(
                name,
                "fee",
                "free",
                "lifetime",
                (
                    f"{name} is lifetime free.",
                    f"{name} का आजीवन शुल्क शून्य है।",
                    f"{name} lifetime free hai.",
                ),
            )
        elif m := re.search(r"[\d,]+", fee):
            value = "₹" + m[0]
            period = (
                "monthly"
                if "month" in fee.lower()
                else "one-time joining"
                if "joining" in fee.lower()
                else "annual"
            )
            tax = " plus applicable taxes" if "taxes" in fee else ""
            yield Fact(
                name,
                "fee",
                value,
                period + tax,
                (
                    f"The {name} {period} fee is {value}{tax}.",
                    f"{name} का {period} शुल्क {value}{' और लागू कर' if tax else ''} है।",
                    f"{name} ki {period} fee {value}{tax} hai.",
                ),
            )
    elif (
        key.startswith(("rates-1-1-", "rates-1-2-"))
        and len(cells) >= 3
        and re.match(r"\d|Nil", cells[-1])
    ):
        name = cells[-3] if len(cells) == 3 else cells[-4]
        if not terms(name) & keys:
            return
        if len(name) > 65:
            name = next(
                (
                    v.strip()
                    for v in re.split(",| & ", name)
                    if terms(v) & keys - {"saving", "account", "bank", "deposit"}
                ),
                None,
            )
            if not name:
                return
        a, b = [("₹" + x if x[0].isdigit() else x) for x in cells[-2:]]
        yield Fact(
            name,
            "minimum balance",
            a + " / " + b,
            "urban / core",
            (
                f"For {name}, the minimum is {a} in Urban and {b} in Core.",
                f"{name} का न्यूनतम बैलेंस अर्बन में {a} और कोर में {b} है।",
                f"{name} ka minimum balance Urban mein {a} aur Core mein {b} hai.",
            ),
        )
    elif (
        key.startswith(("rates-4-0-", "rates-3-1-"))
        and len(cells) == 3
        and "%" in cells[1]
    ):
        if key in {"rates-4-0-7", "rates-4-0-8"}:
            return  # Conflicting vehicle rows.
        name, interest, fee = cells
        if p["section"][0] == "Housing Loan/LAP":
            name = " ".join(p["section"][:2]) + " " + name
        for attr, cell in (("interest", interest), ("processing", fee)):
            if not (m := re.search(r"[\d.]+\s*%", cell)):
                continue
            value = m[0]
            basis = (
                " of the loan amount"
                if "loan amount" in cell.lower()
                else " p.a."
                if "p." in cell
                else ""
            )
            floor = ", minimum ₹2,000" if "minimum" in cell else ""
            yield Fact(
                name,
                attr,
                value,
                "up to" + basis + floor,
                (
                    f"{name} {attr} is up to {value}{basis}{floor}.",
                    f"{name} पर {attr} अधिकतम {value}{' ऋण राशि का' if 'loan' in basis else basis}{floor} है।",
                    f"{name} par {attr} maximum {value}{basis}{floor} hai.",
                ),
            )
    elif key.startswith(("rates-2-0-", "rates-3-0-")) and "fd" in keys:
        residence = "nre" if "nre" in keys else "nro" if "nro" in keys else "domestic"
        if (
            key != slab_id(months(q), residence)
            or {"nre", "nro"} <= keys
            or re.search(r"crore|non\s*callable|\d{3,}\s*lakh", canonical(q))
            or "senior" in keys
            and residence != "domestic"
        ):
            return
        for i, category in enumerate(
            ["regular", "senior"] if residence == "domestic" else ["regular"], 1
        ):
            if keys & {"regular", "senior"} and category not in keys:
                continue
            name = residence.upper() + " callable FD"
            value = cells[i]
            yield Fact(
                name,
                "interest",
                value,
                category + " below ₹3 crore " + cells[0],
                (
                    f"For {name} below ₹3 crore, {cells[0]}, the {category} rate is {value}.",
                    f"₹3 करोड़ से कम की {name} पर {cells[0]} के लिए {category} दर {value} है।",
                    f"₹3 crore se kam ki {name} par {cells[0]} ka {category} rate {value} hai.",
                ),
            )
