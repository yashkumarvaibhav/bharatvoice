# 11a · Personal banking journeys

## Progress

Started from `e2051dc` on `task/11a-journeys`. Committed the [48-turn holdout](../../tests/fixtures/holdout_11a.jsonl) first at `5136b9a`. It contains 16 turns per language, 43 calls and five two-turn calls. SHA-256 `126be45d6a3631f18761cfe27be3e07cce2cde8cee04c37ea70b59defd217f04`. The development inputs were the published oracle, organiser examples, existing validation tests and new unit tests. The holdout was excluded from tuning. All reads, writes, verification and transfers are SIMULATED.

## Scope and implementation

| Area | Change | Commit |
|---|---|---|
| Transactions | Direction, category, amount and date filters run against owned records. No merchant settlement, recipient receipt or complete ledger is inferred. | `31c701f`, `ddd3b80` |
| Business date | `BV_AS_OF` defaults to 2026-12-18. The bank caps history even if a later end date is requested. Schedules are distinct from completed activity. | `efa95e8` |
| Disputes | Closed issue descriptions and Card, Payment or ATM subtypes go to the shared Disputes queue on consent. | `e0bc3b4` |
| Block | A pause revokes the old confirmation. A verified read supplies last-four choices. Selecting a supported debit card requires a fresh keypad confirmation. | `d1e0085` |
| Relationship | Recorded savings types, FD, loan and masked cards. Deposit totals exclude liabilities. | `bf1977e` |
| FD and loans | Separate recorded principal, date, scheduled amount and counts from unavailable instructions, proceeds, payoff and failure facts. | `3fae7dc` |
| Credit | Outstanding and recorded due date are distinct from a statement total or minimum due. Suppress inconsistent dates. | `ecc69f7` |
| Corrections | Preserve due-date priority. Return only the requested switches. Unmatched labels still return an empty denial. Ask Control for owned labels separately. | `15cdf6f`, `d26518b` |
| Clarification | Ask for the missing account, card, payment or deposit detail. | `f0fff11` |

The local routes use typed requests and the existing Session → Control → bank path. No fixture IDs, workbook amounts or model-written personal facts are used by the runtime. The [freeze test](../../tests/test_journeys.py) checks [28 files](../../tests/fixtures/public_094243f.json) against `094243f` plus hashes of the rendered planner and query instructions. The earlier public-fee routing regression was caught in development and the corresponding tests were rerun. This protects the checked source bytes and templates. It cannot guarantee identical stochastic model replies or detect every possible routing change.

The revised [foreign-label test](../../tests/test_refusals.py) still requires identical behavior for absent and other owners’ labels and no target bank lookup. It now checks the caller's own masked choices after verification. [Switch tests](../../tests/test_transfer_guard.py) now reject unsolicited channels. The [policy replay](03-policy-cases.md) includes both recorded card-dues fields. Single-use confirmation, signature checks, write authorization, reconciliation and outcome checks remain in place.

## Why there are four post-fix runs

The [initial paired evaluation](../../bench/results-11a/initial/comparison.md) at `5247ba3` found 159/184 organiser and 38/48 holdout successes under the original scoring rules. Two organiser salary-account recommendation questions (TC8.02) entered the personal account selector. They showed the verified caller’s own last-four labels for a public question. Neither passed the original benchmark. TC4.09 in both languages and TC4.10 in Hindi lost their Cards referrals. These are material scope errors.

The subsequent product changes in `9fbc72f` and `a6ec156` separate recommendations and fees from owned salary labels and send personal international permission and remaining lounge-visit enquiries to the recorded-data gaps. Five new regression tests cover those organiser findings. No changes were based on the holdout. Reused the exact frozen baseline, preserved [initial organiser](../../bench/results-11a/initial/organiser/results.jsonl) and [initial holdout](../../bench/results-11a/initial/after/results.jsonl) results, and ran both final partitions again. The [second paired evaluation](../../bench/results-11a/second/comparison.md) at `a6ec156` measured 162/184 and 37/48 after replay. It restored the three Cards referrals and both salary recommendations stayed public. TC8.04-hi still routed a liquidity question to FD ranking because the Hindi term for “before” was also interpreted as “first.” It requested verification and returned a gap, with no holdings disclosed.

`d2f734e` requires a ranking of owned deposits and excludes flexibility or early access. A new test guards all 26 public and mixed organiser questions against interception by the new local routes, plus new liquidity examples and a positive ranking case. The [third evaluation](../../bench/results-11a/third/comparison.md) measured 158/184 and 37/48. The public boundary held on all TC8 traces, but TC2.03-hi returned one maturity date. The Hindi phrase for “earliest” contains the preposition for “before” as a substring. `76bec91` tests the word boundary and separately checks ranking and early access. Both full partitions ran again. All post-fix holdout observations use the same frozen sample. They are correlated, and the last run is reported even when worse. Before each repeat, the prior organiser and after checkpoints were renamed with an `initial-`, `second-` or `third-` prefix. The writer and judge ledgers and before checkpoints stayed in place.

## Reproduction

Use the frozen dependencies, an isolated local PostgreSQL test database with pgvector, the approved compact KB index in `BV_KB_DSN` and the same demo credentials as 07z loaded outside git. Run `make test` with `DATABASE_URL` set. CI also exercises the browser and integration suite. The [benchmark](../../scripts/benchmark/organiser_cases.py) uses the same grouped calls, automatic verification, requested confirmations, four workers, one full-call replacement on timeout, and Ember grading criteria as 07z. No new 07z pilot. Keep `~/.local/state/bharatvoice/11a` for resumption. All partitions share one writer ledger and one judge ledger. The Meta fallback writer has a separate USD 0.106 reservation ceiling inherited from 07z. USD 0.25 bounds OpenAI and USD 0.12 bounds the judge.

For the baseline, export `5136b9a` to a temporary directory and copy only the benchmark entrypoint from the gated build into that tree. Run the first command there and the others on the gated build. The before tree was checked against the frozen git objects. Use `--export` in place of `--paid` to export existing checkpoints without provider calls.

```bash
uv run --frozen python -m scripts.benchmark.organiser_cases --round before --paid --max-usd 0.25
uv run --frozen python -m scripts.benchmark.organiser_cases --round organiser --paid --max-usd 0.25
uv run --frozen python -m scripts.benchmark.organiser_cases --round after --paid --max-usd 0.25
```

## Free gates

[CI 50293471044](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50293471044) gated `5247ba3`. [CI 50294951597](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50294951597) gated `a6ec156`. [CI 50296311513](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50296311513) gated `d2f734e`. [CI 50297641184](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50297641184) gated the final product and harness at [`76bec91`](https://github.com/yashkumarvaibhav/bharatvoice/commit/76bec91). The subsequent evidence commit adds reports and saved outputs. See the [before and after tables, costs and failures](07z-organiser-cases.md#after-11a).

- `make test` with local PostgreSQL and pgvector runs Ruff lint and formatting, all pytest cases, the holdout integrity test and the public hash test. The four suites passed with 1,471, 1,476, 1,477 and 1,478 tests respectively. None skipped. The suite reported one audioop deprecation warning. No live providers are used in these tests.
- `npm test` passed all seven browser tests. `uv run --frozen python -m scripts.integration` passed all eleven SIMULATED scenarios. `uv run --frozen python -m scripts.live_check` passed with fake providers.
- An earlier CI job caught a stale browser trace. Comparing [the 11a trace](../../bench/results-11a/integration.json) with [the prior trace](../../bench/results-07h/integration.json) after removing timestamps shows two changed J4 question outcomes. They include the redacted dispute issue at offer and transfer. No other differences. [Browser contact sheet](11a-sheet.jpg). No UI source changed.
