# 12a · Reply language for mixed-script speech

## Progress

Fix 1 in `c326a2a` removes the banking-noun list and extra command cues.
At `3b22b58`, 68 organiser Hindi turns changed from each of the English and Hindi
starts. Both counts are now zero. The public source manifest updates only the
digest of dialogue/evidence.py (`957a4480` to `1505853d`). Prompt and answer
hashes are unchanged.

## Rule

Session handles explicit switches first. All five sites use
[turn_language](../../dialogue/evidence.py). When Hinglish is active, a turn with
both Devanagari and Latin letters keeps Roman Hinglish, even without a question cue.
Otherwise the rule is identical to `061c0f1`. The two Session sites and two ordinary
Conversation sites check Hindi cues, Roman Hindi, then English cues, keeping the
current language if none match. The fifth site passes `lost_credit=True` to preserve
the old Hindi shortcut for any `[अ-ह]` match on a SIMULATED lost-credit-card transfer.
[Journey tests](../../tests/test_journeys.py) check the Hindi and Roman Hinglish notices
and Cards handoff.

## Gnani fixtures

[Tests](../../tests/test_evidence.py) run each synthetic transcript independently from each column's
starting language. Rows 07 and 20 use Session. The detector is checked separately from switch handling.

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
| 15 | मेरे savings account का balance बताओ। | en | hi | hinglish |
| 16 | Debit card ending zero four two seven code temporarily block करो। | en | hi | hinglish |
| 17 | अ नहीं, permanent block मत करना। | en | hi | hinglish |
| 18 | दो साल की FD का rate क्या है? | hi | hi | hinglish |
| 19 | मेरी next EMI कब due है? | hi | hi | hinglish |
| 20 | अब English में continue करते हैं। | en | en | en |

The English and Hindi columns show the original results. Tests compare both paths
against a frozen private copy of the old rule, including its Roman Hindi pattern.
Lines 11 and 12 keep the selected language because neither has a legacy question cue.

## Offline regression

Compared each caller string independently with the function from
`git show 061c0f1:dialogue/evidence.py` and separately with the old Conversation
shortcut applied first. Checked the frozen test copy against both baselines.
The en and hi columns count differences across both paths. Each Hinglish column
counts changes for that path alone.

| Set | Turns | Mixed | en | hi | Hinglish standard | Hinglish lost-credit |
|---|---:|---:|---:|---:|---:|---:|
| Organiser Test Cases including appendix | 184 | 89 | 0 | 0 | 80 | 89 |
| Fresh 180 | 180 | 0 | 0 | 0 | 0 | 0 |
| V5 validation | 90 | 0 | 0 | 0 | 0 | 0 |
| Conversation validation | 78 | 0 | 0 | 0 | 0 | 0 |
| Total | 532 | 89 | 0 | 0 | 80 | 89 |

Every changed label was asserted to contain both `[अ-ह]` and `[A-Za-z]` in the input
and to end in Hinglish. Nine mixed turns already kept Hinglish under the standard
rule. The old shortcut forced all 89 to Hindi. The shortcut column exercises the
rule on every input, so the two columns overlap and do not count actual transfers.

The [organiser fixture](../../tests/fixtures/test_cases.jsonl) uses the exact caller text
checked against Test Cases.docx by [test_caller_turns](../../tests/test_cases.py).
The requested fresh file was absent under data/organiser. Used the workspace copy
`../logs/eval-v5/fresh-180.jsonl` (SHA-256 prefix `7be45194` matches the tracker).
Read the question field there and in `../logs/eval-v5/val/val-90.jsonl`, and every
turn's say field across 30 conversations in `../logs/eval-conv/val/conv-val.jsonl`.
Excluded model results. Counts are per set, so overlapping questions count in each set.

## Limits

Spoken Hinglish transcribed as a mixed-script Hindi question from an English or Hindi
start gets a Hindi reply. Choose Hinglish or ask for it to get Hinglish replies.
This replay measures language labels only. It does not measure speech recognition,
audio quality or end-to-end answer accuracy.
