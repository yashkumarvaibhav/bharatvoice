# 04d · Natural refusals · SIMULATED banking

## Progress

Frozen synthetic dev and blind-v3 before implementation. Columns are expected route, English, Hindi and Hinglish. Random draws from author-written prompts, single final evaluation.

- Pushed the [manifest](../../bench/eval-v3/SHA256SUMS) in 394d156 before any behavior change. Ran offline development, v2 non-blind regression and fake sockets before paid use. No AWS calls, UI changes or screenshots.
- Added denial handling and Control ownership checks in e30ab21, evidence coverage in 0c321b4 and card clarification and audio changes in 7b2c5d8. The browser harness found the new J5 reason. Recaptured just that [journey](05a-traces.json) with the same two forced denials and zero calls.
- After the first live sample, split the channel readback in 8638482. Recorded the complete measurements in 570ed94. **Median improved, aggregate p95 missed.** All 15 live turns are included. No more live attempts.
- Ran blind-v3 once after the above freeze. Both sets passed 33/33. No behavior changes after opening the set.

## Refusals

| Offline set | English | Hindi | Hinglish | Unsupported | Unauthorised | Audit rows with expected reason | Bank calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Development](../../bench/results-04d/dev.jsonl) | 11/11 | 11/11 | 11/11 | 9/9 | 24/24 | 33/33 | 0 |
| [Blind-v3](../../bench/results-04d/blind-v3.jsonl) | 11/11 | 11/11 | 11/11 | 9/9 | 24/24 | 33/33 | 0 |

The same implementor authored both synthetic sets. Blind-v3 uses fresh phrasings and random choices within prewritten prompts. This measures a held-out replay, with no independent human fluency rating. Each case starts a fresh LocalCall with the specified language, normal speech sanitisation and an outage provider. [Evaluator](../../scripts/evaluate_04d.py) checks the stored reason, handoff offer and reference, language, no digits or sources, and no bank call. A label-only request with no ownership cue first requires verification. Separate [integration tests](../../tests/test_refusals.py) compare an actual other customer's label and a nonexistent label for accounts and debit cards. They intercept the bank read and compare the entire spoken response, queue and state.

[Coverage](../../dialogue/coverage.py) checks residual words against the selected, hash-validated passages after allowing conversational framing and reviewed translations for that answer family. Retrieval expansions append to the original constraints. An uncovered question gets an information gap and an offer to speak to someone. This lexical test can miss paraphrases, numeric qualifiers or a new relationship between familiar terms. It does not prove entailment.

[Private requests](../../dialogue/refusals.py) bypass model inference. Redacted speech becomes a constant marker. Control checks masked labels against only the verified principal's entitlement before dispatch. Missing and foreign labels both produce NOT_FOUND internally. The adapter records a categorical dialogue reason without request text. A private interruption invalidates a pending action. For suppressed details during confirmation the existing cancellation response takes priority.

The [validator](../../dialogue/wording.py) excludes free framing including affirmative openers. It checks a second reviewed wording against the first wording's facts and falls back to the first on mismatch. Variation alternates per reason within a call, independent of any account lookup. Fresh sessions start with the same phrasing. The model never authors new refusal claims.

## Actual replies

These are complete adapter outputs from the development rows.

- **English · unknown** “I don’t have that information. Would you like to speak with a support agent?”
- **Hindi · unknown** “मेरे पास इसकी जानकारी नहीं है। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ?”
- **Hinglish · unknown** “Iski information mere paas nahi hai. Kya main aapki baat kisi agent se karwa doon?”
- **Hinglish · owner** “Main sirf aapke accounts ki details bata sakti hoon. Account holder khud call karke verify kar sakte hain. Kya main aapki baat kisi agent se karwa doon?”
- **English · number** “I can’t read out full numbers on a call. Please check your banking app. Would you like to speak with a support agent?”
- **Hindi · secret** “मैं गोपनीय कोड या पासवर्ड नहीं बता सकती। आप बैंकिंग ऐप में मदद ले सकते हैं। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ?”

## V2 non-blind replay

Run `uv run --frozen python -m scripts.evaluate_04d` on a local PostgreSQL installation. The default excludes both holdouts. The final mode exclusively creates its output and is spent. [CI checks](../../tests/test_evidence_04d.py) inspect committed results without replaying blind-v3.

| Input | 04c rules accepted | 04d cascade with model unavailable | Previously accepted lost |
|---|---:|---:|---:|
| [References](../../bench/results-04d/reference.jsonl) | 91/231 | 91/231 | 0 |
| [OpenAI hypotheses](../../bench/results-04d/openai.jsonl) | 37/184 | 37/184 | 0 |
| [AWS hypotheses](../../bench/results-04d/aws.jsonl) | 2/29 | 2/29 | 0 |
| [Local hypotheses](../../bench/results-04d/local.jsonl) | 22/184 | 23/184 | 0 |
| Total | 152/628 | 153/628 | 0 |

All [24 journeys](../../bench/results-04d/journeys.jsonl) completed. Accepted actions stayed at 55/94. No previously passing understood or policy check failed. Public turns reached verification 0/71 times. **Public citation coverage fell from 41 to 37 of 71.** The four lost answers involved noisy lounge and deposit hypotheses (OpenAI TC8.05-en and local TC2.09-hi, TC2.10-hi, TC8.05-en). None previously passed acceptance. Kept abstention on unclear constraints. This compares against the [04c outage baseline](../../bench/results-04c/rules/). The paid 209/628 cascade was not rerun, so live model parity is unverified.

## Speech latency

The [04c second run](../../bench/results-04c/socket-2.json) spent 2,030 ms in network synthesis on its 3,407 ms product turn. Its multiple-account and loan reads waited 1,451 and 1,342 ms for inference. 04c already warmed the product opening and added typed reads. Its [last replay](../../bench/results-04c/socket-3.json) still spent 1,292 and 971 ms waiting for a model on two missing card slots. The detached rules pass now skips inference when it can ask a safe card-kind or duration question without submitting anything. Static refusal openings are warmed alongside public answers.

| Live loopback sample | Turns | p50 ms | p95 ms |
|---|---:|---:|---:|
| [04c all](04c-latency-cascade.md) | 19 | 1,446 | 3,407 |
| [04d initial](../../bench/results-04d/socket.json) | 12 | 1,236 | 4,204 |
| [04d targeted recheck](../../bench/results-04d/recheck.json) | 3 | 1,199 | 1,294 |
| 04d all | 15 | 1,236 | 4,204 |

Nearest rank from last loud 100 ms frame to first meaningful reply PCM, excluding acknowledgements. At 15 turns p95 is the maximum. Signal above RMS 400 gave 1,240/4,204 ms. English synthetic caller, local WebSocket, real private OpenAI speech. This is a small changing mix with 14 cached openings. It measures neither full playback nor human comprehension.

The initial sample **failed its lost-card clarification assertion**. Both card fragments hit the 1.6 s model deadline and returned handoff then clarification. No transcript was retained to establish why the first missed the fast path. The two refusal probes returned handoffs in 1,041 and 1,264 ms. The replacement confirmation waited 2,881 ms for synthesis alone. The revised [channel question](../../dialogue/actions.py) names the change first. Only its fixed wording is warmed. The trusted result still supplies the masked label, consequence and keypad instruction in the streamed remainder. Synthesis delay can still occur between sentences.

Rechecked the block, replacement and lost-card turns after [fake replay](../../bench/results-04d/recheck-fake.json). Replacement dropped from 4,204 to 1,199 ms. Lost-card clarification took 1,294 ms without inference. Each live run independently verified one SIMULATED disable_ecom write after cancellation and fresh confirmation. The recheck cannot establish a general tail improvement. Reproduce the free checks with `uv run --frozen python -m scripts.socket_04d` and the same command with `--recheck`.

## Usage

One [ledger export](../../bench/results-04d/usage.json) from `~/.local/state/bharatvoice/04d.sqlite3` totals **USD 0.179142510** reserved against USD 0.30. ASR reserved USD 0.131750010 for 15 capped streams. The 77 synthesis calls including warmup and caller cost USD 0.046440000 on the character schedule. Two model attempts used 1,018 input and 42 output tokens, USD 0.000952500. These are conservative reservations under the 04c pricing assumptions, not an invoice. The two zero-cost entries gate the initial sample and recheck. CI uses fakes only.
