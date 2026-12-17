# 07o · Tolerant public query validation

## Progress

Started task/07o-tolerant from 5f2d205. All bank operations are SIMULATED. The [offline harness](../../scripts/benchmark/validation_errors.py) measures the same 07h validation proposals with both routes. It hashes the ordered tapes and aggregates closed diagnostic keys without publishing inputs. [bca4f1e](../../bench/results-07o/bca4f1e.json) reported no query errors. [bf02e50](../../bench/results-07o/bf02e50.json) reported one cell and three evidence failures per mode.

The first change resolves unique current-directory spellings, supplements follow-up retrieval before the provider request, distinguishes literal values read by the model, separates amount context from arithmetic, and groups compound periods. The focused a–d suite passed 24 cases. The prior incomplete-span rejection assertion is superseded by D-093. It now checks the value and model-read marker for every truncated example, retaining the original checks on complete expressions.

A first fixed-writer run of the new calls exposed a privacy preprocessor bug. The substring “ending” inside “sending” incorrectly removed one public price. The identifier check now distinguishes that standalone verb, while retaining the veto for joined identifier labels, explicit secrets and private requests. The fixed run subsequently passed all 57 turns. The fallback now sends a specific repair even for malformed JSON, so the existing fallback test requires the original messages plus exactly that hint. Added an isolated Meta smoke for the changed invalid-primary path.

The exclusion answer now registers an Accounts & Deposits offer with SIMULATED Control. The initial answer contains no unsupported price and leaves the call open. Separate EN, HI and Hinglish tests confirm that accepting the offer produces one acknowledged transfer without another model request.
