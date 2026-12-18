# D6 · One SIMULATED call

[Open the redacted JSON](d6-audit-trail.json). Event positions below start at 1. Times are UTC.

| Events | What happened |
|---|---|
| 1–7 | Control denied the balance request before any bank call. The keypad verifier then returned `VERIFIED`. |
| 8–19 | The first authorised read returned `CHOOSE_ACCOUNT`. The caller selected the first account. The second read returned `OK` before the assistant gave the balance. The final outcome uses the generic label “general enquiry”. |
| 20–22 | A public fixed-deposit question produced a KB version and an answer with no bank call. The live view returned one citation. The audit omits the question, answer and citation text. |
| 23–29 | The caller requested Cards. Delivery used reference R1 and the SIMULATED queue returned receipt R2. The call ended. A receipt establishes delivery only. |

Captured locally at `094243f` using [LocalCall](../../control/local.py), a freshly seeded synthetic bank, fake speech mode and the [live product writer](../../app/live.py) over an existing local index. Typed events bypassed audio. Two Luna requests settled at USD 0.0018221 combined under a USD 0.01 cap. No speech or indexing charges.

The [exporter](../../scripts/queue_demo.py) labels the call D6 and the [console timeline](../../app/console.py) aliases references. No customer ID, account, amount, verification digits, proof or transcript appears in the export.
