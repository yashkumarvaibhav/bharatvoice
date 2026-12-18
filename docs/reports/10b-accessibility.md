# 10b · Accessibility on request · SIMULATED banking

## Progress

- Started from main `53103c9` on `task/10b-accessibility`. Added call-scoped speech rate, writer guidance and append-only preference events in separate commits.
- Offline regression tests cover all 11 languages. Regional cues and acknowledgements are machine-drafted and await native review. No UI changes.
- Paid evidence is gated on free checks and branch CI.

## Behaviour

Use a standalone request such as “please speak slowly”, “थोड़ा धीरे बोलिए” or “slow karke bolo”. “Normal speed” restores the default. “Simple words please”, “सरल भाषा में बताइए” and “aasaan bhasha mein samjhao” request simpler answers. “Normal” restores the original writing style. Each setting persists independently. See the [cue lists](../../dialogue/accessibility.py).

Slow playback uses [Gnani Timbre](https://docs.gnani.ai/api/TTS/tts-websocket) speed 0.8 for v3 and 0.85 for the Hinglish v2.5 voice. The [OpenAI fallback](https://platform.openai.com/docs/api-reference/audio/createSpeech) uses the same multipliers. Protected reads stay local at 140 words per minute. Slow mode skips normal-speed waiting clips, cached audio and speculative opening playback.

Simple mode adds a system instruction to the public writer, including backup workers, and guides translation of cited regional replies. Fixed templates, evidence checks and policy are unchanged. The instruction cannot guarantee a model preserves every condition. The call audit records both flags after each request, without caller text. No preference event means both defaults.
