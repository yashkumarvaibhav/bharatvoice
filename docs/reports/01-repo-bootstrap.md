# 01 Repo bootstrap

## Progress

- Verified private remote and compared all ten organiser files byte for byte.
- TRACEABILITY.md absent at baseline. Created it from SPEC.md and the step plan.
- Validated 100 customer rows, 177 accounts, 79 debit labels and 1,742 transactions. Added a transactional PostgreSQL seed and mutation tests.
- Extracted all four KB sources and checked retrieval against dated rows. DOCX product boundaries use reviewed paragraph indices because headings use Normal style.
- Wired the health endpoint, Compose seed, uv lock and single-job CI. Local PostgreSQL run passed the first 18 tests.
- Mapped 184 caller turns and checked exact text, column names and KB IDs against the package. First CI run [49233445920](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49233445920) passed in 29 seconds on f7fd0ab.
- Wrote six demo scripts and checked all 43 requirement IDs against the trace table. Rechecked SHA-256 for all ten files. Ruff and 21 local tests passed with PostgreSQL 16.

## What runs

Use the [README](../../README.md) from a clean checkout. A fresh Compose project built the app, seeded the SIMULATED bank, returned HTTP 200 with the SIMULATED label and reported 1,742 transactions. The disposable project and volumes were removed. No bank HTTP endpoints, UI, voice, model calls or cloud resources in 01.

The loader checks dictionary labels case-insensitively (EMI versus Emi), counts, complete product groups, identifiers, amount and rate ranges, dates, mapping and transaction ownership. Amounts are whole rupees in this package. Rates are percentage points. These are import checks for this fixed release, not bank policy. A second seed retains current controls and uses original sheet row numbers to avoid collapsing similar transactions. Local Compose uses a shared socket with trusted access, unsuitable for deployment.

The keyword index has 2,408 passages. PDF citations use one-based pages and zero-based table and row indices. DOCX passages use zero-based paragraphs or table and row IDs, with no inferred effective date. Cross-check adjacent passages for conditions. The English keyword ranker boosts whole-month and year FD slabs only. It does not decide eligibility or calculate returns.

## Gaps and decisions

- [Case-by-case behaviour](../TEST-CASES.md) covers 158 numbered turns and 26 appendix turns. The extra six literal Hindi prefixes are B–G. No extra translations were created.
- The sheet supplies full account numbers but only card suffixes. All 79 debit labels map to their owners and eligible account products. Among them 44 owners have multiple account types. A type-to-product mapping cannot identify a particular account link. The candidate view preserves alternatives. Initial UNBLOCKED is a SIMULATED default for J3, not a workbook fact.
- Of 82 credit labels, 81 are distinct and 25 have no variant. In 26 rows the due date precedes the bill date. Preserve both dates and refer contradictory schedules to Cards. The example account endings 4521 and 4512 and credit ending 6712 do not occur. FD IDs are absent.
- Transaction coverage varies from 2 to 20 records per account despite the sheet name. No time, settlement or complete history. No salary marker, multiple FD/loan breakdown, holds, guaranteed usable credit, debit region or contactless controls.
- CASA/TD advertises FD maxima of 7.40% and 7.90% while the dated domestic callable rows peak at 7.25% and 7.75%. Use only matching dated rows for slab questions. Decline conflicting maximum claims. J1 lacks an approved penalty and calculation basis, so offer Deposits for the estimate. The idea calls permanent block and toggles stretch while T4 includes them. Keep them tracked.

## Owner questions before later steps

- Is there an approved card-to-account crosswalk or should the demo continue to show only candidate products?
- Which reference date should drive relative-date replays, and is a corrected billing schedule available?
- Can organisers provide FD accrual, payout and early-withdrawal terms for the earnings follow-up?

## CI

One cached push/PR job, PostgreSQL 16, no matrix. The first run is above.
[49233716795](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49233716795) passed on 688d653 in 30 seconds.
[49233984715](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49233984715) passed on 593c253 in 34 seconds.
For the commit containing this report, match headSha to the checkout in the
[branch runs](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F01-repo-bootstrap).
The completion message records that push's assigned ID.
