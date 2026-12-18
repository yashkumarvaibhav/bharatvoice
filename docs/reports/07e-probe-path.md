# D-075 · SIMULATED public answers

## Progress

Branched from e81538a. Regenerated the pinned publication. Seven domestic Ivy and fourteen NRE/NRO Savings rate rows now retain the variant used for the corresponding balance rows. Removed the selector's variant bypass. All 97 rate table tests passed locally.

The integrated writer at `bd19b71` uses the [D-075 architecture](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/docs/ARCHITECTURE.md#historical-d-075-writer). The probe uses `status`, `claims[].say`, `quote`, `passage_id` and `clarify`. It has no slot or personal-action output fields. The implementation preserves this contract and derives slots from the proposed question, source rows and caller conditions. Personal and action parts come from the redacted caller. The SIMULATED control service retains authorisation, proof expiry and bound keypad confirmation. No extra router completion, template readback, conflict screen or completeness gate runs on the live product path.

The first implementation failed the historical integration trace comparison because it changed an offline event label. Restoring the legacy offline label preserved the trace. Locally, `DATABASE_URL=postgresql:///postgres uv run --frozen python -m scripts.integration` passed all eleven journeys. Tests use fake HTTP streams and synthetic keypad events. The pinned prompt test hashes the owner's probe prompt and separately compares every KB line including its embedded newline.

## Validation protocol

One pass of `uv run --frozen python -m scripts.benchmark.probe_validation` on the three specified validation inputs, using the existing rubric recorder, assertions and aggregate. The driver keeps private transcripts and a separate integer ledger under the local state directory. Only aggregate outputs belong in git. The replay deadline is 25 seconds per writer round to accommodate provider latency. Sol is preferred while a full cold request can be reserved. Ember is the fallback. Missing receipts remain reserved. No AWS, deployment, sealed data or independent grading.

R3 and R6 still require immediate acknowledgement for some scripted transfers. D-075 requires acceptance. These are the original rubric results with no overrides. Singles have no separate team-label file. R4 therefore measures conversation expectations only. Latency is nearest-rank elapsed text time including control and keypad events. Writer-turn time includes checks and any correction. Duplicate counts are repeated sentences within a reply after trimming and case folding. The closure metric counts calls with an acknowledged turn before the adapter recorded acceptance.

## Results

[Aggregate output](../../bench/results-07e/validation.json) from `bd19b712ef76ba7c0bf5bf165fc54ce2ed7fdda4`. [CI 49683855032](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49683855032) passed 548 tests and the browser, live and demo jobs. The reporting commit changes documentation and aggregate evidence only.

| Input | Turns | R3 | R4 | R5 | R6 | Table or senior mismatches / retry rounds / dropped claims | Text p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| conv-val | 78 | 3/18 | 16/23 | 28/30 | 6/23 | 0 / 0 / 0 | 54.29 / 4,550.59 |
| val-90 | 90 | 15/15 | — | 90/90 | — | 14 / 11 / 12 | 3,876.13 / 11,669.18 |
| hard-val-as-conv | 97 | 0/4 | 1/4 | 24/24 | 6/24 | 44 / 36 / 26 | 4,783.14 / 14,354.52 |
| Combined | 265 | 18/37 | 17/27 | 142/144 | 12/47 | 58 / 47 / 38 | 3,951.32 / 12,487.43 |

All three sets had zero empty replies, duplicate sentences and calls ended without acceptance. The 214 turns invoking the writer took 4,192.72 / 12,831.13 ms at p50 / p95. Four quotes and 29 number checks failed. Of 58 mismatches, 55 were table checks and three senior checks. Twenty claims survived correction. The checker can miss a condition or lose an otherwise useful sentence when a price and its conditions share a number, or when a quoted cell has no corresponding compiled value. Retry alignment uses part and claim position. It cannot guarantee semantic correctness.

Across the 22 conversation turns expecting transfer, three received acknowledgements following team choices, fourteen received named offers, three returned reads, one asked for clarification and one returned an answer. The three transfer requests were the only ones in the audit events. Both R5 failures involved expected card confirmation. The low R6 count also reflects absent required evidence or other ordering misses. No inference about answer accuracy follows from these structural checks.

The ledger settled USD 0.850177500 for OpenAI and USD 0.077711828 for Meta. Meta retained USD 0.019698350 in uncertain reservations, for an upper bound of USD 0.097410178. Successful writer attempts included 56 Sol and 203 Ember completions, including corrections. There was one invalid completion per provider and one additional rejected Meta attempt. All hard conversations used Ember. Provider mix, replay deadline and the acceptance mismatch limit comparisons with a single-writer probe.
