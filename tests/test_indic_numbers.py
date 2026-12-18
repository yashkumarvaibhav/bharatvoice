import pytest

from app.languages import REGIONAL, column
from dialogue.indic_numbers import ASK, NO, RIGHT, YES, Numbers, normalize

# Independently spelt caller phrases including inflected time units.
CASES = column(
    "০১২৩৪৫৬৭৮৯|૦૧૨૩૪૫૬૭૮૯|೦೧೨೩೪೫೬೭೮೯|൦൧൨൩൪൫൬൭൮൯|०१२३४५६७८९|੦੧੨੩੪੫੬੭੮੯|௦௧௨௩௪௫௬௭௮௯|౦౧౨౩౪౫౬౭౮౯"
)
SAMPLES = {
    "bn": "এক দুই দশ বারো বিশ ত্রিশ নব্বই শত হাজার লাখ কোটি দিন মাস বছর আড়াই",
    "gu": "એક બે દસ બાર વીસ ત્રીસ નેવું સો હજાર લાખ કરોડ દિવસ મહિના વર્ષ અઢી",
    "kn": "ಒಂದು ಎರಡು ಹತ್ತು ಹನ್ನೆರಡು ಇಪ್ಪತ್ತು ಮೂವತ್ತು ತೊಂಬತ್ತು ನೂರು ಸಾವಿರ ಲಕ್ಷ ಕೋಟಿ ದಿನ ತಿಂಗಳು ವರ್ಷ ಎರಡೂವರೆ",
    "ml": "ഒരു രണ്ടു പത്ത് പന്ത്രണ്ട് ഇരുപത് മുപ്പത് തൊണ്ണൂറ് നൂറ് ആയിരം ലക്ഷം കോടി ദിവസം മാസം വർഷം രണ്ടര",
    "mr": "एक दोन दहा बारा वीस तीस नव्वद शंभर हजार लाख कोटी दिवस महिने वर्षे अडीच",
    "pa": "ਇੱਕ ਦੋ ਦਸ ਬਾਰਾਂ ਵੀਹ ਤੀਹ ਨੱਬੇ ਸੌ ਹਜ਼ਾਰ ਲੱਖ ਕਰੋੜ ਦਿਨ ਮਹੀਨੇ ਸਾਲ ਢਾਈ",
    "ta": "ஒரு இரண்டு பத்து பன்னிரண்டு இருபது முப்பது தொண்ணூறு நூறு ஆயிரம் லட்சம் கோடி நாட்கள் மாதங்கள் ஆண்டுகள் இரண்டரை",
    "te": "ఒక రెండు పది పన్నెండు ఇరవై ముప్పై తొంభై వంద వెయ్యి లక్ష కోటి రోజులు నెలలు సంవత్సరాలు రెండున్నర",
}


@pytest.mark.parametrize("lang", REGIONAL)
@pytest.mark.parametrize(
    ("index", "expected"),
    list(
        enumerate(
            (
                "1",
                "2",
                "10",
                "12",
                "20",
                "30",
                "90",
                "hundred",
                "thousand",
                "lakh",
                "crore",
                "day",
                "month",
                "year",
            )
        )
    ),
)
def test_words(lang, index, expected):
    assert normalize(SAMPLES[lang].split()[index], lang) == expected


@pytest.mark.parametrize("lang", REGIONAL)
def test_native(lang):
    words = SAMPLES[lang].split()
    assert normalize(CASES[lang], lang) == "0123456789"
    numbers = Numbers()
    assert numbers.hear("FD " + words[-1] + " " + words[-2], lang)[1].text == ASK[lang]
    value = "FD " + CASES[lang][1:3] + " " + words[-3]
    readback = numbers.hear(value, lang)[1]
    assert "12" in readback.text and RIGHT[lang] in readback.text
    assert numbers.hear(YES[lang], lang) == ("fd 12 month", None)
    assert numbers.hear(value, lang, speech=True)[1]
    assert numbers.hear(NO[lang], lang)[1].text == ASK[lang]
    assert numbers.hear(CASES[lang], lang) == ("[redacted]", None)


@pytest.mark.parametrize("lang", REGIONAL)
def test_frequency_is_not_a_duration(lang):
    each = column(
        "প্রতি মাসে|દર મહિને|ಪ್ರತಿ ತಿಂಗಳು|എല്ലാ മാസവും|दर महिन्याला|ਹਰ ਮਹੀਨੇ|ஒவ்வொரு மாதமும்|ప్రతి నెలా"
    )
    assert Numbers().hear(each[lang], lang) == ("monthly", None)
