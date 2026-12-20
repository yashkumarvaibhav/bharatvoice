# 12-recovery · SIMULATED spoken call recovery

## Progress

- Reproduced #11 and #13 at `5d14427` using the expanded issue numbering. First push `4627f40` passed [CI 50630339830](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50630339830).
- Added [27 synthetic stream replays](../../tests/test_recovery.py) covering the greeting, warning, transfer, account choices, numeric readback and keypad. Rechecked #7, #8, #12 and #31–33. The gate is the [CI run on the submitted branch tip](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-recovery).
- All banking, verification and transfers were SIMULATED in disposable PostgreSQL schemas. No external speech or writer calls, deployment or UI changes. Microphone validation remains open.

## Priority failures

**#11 and #12.** After the single greeting, Roman “Hindi.” already worked on the base. Both “हिंदी।” and “हिन्दी।” reached the product path. With the offline failure transport each made two writer attempts and returned an English clarification offering a specialist. The session's switch patterns did not consume the Hindi sentence terminator. Language-only finals now pass a whole-utterance check before planning, including short low-confidence variants. All five tested choices returned Hindi with no writer request, queue or second greeting. A change during a verified account question preserved the menu.

**#13.** The base handled a plain “no”. “नहीं, धन्यवाद।” went to the writer, “Nahi, mujhe agent nahi chahiye” produced another offer, and “No, don’t transfer me to an agent” actually queued a SIMULATED Payments request. The narrow decline matcher let the negative sentence reach human-request routing. The live adapter now discards sensitive turns before numeric readback and planning. Declining clears the offer and deferred questions. Neither the stale nor the new cursor can accept the declined offer. An outstanding verified read choice can still be answered, subject to the existing expiry and ownership checks.

The English, Hindi and Hinglish replays each cycle through warnings for an unoffered number, a secret marker with an adjacent instruction and a mixed-script digit run. They check partial captions, reply text, fake speech, captured logs, audit details, public history, provider samples and mocked requests. No warning or decline sent a model request. Each resumed with a balance question, silent verification and a protected read. A separate English replay obtained a cited public answer through a mock writer and checked that its request excluded the discarded marker.

## Recovery and safety evidence

| Checks | Observed in the offline replay |
|---|---|
| #7, #8 | A spoken offered ending selected the owned savings account. An unoffered run warned. After decline the caller could still select an offered ending. In Hindi the caller selected 0001, switched to 0002, checked that account’s latest debit and asked for the next EMI with the original proof and zero transfers. |
| #10 | English and Hindi starts preserved Hindi grammar with “available balance”. A mixed sentence with Roman Hindi grammar switched to Hinglish. A Hindi sentence switched back, followed by Roman Hinglish and English. Short choices kept the selected language. |
| #14, #15, #17 | Silence alone started no recognition. Two voiced frames followed by an empty final gave the retry prompt. Further unusable finals suggested a representative without advancing the cursor or queuing anything. A usable answer reset the streak. Short ordinals and single-target corrections chose the expected account in all three languages. |
| #14, #13 | A spoken representative request produced an offer. A refusal cleared it. Low-confidence assent retried, then clear assent created one receipt for the offered team. A lost-credit block request offered urgent Cards help and declining it left the queue and writes empty. Voice calls require acceptance even where the existing typed benchmark uses direct routing. |
| #16 | A single clear “do saal”, “दो साल” or “two years” FD question without a number score reached the cited offline template. Bare “do” and alternatives such as “do ya teen saal” asked for clarification. A low number score retained the readback through an empty final. Declining it cleared the pending value. |
| M3, M5 | Loud frames during verification and confirmation did not start capture. Spoken assent could not verify or confirm. Only a separate keypad confirmation created a write. Replaying the old cursor left one write. |
| #31–33 | [Banking checks](../../tests/test_banking.py) rechecked scoped card endings, cancellation, stale confirmations and strict transaction amounts, directions, dates and account scope. The first suppression rule also rejected a grouped rupee amount. The corrected gate preserved the ₹5,000 filter in both languages. |

## Reproduction and limits

Use a local PostgreSQL database with permission to create disposable schemas. The final focused run passed 60 tests. Ruff lint and formatting passed. The broader local pre-check passed 379 tests before the final consent matcher refactor and two additional replay cases.

```sh
export DATABASE_URL=postgresql:///postgres
uv run --frozen pytest -q tests/test_recovery.py tests/test_recognition_retry.py tests/test_readback.py tests/test_legacy_languages.py --tb=short
uv run --frozen pytest -q tests/test_caller.py tests/test_banking.py tests/test_organiser_cases.py tests/test_control.py tests/test_evidence.py tests/test_accessibility.py tests/test_regional_control.py tests/test_transfer_guard.py --tb=short
```

The [stream harness](../../tests/test_recovery.py) uses synthetic loud and silent PCM frames, scripted partial and final hypotheses, local fake synthesis and mocked writer responses. It exercises endpointing and dialogue after recognition. It cannot establish whether a laptop or Bluetooth microphone captured the original speech, whether real recognition drops short words, or how a provider transcribes accents, noise, digits or code-switching. The post-recognition filter cannot suppress unsolicited audio before recognition. The keypad path pauses capture. Hindi and Hinglish can have identical transcripts, so mixed-script banking nouns alone do not establish a language switch. Retest those cases on a real microphone before claiming voice closure. No WER, latency or listening-quality measurement is claimed.
