# 07i · SIMULATED answer correctness

## Progress

Based on d0b0b66. The original synthetic check reproduced 5/8. Stage i passed 61 binding tests and 9 operation tests. The comparison cases reached the speech callback. Hindi replacement remained open for stage ii.

Stage ii passed 176 tests in test_binding, test_binding_switches, test_operations and test_rate_table. The original 8 probes and 8 reviewer checks passed. The boundary harness reproduced 6,879 checks. Endpoint contrasts now cite the nearest term without quoting its inapplicable price.

Stage iii passed 64 focused speech, calculation, conflict and paired tests after preserving corroborating zero-balance evidence. No fixture changed. Arithmetic uses published per-item units, compatible periods, taxes and currencies. Eligibility checks cover explicit thresholds only. Other conditions remain extractive. A difference between more than two prices denotes the highest minus lowest and is labelled accordingly.

Stage iv passed 94 pgvector, agenda, transfer, reference, control, conversation and interruption checks on the existing local pgvector socket. The system PostgreSQL lacked the vector extension (807 other tests passed). Baseline and current offline replays of 308 turns agreed on kind and team. Different row receipts reflect the out-of-range term and a three-way shared tariff. The two pilot singles have no recorded proposals. Earlier CI failed import ordering, corrected in stage iii.

Stage v passed 63 app, coverage, streaming, comparison, cache and recovery checks. The live cascade uses compact Luna low and compact Ember with a shared 6.8 s deadline. Direct human and mandatory safety routes stay in Control. At 07i, mixed replies with a private read used local stock speech on the OpenAI path. [12b](12b-voices.md) updates local synthesis. The chosen queue receives the entire redacted summary. Each item's specialist is recorded separately. Offline replay retained all citation sets and bank operations. An additional mixed response remains classified as a read while also asking about a failed part.

Stage vi passed 859 Python tests, 7 browser voice tests and 11 SIMULATED integration scenarios. Regression expansion covers all eight published families in three languages and unknown comparison modifiers. Extending the quote checker exposed a Hinglish term increment being read as an absolute term. Correcting the duration parser restored both affected known-good cases without changes to any historical fixture. The final [binding](../../bench/results-07i/binding.json), [boundary](../../bench/results-07i/edges.json) and [paired replay](../../bench/results-07i/replay.json) receipts are committed. No paid request preceded this gate.

Further offline review found false agenda omissions when a brand contains a conjunction or a single sourced answer covers multiple requested attributes. Each failure now follows its own caller span across verification. When every applicable location has identical published terms, the checker keeps the location labels and can resolve a residency change. The revised replay reports no unplanned parts. One additional Ember answer replaces an unnecessary clarification. No supplied fixture was relabelled.

## Verification on the final code

The revised local suite passed 862 Python and 7 JavaScript tests. Ruff passed. The browser integration covers 11 SIMULATED scenarios. The socket rehearsal uses fake speech. The [live-path tests](../../tests/test_live_correctness.py) open the real app adapter against an isolated bank and inspect mocked wire requests. The [comparison tests](../../tests/test_operations.py) inspect both the callback and the checked reply. The supplied probes passed 8/8, with fresh phrasing, reversed orders and missing proposals covered separately. The independent reviewer script found 0/8 needing review. The paired fixture run recorded 0/147 false rejections and 72/72 corruptions caught. Boundary checks include 1,935 repairs. No historical labels were edited.

### Validation replay and limitations

Only the specified 07h recordings and summaries were used. The [replay](../../scripts/benchmark/correctness_replay.py) reconstructs requests and keypad event names from each recording, substitutes the recorded proposals, and runs the SIMULATED controller. The original privacy suppression stays in force. There are 97 call runs across 17 cells, including one repeated pilot on d0b0b66. These are repeated scripts. The two pilot singles without proposals were excluded. The older agenda runner uses out-of-scope recordings, so the same agenda invariant runs here on the allowed inputs.

| Check | Result | Interpretation |
|---|---|---|
| Evidence | 92/92 | All cited sources present on sourced turns with a recorded compact evidence list. 111 turns had lists. |
| Conditions | 253/268 | At least one public condition extracted. Some questions need none. |
| Financial binding | 233/233 | Rows compatible with the parsed dimensions and present in speech. |
| Comparison | 15/15 | Explicitly scoped member receipts present. No explicit conclusion requests in that subset. |
| Calculations | 33/33 | Computed conclusions present in final text. Winner, tie, quantity and delta requests are also checked by the synthetic suite. |
| Requested facts | 232/333 | Answered part snapshots on planner turns. Includes requests waiting for proof, clarification or transfer in the denominator. |
| Transfer | 27/27 | Receipts for attempted transfers. 9 Accounts & Deposits, 8 Investments & Insurance, 5 Cards and 5 Loans. All topics are sent to the chosen team, with each original specialist retained. |
| Control | 25 verification prompts, 5 confirmations | No premature read and no write. The recorded confirmations were cancelled. |
| Agenda | 308/308 accounted, 235 complete | Complete means every part was answered or transferred on that snapshot. No unplanned parts. |
| Closure | 97/97 | Structural R7 and no receipt before a later scripted turn. No additional reference labels were read. |
| Parent comparison | 308/308 citation sets and bank operations identical | 306/308 kind and team pairs identical. One mixed clarification changed to a verified read with a follow-up prompt and one ambiguous balance became an answer. No verified read disappeared. |

All counts above are mechanical. The controller ran offline with no paid provider. Evidence coverage uses recorded retrieval, not a new search. The orchestrator still grades semantic correctness, requested facts, true transfer recall and destination accuracy. These checks cannot establish the D-060 target or generalization to sealed calls.

There were 49 failed part snapshots. Five were explicit cancellations. Of the 44 processing failures, 22 had no proposal on the tape and 20 were from five privacy-suppressed mixed turns, including subsequent verification snapshots. Two usable recordings failed checking, one with invalid row IDs and one with an unsupported quote. Those failures asked for clarification. Twenty clarification snapshots represented outstanding team choices and one followed a missing proposal. The diagnosis is aggregate only. No private inputs or proposed sentences are published.

### Reproduction

Use Python 3.12 and the frozen environment. Supply `DATABASE_URL` for local pgvector tests and `BV_KB_DSN` for an indexed, approved public KB. The validation fixtures outside the checkout are private. The baseline option takes private JSONL of paired recording coordinates and turn views captured on d0b0b66. Omit it to run all current checks without the before/after counters.

```sh
export CI=true
make test
npm test
uv run --frozen python -m scripts.integration
uv run --frozen python -m scripts.live_check
uv run --frozen python -m scripts.benchmark.rate_edges
uv run --frozen python -m scripts.benchmark.correctness_replay
uv run --frozen python -m scripts.benchmark.correctness_smoke
.venv/bin/python -B ../logs/eval-checks/07h-synthetic-probes.py
.venv/bin/python -B ../logs/eval-checks/reviewer-false-acceptance.py
```

### Decisions and deviations

- Kept the existing frame projection for historical fixtures and retrieval. Ordered operations drive current row binding. Normalization and references cover a finite vocabulary. Ambiguous comparisons can still require a question. Equal location prices are rendered with each applicable location explicitly named.
- The dated publication wins on mapped financial fields. Corroborating evidence can keep its citation. Eligibility is limited to explicitly published criteria. Unknown formulas, mixed tax bases, accrual and personal advice stay unsupported. Where tax amounts are unspecified, totals state the applicable tax qualifier.
- Real query embeddings are confined to recovery. The first pass uses the indexed centroid. Production recovery uses the shared reservation ledger and remaining deadline. The pilot disables embeddings and Meta to enforce the narrower authorization. Only mocks cover provider failover and vector recovery. No AWS, new deployment, live audio, external grading or model search.
- No UI change or screenshots. Existing unrelated untracked files were left alone. Two early CI pushes failed import ordering, corrected before the full gates.

## Final offline gate and bounded smoke

CI [49768796798](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49768796798) exposed a Docker packaging gap during the simulated verification journey. The image omitted the rate table used to recognize compound names. The runtime now includes the pinned JSON and checks its digest during the TLS rehearsal. The [offline gate](../../bench/results-07i/gates.json) passed again on a910d85, including [CI 49769521605](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49769521605), before any paid request. Repeating the replay after the packaging change produced identical counts in every cell.

The [pilot](../../bench/results-07i/smoke.json) used the four validation turns in the d0b0b66 pilot, the approved local index, the real app cascade and a disposable SIMULATED bank. The [runner](../../scripts/benchmark/correctness_smoke.py) has a one-use private ledger. It caps combined reservations at USD 0.10, checks the initial estimate with 30% headroom and stops on missing receipts or failure. There were four successful OpenAI GPT-6 Luna low receipts, no failed request, retry, fallback, embedding or speech call. Every checked opening matched the final text and every turn matched the recorded citation set.

- Input 21,914 tokens, output 693, cached reads 0, writes 21,902. The four receipts and ledger agree at USD 0.00308545 including cache writes. Remaining allowance USD 0.09691455. No dashboard reconciliation.
- Text p50 2,568 ms and p95 4,361 ms by the repository percentile convention. Cold first turn 4,361 ms including 1,045 ms retrieval. Four turns are insufficient for a production latency estimate.
- The [07h cost assumptions](../../scripts/benchmark/compare_writers.py) project ₹1.85 per connected minute at 2.5 writer turns per minute and ₹92.33/USD. This is below the ₹2 target for this sample. Voice, carrier and review costs are assumptions. The sample measured neither connected audio nor production billing.

The line below identifies the code that passed CI and ran the paid pilot. The delivery commit adds only evidence and documentation. Its exact SHA and CI run are reported separately.

07i DONE a910d85cbd0183b90bb58f9c548077ebf0db4b18 CI 49769521605
