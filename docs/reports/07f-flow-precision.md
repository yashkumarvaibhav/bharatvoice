# 07f · SIMULATED call flow and claim checks

## Progress

Started at c8c64a2. Shared bank projection names and the Control contract generate the closed planner vocabulary. Only the redacted request and non-data context are eligible for planning. The earlier offline path remains available.

## Follow-up audit

The revision starts at `6b40823`. The public writer and planner still share one whole-KB request. Code now distinguishes an explicit unsupported part from an incomplete plan, provider failure or rejected price. Only a writer-confirmed public gap with a known team proceeds directly. Short public references stay open for a clarification if unresolved. Eligibility and general price questions cannot authorize personal reads. An omitted owned read such as a card payment due date can be recovered from the redacted caller before a leftover transfers. Explicit requests for a person and SIMULATED Control results remain separate routes.

The writer prompt specifies standard products and asks the writer to name the default. These are model instructions. They cannot guarantee that every answer states its assumption. Comparison checks use the requested dimensions, spoken label and cited cells. The [offline measurement](../../bench/results-07f/precision.json) used the two checksum-verified original files, with 220 claims in 142 answers. Two answers were rejected, one each by the number and table checks. The extra synthetic tests exercise eight multilingual restatements and four comparisons of two values each, plus negative cases.

The [failure suite](../../tests/test_writer_recovery.py) exercises HTTP errors, timeouts, cancellation, settled usage and demo/dev selection. Ten consecutive 429s release the full SIMULATED $1.50 allowance. The production ledger updates an unsettled failed attempt to zero cost without reusing its ID. The benchmark defaults to `BV_EVAL_KEY=demo`. Select `dev` explicitly for a development run. The one-pass validation driver requires demo. For this paid evaluation alone, the cap calculation separately allows for possible remote billing after lost reads or timeouts. An HTTP rejection leaves no such allowance.

An answerable closure is the first acknowledged receipt on an answer or personal-answer turn with no expected transfer, including answer-route singles. A later closure notice is counted separately. The planner-only count flags an acknowledgement without a matching team gap from the writer, excluding explicit human requests, caller choices and Control outcomes. These are structural measures. The orchestrator handles accuracy.

## Earlier flow and evidence

The [planner vocabulary](../../dialogue/planner.py) exposes separate loan amount, date and count intents. Some intents share a template and projection, so a request for paid EMIs includes the remaining count, and a channel read lists the available switches. The last-four target and keypad event stay local. A block with no duration proposes a reversible temporary block and explicitly offers permanent instead. Changing the duration cancels the old binding and requires a fresh confirmation. An explicit duration omits the alternative. Existing Control proof expiry, refusal and cancellation paths remain in force.

The [flow regression](../../tests/test_flow_precision.py) uses hand-labelled fake plans derived from the validation text. The local suite replays the original 30 calls and 78 turns through the SIMULATED adapter when the file is present. CI replays the same plans, expectations and event sequence using compact synthetic utterances. Both passed locally. These checks measure orchestration, not model intent accuracy.

The two known-good files yielded 142 synthetic checker inputs. The [CI fixture](../../tests/fixtures/checked-claims.jsonl) retains caller conditions, subquestions and claims without call IDs, overall replies or assistant history. Running the live check directly against the original files with no model rejected two answers. The table check applied a variant condition to a comparison against the base product. The number check rejected a denial of a caller-suggested percentage absent from the quote. Each failed claim in the live replay records claim, quote, rule and reason in private diagnostics. A table with no unique applicable row cannot disprove a price. The quote and senior checks still apply. Arithmetic support covers directly checkable percentage amounts, per-item totals and percentage-point differences.

## Earlier validation protocol

Run once using `uv run --frozen python -m scripts.benchmark.probe_validation` with the demo and fallback environment variables. The replay uses the rubric recorder with LocalCall for all three sets, adapting singles to one turn so acknowledgement is observable. Singles retain their original assertions. For decline_offer R3 now accepts either an offer or an acknowledged transfer and requires the expected team when provided. A pending receipt fails. No separate singles team labels were supplied. R4 uses the conversation labels. R2 checks evidence and verified outcomes. The orchestrator grades accuracy separately.

The writer shares 6.8 seconds across the initial call, fallback and any correction. Corrections have at most three seconds and one provider attempt. The ledger reserves the cold upper bound before a call and retains uncertain reservations. Local transcripts and the ledger stay outside the repository. No AWS.

## Earlier results

The [aggregate replay output](../../bench/results-07f/validation.json) comes from `830140a7823bb2e70ab13b0fa72d4232648c5ac6`. [CI 49713489461](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49713489461) passed. Locally, `DATABASE_URL=postgresql:///postgres make test` passed 616 tests with one skipped. After the run I narrowed direct requests for a person or team and added offline regressions. A request beginning with “give me the” had triggered an immediate transfer even when the caller wanted information. The paid run was not repeated. Its figures include that failure.

**The hard set has limited model coverage.** Only 23 of 97 hard turns reached a writer. Five correction timeouts left uncertain Meta reservations. From the tenth hard script onward neither provider could reserve a cold request within the specified caps. Fifteen first turns took the failure route without calling a provider. Another first turn hit the overly broad direct transfer rule. The adapter returned 58 closure notices for later turns after acknowledged transfers. These counts sum to 97. Those notices lower the overall latency percentiles, so use the writer-turn figures to judge response speed. The hard R3 counts include closure notices because the original conversation rubric checks the acknowledged kind. Hard R4 was zero of four. No second pass was made.

All 144 scripts and 265 turns were recorded once. Latencies use nearest-rank elapsed text milliseconds including keypad events. Checks include rejected corrections. The last column distinguishes quote, number, table and senior failures from provider or planning failures.

| Input | Turns | R2 | R3 | R4 | R5 | R6 | p50 / p95 ms | Quote / number / table / senior / other |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| conv | 78 | 57/61 | 18/18 | 23/23 | 30/30 | 20/23 | 1,761.75 / 4,503.97 | 0 / 0 / 0 / 0 / 1 |
| singles | 90 | 43/62 | 15/15 | — | 88/90 | — | 3,882.68 / 5,899.06 | 1 / 5 / 4 / 0 / 0 |
| hard | 97 | 20/92 | 4/4 | 0/4 | 24/24 | 2/24 | 0.03 / 6,212.53 | 0 / 0 / 4 / 1 / 15 |
| total | 265 | 120/215 | 37/37 | 23/27 | 142/144 | 22/47 | 2,488.63 / 5,276.78 | 1 / 5 / 8 / 1 / 16 |

The 164 turns that invoked a writer took 3,638.34 / 6,212.53 ms at p50 / p95. There were 8 correction rounds, 9 unrepaired table or senior claims, 0 empty replies, 0 duplicate sentences and 0 closures without acceptance. In the regular conversation set all expected transfers, team choices and verification counts passed. Three R6 misses involved missing expected public citations, including a timeout. Acknowledgement can close a call before later scripted questions. Structural checks alone cannot establish answer accuracy.

| Provider | Settled USD | Unresolved USD | Upper bound USD |
|---|---:|---:|---:|
| meta | 0.039277430 | 0.158652200 | 0.197929630 |
| openai | 1.502593200 | 0.469900000 | 1.972493200 |

OpenAI used the demo credential only. Meta handled fallback and subsequent turns when another cold OpenAI request no longer fit the cap. Reservations include attempts without a usage receipt. These are cost bounds, not a provider invoice.
