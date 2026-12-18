"""Render one fixed stock greeting to an in-memory pipe with system eSpeak NG."""

import base64
import ctypes as c
import json
import sys

from app.languages import GREET

# Only stock prompts or trusted Session replies.
PROMPTS = {
    **{k: (k, v) for k, v in GREET.items()},
    "caller-en": ("en", "Wait, please switch to Hindi."),
    "caller-hi": ("hi", "रुकिए, मुझे अंग्रेज़ी में बात करनी है।"),
    "caller-mix": ("hi", "नहीं, प्लीज़ हिंग्लिश में स्विच कीजिए।"),
    "en": (
        "en-us",
        "Hello. I'm A U's automated assistant. Choose English, Hindi or Hinglish.",
    ),
    "hi": ("hi", "नमस्ते। मैं ए यू की स्वचालित सहायक हूँ। अंग्रेज़ी, हिंदी या हिंग्लिश चुनें।"),
    "mix": ("hi", "नमस्ते। मैं ए यू की ऑटोमेटेड असिस्टेंट हूँ। इंग्लिश, हिंदी या हिंग्लिश सेलेक्ट करें।"),
}


def render(language, reply=None, *, slow=False):
    voice, prompt = PROMPTS[language]
    lib = c.CDLL("libespeak-ng.so.1")
    rate = lib.espeak_Initialize(2, 0, None, 0)  # AUDIO_OUTPUT_SYNCHRONOUS
    if rate <= 0 or lib.espeak_SetVoiceByName(voice.encode()):
        raise RuntimeError("Missing voice")
    if slow:
        lib.espeak_SetParameter(1, 140, 0)  # espeakRATE, 80% of 175 words/min
    audio = bytearray()

    @c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
    def collect(samples, count, events):
        if samples:
            audio.extend(c.string_at(samples, count * 2))
        return 0

    lib.espeak_SetSynthCallback(collect)
    text = (reply or prompt).encode()
    if (
        lib.espeak_Synth(text, c.c_size_t(len(text) + 1), 0, 1, 0, 1, None, None)
        or not audio
    ):
        raise RuntimeError("Synthesis failed")
    return {"rate": rate, "pcm": base64.b64encode(audio).decode()}


if __name__ == "__main__":
    print(json.dumps(render(sys.argv[1])))
