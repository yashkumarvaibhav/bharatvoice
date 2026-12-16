# 07f · SIMULATED call flow and claim checks

## Progress

Started at c8c64a2. Shared bank projection names and the Control contract generate the closed planner vocabulary. Only the redacted request and non-data context are eligible for planning. The earlier offline path remains available.

## Flow and evidence

The [planner vocabulary](../../dialogue/planner.py) exposes separate loan amount, date and count intents. Some intents share a template and projection, so a request for paid EMIs includes the remaining count, and a channel read lists the available switches. The last-four target and keypad event stay local. A block with no duration proposes a reversible temporary block and explicitly offers permanent instead. Changing the duration cancels the old binding and requires a fresh confirmation. An explicit duration omits the alternative. Existing Control proof expiry, refusal and cancellation paths remain in force.

The [flow regression](../../tests/test_flow_precision.py) uses hand-labelled fake plans derived from the validation text. The local suite replays the original 30 calls and 78 turns through the SIMULATED adapter when the file is present. CI replays the same plans, expectations and event sequence using compact synthetic utterances. Both passed locally. These checks measure orchestration, not model intent accuracy.

The two known-good files yielded 142 synthetic checker inputs. The [CI fixture](../../tests/fixtures/checked-claims.jsonl) retains caller conditions, subquestions and claims without call IDs, overall replies or assistant history. Running the live check directly against the original files with no model rejected two answers. The table check applied a variant condition to a comparison against the base product. The number check rejected a denial of a caller-suggested percentage absent from the quote. Each failed claim in the live replay records claim, quote, rule and reason in private diagnostics. A table with no unique applicable row cannot disprove a price. The quote and senior checks still apply. Arithmetic support covers directly checkable percentage amounts, per-item totals and percentage-point differences.

## Validation protocol

Run once using `uv run --frozen python -m scripts.benchmark.probe_validation` with the demo and fallback environment variables. The replay uses the rubric recorder with LocalCall for all three sets, adapting singles to one turn so acknowledgement is observable. Singles retain their original assertions. For decline_offer R3 now accepts either an offer or an acknowledged transfer and requires the expected team when provided. A pending receipt fails. No separate singles team labels were supplied. R4 uses the conversation labels. R2 checks evidence and verified outcomes. The orchestrator grades accuracy separately.

The writer shares 6.8 seconds across the initial call, fallback and any correction. Corrections have at most three seconds and one provider attempt. The ledger reserves the cold upper bound before a call and retains uncertain reservations. Local transcripts and the ledger stay outside the repository. No AWS.
