# 12-regional · Gujarati and Punjabi speech

## Progress

- Started from `334add5` on `task/12-regional`. All inputs are synthetic and all bank and queue operations are SIMULATED. No provider requests, recordings of people, AWS, deployment or UI changes.
- Reproduced two Gujarati routing errors on clean reference text and a transfer consent error in both languages with a mocked translator. Added [offline regressions](../../tests/test_regional_pairs.py). The [matched decoder comparison](../../scripts/benchmark/regional_pairs.py) runs outside CI.
- #40 and #41 remain open for fluent review and real speech validation. The [Gnani recogniser](../../voice/gnani.py) still uses `indic-auto`. Verification and separate keypad confirmation are unchanged.

## Downstream failures isolated without audio

The [baseline](../../bench/results-12-regional/before.json) replays exact synthetic references through speech control at `334add5`, with the target language selected and no translator. In both languages the three original caller lines route correctly. Three of six new paraphrases reach the expected route. The alternatives asking about remaining funds, a block “for a little while”, and connection to a bank employee return clarification. These are deterministic routing gaps even with perfect text. We did not add new positive matches for those phrases.

- **Gujarati** — “મારું ડેબિટ કાર્ડ હંગામી રીતે બ્લોક ન કરો.” started verification for a temporary block. “મને એજન્ટ સાથે ન જોડો.” offered a transfer again. Neither wrote to the bank or queued a request. The [negation check](../../dialogue/indic/caller.py) now recognises standalone ન and related forms. It leaves the suffix in બેંકના intact.
- **Both languages** — With an open offer, substituting a translator reply of “yes” for “શા માટે?” or “ਕਿਉਂ?” caused a SIMULATED transfer. This is an injected failure case, with no claim about the frequency of such translations. The [regional adapter](../../dialogue/indic/adapter.py) now checks the original utterance against existing assent forms or the selected language’s exact affirmative before accepting a proposed assent. This shared check applies across regional languages. It cannot recover negation already lost by recognition.

The [stream tests](../../tests/test_regional_pairs.py) use synthetic recogniser events, mocked translation and a local database. They exercise silence, an affirmative with no offer, low-confidence and separate affirmative turns, refusal followed by a stale yes, and the distinction between accepting a transfer and confirming a card change. During verification or confirmation the microphone is paused. Cancellation of a pending block is a keypad event. Negative spoken instructions before verification are a separate check.
