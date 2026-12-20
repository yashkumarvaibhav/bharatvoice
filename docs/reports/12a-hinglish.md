# 12a · Reply language for mixed-script speech

## Progress

Implemented the shared rule in [turn_language](../../dialogue/evidence.py) at `2ba4181`.
Both Session sites and two Conversation sites already used it. The fifth site,
the SIMULATED lost-credit-card transfer, now calls it without overriding Devanagari.
[Journey coverage](../../tests/test_journeys.py) checks the Roman Hinglish notice and Cards handoff.

In `4b18954` the extra command cues were limited to mixed turns. The initial suite
caught two source freezes. Updated only the evidence.py digest in the public manifest
(`9fcd7c4e` → `957a4480`) and removed only the digest of the deleted `[अ-ह]`
shortcut pattern from the legacy Conversation list. The same pattern remains checked
in evidence.py. All rendered prompt and answer hashes and assertions are unchanged.
The two guards and 63 language cases passed together locally.

## Rule

Session handles explicit switches first. Without a recognised question or command cue,
keep the current language. For a recognised Devanagari turn with no Latin words, use Hindi.
With both scripts, keep Hinglish if selected. Otherwise Roman Hindi or any Latin word
outside the case-insensitive banking list selects Hinglish. Banking terms alone select Hindi.
Latin-only turns retain the original Roman Hindi, English question, then current-language order.
Hinglish rendering stays Roman. No templates, prompts, retrieval, provider or bank decisions changed.

## Gnani fixtures

[Tests](../../tests/test_evidence.py) run each synthetic transcript independently from each column's
starting language. Rows 07 and 20 use Session. Row 07 also checks that the detector alone keeps the start.

| Line | Transcript | en | hi | hinglish |
|---|---|---|---|---|
| 01 | How much is left in my savings account? | en | en | en |
| 02 | Tell me the balance in my savings account. | en | en | en |
| 03 | Temporarily block my debit card ending zero four two seven. | en | hi | hinglish |
| 04 | I meant the other card. | en | hi | hinglish |
| 05 | What is the rate for a three year fixed deposit? | en | en | en |
| 06 | When is my next EMI due? | en | en | en |
| 07 | Can we switch to Hindi? | hi | hi | hi |
| 08 | मेरे बचत खाते में कितना पैसा है? | hi | hi | hi |
| 09 | दूसरे खाते का balance बताइए। | hi | hi | hinglish |
| 10 | मेरा debit card खो गया है। | hi | hi | hinglish |
| 11 | शून्य चार दो सात वाला कार्ड कुछ समय के लिए ब्लॉक कर दीजिए। | en | hi | hinglish |
| 12 | अ नहीं, मेरा मतलब पहले खाते से था। | en | hi | hinglish |
| 13 | तीन साल की सावधि जमा पर कितना ब्याज मिलेगा? | hi | hi | hi |
| 14 | अगली किस्त कब देनी है? | hi | hi | hi |
| 15 | मेरे savings account का balance बताओ। | hi | hi | hinglish |
| 16 | Debit card ending zero four two seven code temporarily block करो। | hinglish | hinglish | hinglish |
| 17 | अ नहीं, permanent block मत करना। | hinglish | hinglish | hinglish |
| 18 | दो साल की FD का rate क्या है? | hi | hi | hinglish |
| 19 | मेरी next EMI कब due है? | hinglish | hinglish | hinglish |
| 20 | अब English में continue करते हैं। | en | en | en |

Line 11 is an imperative in meaning. As requested in the fixture, the existing pure-script
detector treats कर दीजिए without another cue as a continuation, as it does for the correction
in 12. Mixed-script commands recognise दीजिए and कीजिए as well as block and freeze.
This is a finite cue list. For example, 15 includes बताओ and 17 includes करना.
Line 20 switches to English but the existing Session returns an English clarification
because the remaining words do not match its standalone switch acknowledgement pattern.

## Offline regression

Compared the function loaded from `git show 061c0f1:dialogue/evidence.py` with `4b18954`
on each caller string independently. Each cell counts changed labels from that start.
The last column counts distinct changed rows within each set. An assertion required
both a Devanagari letter and an ASCII letter on every changed row.

| Set | Turns | Mixed | en | hi | hinglish | Changed rows |
|---|---:|---:|---:|---:|---:|---:|
| Organiser Test Cases including appendix | 184 | 89 | 68 | 68 | 80 | 85 |
| Fresh 180 | 180 | 0 | 0 | 0 | 0 | 0 |
| V5 validation | 90 | 0 | 0 | 0 | 0 | 0 |
| Conversation validation | 78 | 0 | 0 | 0 | 0 | 0 |

The [organiser fixture](../../tests/fixtures/test_cases.jsonl) uses the exact caller text
checked against Test Cases.docx by [test_caller_turns](../../tests/test_cases.py).
The requested fresh file was absent under data/organiser. Used the workspace copy
`../logs/eval-v5/fresh-180.jsonl` (SHA-256 prefix `7be45194` matches the tracker).
Read the question field there and in `../logs/eval-v5/val/val-90.jsonl`, and every
turn's say field across 30 conversations in `../logs/eval-conv/val/conv-val.jsonl`.
Excluded model results. Counts are per set, so overlapping questions count in each set.

### All changes by organiser fixture ID

All new labels are Hinglish. The following groups account for all 216 changed labels
out of 1,596 comparisons. IDs include the original fixture language suffix.

**All three starts previously gave hi (63 rows)**

- TC1.04-hi, TC1.05-hi, TC1.06-hi, TC1.07-hi, TC1.08-hi, TC1.09-hi, TC1.10-hi
- TC2.01-hi, TC2.02-hi, TC2.03-hi, TC2.04-hi, TC2.06-hi, TC2.08-hi, TC2.09-hi
- TC2.10-hi, TC3.01-hi, TC3.02-hi, TC3.03-hi, TC3.07-hi, TC3.08-hi, TC3.09-hi
- TC3.10-hi, TC4.04-hi, TC4.06-hi, TC4.07-hi, TC4.08-hi, TC4.09-hi, TC4.10-hi
- TC4.11-hi, TC4.12-hi, TC5.01-hi, TC5.02-hi, TC5.03-hi, TC5.05-hi, TC5.06-hi
- TC5.07-hi, TC5.08-hi, TC5.09-hi, TC6.01-hi, TC6.02-hi, TC6.07-hi, TC6.08-hi
- TC6.10-hi, TC6.11-hi, TC7.01-hi, TC7.03-hi, TC7.04-hi, TC7.05-hi, TC7.06-hi
- TC8.01-hi, TC8.02-hi, TC8.03-hi, TC8.04-hi, TC8.05-hi, TC8.06-hi, TC8.07-hi
- TC8.08-hi, MTB.01-hi, MTC.01-hi, MTC.02-hi, MTD.01-hi, MTE.03-hi, MTG.01-hi

**Only the Hinglish start changed from hi (17 rows)**

- TC1.01-hi, TC1.02-hi, TC1.03-hi, TC2.05-hi, TC2.07-hi, TC3.04-hi, TC3.05-hi
- TC3.06-hi, TC4.01-hi, TC4.05-hi, TC6.04-hi, TC6.05-hi, TC6.06-hi, TC6.09-hi
- TC7.02-hi, MTA.01-hi, MTA.02-hi

**The en and hi starts previously kept their respective languages (5 rows)**

- TC4.02-hi, TC5.04-hi, TC5.10-hi, TC7.07-hi, MTE.01-hi

## Limits

A Hindi caller using only English banking nouns gets Hindi unless Hinglish is already active.
A caller intending Hinglish can therefore get Hindi after a language change. Conversely,
words such as “available” can move a Hindi question to Hinglish. The 85 changed organiser
rows all carry Hindi source labels. These counts measure routing changes, not correctness.
This replay covers typed text and the supplied transcripts only. It does not measure speech
recognition, audio quality or end-to-end answer accuracy.
