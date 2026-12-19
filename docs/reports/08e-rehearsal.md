# 08e · AU Voice Assist video kit

## Progress

Prepared the [script](../video/SCRIPT.md), [recording guide](../video/RECORDING-GUIDE.md)
and [local editor](../../README.md#walkthrough-edit) from `c0bae7f`.
All four typed journeys passed on the original wording. No replacements.
The owner’s voice capture and final edit are pending. This is partial D2 coverage.

## Typed product rehearsal · 19 December 2026

Local disposable PostgreSQL with the first synthetic seed entry, the local
compact KB index, `app.live.product_writer`, cascade enabled, `LocalCall.step`
and `Control`. Fresh call per letter, same call across both B turns.
Verification used the in-memory seed through the verify event. Only C received
a separate confirm event. Bank and verification are SIMULATED. The four
writer attempts returned Luna success and checked grounding. No speech,
hosted demo, Gnani or AWS. These are typed replies, not predictions of ASR
or exact spoken wording. Benchmark claims in the script use [D5](../EVALUATION.md).

### A · PASS · public source, no keypad

**Caller** — What is the minimum tenure for a fixed deposit?

**Answer** — Flexible tenure from 7 days to 10 years.

Source returned by the product was `casa-p948`, CASA+TD KB.docx, AU Term
Deposits → 1. Fixed Deposit (FD) → Key Features. No page or effective date supplied.

### B · PASS · verified choice preserved across languages

**Caller** — मेरे बचत खाते में कितना पैसा है?

**Verify** — आपके खाते का बैलेंस के लिए पहले पहचान की पुष्टि कर लूँ। कृपया सुरक्षित कीपैड पर अपना कोड डालें।

**After keypad** — कौन से अंतिम अंक, 0001, 0002?

**Caller** — The first one. Can we switch to English?

**Read** — Account ending 0001 has ₹9,46,213.

### C · PASS · temporary block after separate confirmation

**Caller** — Please temporarily block my debit card.

**Verify** — Sure, to help with your debit card change, I need to verify you first. Please enter your code on the secure keypad.

**After keypad** — Shall I temporarily block your debit card ending in 3257? Payments and ATM withdrawals will stop. Please confirm on the keypad.

**After Confirm · applied** — Debit card 3257 now has a temporary block.

### D · PASS · TC3, a read with no payment

TC3 scored 20/20 in the [organiser test](../EVALUATION.md#organiser-test-cases).
The next instalment gives a short, checkable read after the card change.

**Caller** — How much is my next loan EMI?

**Verify** — Sure, to help with your EMI, I need to verify you first. Please enter your code on the secure keypad.

**Read** — Your EMI of ₹9,164 is scheduled for 9 September 2027.

## OpenAI budget

The local ledger used a USD 0.02 ceiling. An additional check summed original
reservations without releasing headroom after settlement. Values below were
transcribed from the pre-restart SQLite query and reservation counter. The
restart cleared the temporary files. No paid calls followed the restart.

| Ticket | Input tokens | Output tokens | Receipt USD | Reserved USD |
|---|---:|---:|---:|---:|
| A | 6976 | 48 | 0.000895925 | 0.004443125 |
| B | 6634 | 33 | 0.000845675 | 0.004495750 |
| C | 6392 | 29 | 0.000813425 | 0.004495875 |
| D | 6358 | 55 | 0.000822175 | 0.004485375 |
| Total | 26360 | 165 | 0.003377200 | 0.017920125 |

## Synthetic pipeline check

Generated a 20 s MKV using FFmpeg testsrc2 at 1280×720, 30 fps and a
330 Hz sine. Cut list in order, with seconds relative to the raw MKV.

- Raw 1–8, slide 1 for 5 s with raw audio starting at 8, raw 13–19,
  then slide 5 for 2 s with silence.
- Handwritten UTF-8 SRT at 1–4 and 8–11 s. The first pass overlapped the
  disclosure. Moving the title cue with `{\an6}` kept the disclosure visible.
- LibreOffice → PDF → PNG, fades, captions and FFmpeg loudnorm ran locally.
  Output integrated loudness reported −16.0 LUFS on this synthetic mix.
  ffprobe verified 600 H.264 frames at 1920×1080, 30 fps, AAC 48 kHz,
  both streams 20.000 s.

[Frame at 9 s](08e-pipeline.jpg) · [Contact sheet at 2, 9, 15 and 19 s](08e-sheet.jpg)
