"""Per-read, offline speech. The only input pipe carries checked assistant text."""

import asyncio
import audioop
import calendar
import re
from contextlib import aclosing, suppress

from dialogue import accessibility
from dialogue.personal_speech import HINDI_MONTHS
from voice.install_piper import MODELS, directory
from voice.offline import Stock, spoken_numbers
from voice.timing import mark

# Match median Gnani cue levels without buffering or profiling callers.
# Derived from the SIMULATED listening run in bench/results-12b/levels.json.
GAIN = {"en": 0.25, "hi": 0.17, "hinglish": 0.57}

# Pronunciation, not translation. Hindi phonemisation otherwise switches to
# English for entire Roman sequences (including "mein", "hai" and "ki").
# Limit rewrites to words in the fixed local templates. Preserve other names.
PRONUNCIATIONS = {
    **dict(zip(map(str.lower, calendar.month_name[1:]), HINDI_MONTHS[1:], strict=True)),
    "emi": "ई एम आई",
    "emis": "ई एम आईज़",
    "fd": "एफ डी",
    "pos": "पी ओ एस",
    "atm": "ए टी एम",
    "ecom": "ई कॉम",
    "upi": "यू पी आई",
    "account": "अकाउंट",
    "accounts": "अकाउंट्स",
    "balance": "बैलेंस",
    "savings": "सेविंग्स",
    "loan": "लोन",
    "loans": "लोन्स",
    "card": "कार्ड",
    "cards": "कार्ड्स",
    "credit": "क्रेडिट",
    "debit": "डेबिट",
    "date": "डेट",
    "due": "ड्यू",
    "ending": "एंडिंग",
    "endings": "एंडिंग्स",
    "block": "ब्लॉक",
    "blocked": "ब्लॉक्ड",
    "temporary": "टेम्पररी",
    "permanent": "परमानेंट",
    "temporarily": "टेम्पररिली",
    "permanently": "परमानेंटली",
    "payments": "पेमेंट्स",
    "withdrawals": "विड्रॉल्स",
    "keypad": "कीपैड",
    "confirm": "कन्फर्म",
    "online": "ऑनलाइन",
    "help": "हेल्प",
    "aapki": "आपकी",
    "iski": "इसकी",
    "aapka": "आपका",
    "aapke": "आपके",
    "aapne": "आपने",
    "ek": "एक",
    "do": "दो",
    "teen": "तीन",
    "doosre": "दूसरे",
    "hai": "है",
    "hain": "हैं",
    "mein": "में",
    "aur": "और",
    "ki": "की",
    "ka": "का",
    "ko": "को",
    "ke": "के",
    "par": "पर",
    "liye": "लिए",
    "se": "से",
    "ab": "अब",
    "yeh": "ये",
    "nahi": "नहीं",
    "kya": "क्या",
    "baaki": "बाकी",
    "wala": "वाला",
    "wale": "वाले",
    "kaunsi": "कौनसी",
    "kaunsa": "कौनसा",
    "chahiye": "चाहिए",
    "kijiye": "कीजिए",
    "band": "बंद",
    "chalu": "चालू",
    "honge": "होंगे",
    "hogi": "होगी",
    "hue": "हुए",
    "hui": "हुई",
    "ho": "हो",
    "kiya": "किया",
    "gaya": "गया",
    "lag": "लग",
    "lagayein": "लगाएँ",
    "lagengi": "लगेंगी",
    "hat": "हट",
    "hataun": "हटाऊँ",
    "karun": "करूँ",
    "rahengi": "रहेंगी",
    "paas": "पास",
    "zyada": "ज़्यादा",
    "sabse": "सबसे",
    "alag": "अलग",
    "mila": "मिला",
    "kar": "कर",
    "paayi": "पाई",
    "sirf": "सिर्फ़",
    "mujhe": "मुझे",
    "dikh": "दिख",
    "raha": "रहा",
    "rahi": "रही",
    "rahe": "रहे",
    "aisa": "ऐसा",
    "koi": "कोई",
    "mere": "मेरे",
    "poori": "पूरी",
    "mutabik": "मुताबिक",
    "kharch": "खर्च",
    "kiye": "किए",
    "bhar": "भर",
    "di": "दी",
    "de": "दे",
    "sakti": "सकती",
    "hone": "होने",
    "wajah": "वजह",
    "agle": "अगले",
    "saat": "सात",
    "din": "दिन",
}


def local_script(text, language):
    if language == "en":
        return re.sub(
            r"\b(EMI|ATM|POS|FD|UPI)(s?)\b", lambda m: " ".join(m[1]) + m[2], text
        )
    if language not in ("hi", "hinglish"):
        return text
    return re.sub(
        "[a-zA-Z]+",
        lambda m: PRONUNCIATIONS.get(m[0].lower(), m[0]),
        text,
    )


def pronunciation(text, language):
    return spoken_numbers(local_script(text, language), language)


def command(language):
    root = directory()
    model = MODELS["hi" if language == "hinglish" else language]
    return [
        str(root / "piper"),
        "--model",
        str(root / (model + ".onnx")),
        "--length_scale",
        "1.25" if accessibility.slow_voice.get() else "1",
        "--output_raw",
    ]


async def piper(text, language):
    proc = await asyncio.create_subprocess_exec(
        *command(language),
        "--quiet",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={"LANG": "C.UTF-8"},
    )
    try:
        proc.stdin.write((" ".join(text.split()) + "\n").encode())
        proc.stdin.close()
        state = None
        odd = b""
        while chunk := await asyncio.wait_for(proc.stdout.read(4410), timeout=12):
            raw = odd + chunk
            size = len(raw) // 2 * 2
            odd = raw[size:]
            if size:
                pcm, state = audioop.ratecv(raw[:size], 2, 1, 22050, 16000, state)
                if pcm:
                    yield audioop.mul(pcm, 2, GAIN[language])
        if await asyncio.wait_for(proc.wait(), timeout=2) or odd:
            raise RuntimeError("Incomplete local speech")
    finally:
        if proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.kill()
            # Drain any buffered output so subprocess shutdown cannot stall.
            await proc.communicate()


async def private_audio(text, language):
    if language in ("en", "hi", "hinglish"):
        played = False
        try:
            async with aclosing(
                piper(pronunciation(text, language), language)
            ) as stream:
                async for chunk in stream:
                    played = True
                    mark("piper")
                    yield chunk
            if played:
                return
        except (OSError, RuntimeError, ValueError, audioop.error):
            if played:
                # Repeating a partial amount in another voice is unsafe.
                raise
    mark("stock")
    async with aclosing(
        Stock().speak(local_script(text, language), language)
    ) as stream:
        async for chunk in stream:
            yield chunk
