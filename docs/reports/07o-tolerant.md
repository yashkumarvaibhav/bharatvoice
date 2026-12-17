# 07o · Tolerant public query validation

## Progress

Started task/07o-tolerant from 5f2d205. All bank operations are SIMULATED. The [offline harness](../../scripts/benchmark/validation_errors.py) measures the same 07h validation proposals with both routes. It hashes the ordered tapes and aggregates closed diagnostic keys without publishing inputs. [bca4f1e](../../bench/results-07o/bca4f1e.json) reported no query errors. [bf02e50](../../bench/results-07o/bf02e50.json) reported one cell and three evidence failures per mode.

The first change resolves unique current-directory spellings, supplements follow-up retrieval before the provider request, distinguishes literal values read by the model, separates amount context from arithmetic, and groups compound periods. The focused a–d suite passed 24 cases. The prior incomplete-span rejection assertion is superseded by D-093. It now checks the value and model-read marker for every truncated example, retaining the original checks on complete expressions.
