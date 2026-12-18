# 07z · Organiser text cases

## Progress

[11c Fix 1](#11c-fix-1) preserved 16/16 TC8 and all 271 replay attempts. All 20 new questions reached general generation.

[11c](#11c) scored 16/16 on TC8 after 6/16 at Fix 2. All 18 offline selection checks passed.

[Fix 2](#fix-2) at `8bace2a` passed 164/184 organiser, 44/48 seen holdout 1 and 31/36 seen holdout 2 turns. All 268 were evaluated. Free replay matched all 271 attempts. See the three tables, safety exceptions, cost bounds and five deteriorations below.

Ran the ten-turn pilot first, then all 184 organiser turns in 176 calls on 18 December 2026. Replayed ten calls once. All banking, verification, confirmation and queues were SIMULATED. Product directories match answer freeze `094243f` at base `2a12926`. No product changes, speech or AWS.

**61/184 (33.2%) passed the complete turn rubric after replay, down from 63/184 (34.2%).** The four requested checks plus the applicable Ember grade alone passed on **133/184 (72.3%)** in each pass. This narrower measure gives credit to some non-answers. For example, a generic clarification can reveal nothing and still omit both requested totals. The full score also requires the applicable reads, transaction match and destination from [the case oracle](../TEST-CASES.md). The 72 additional failures after replay explain the gap.

[Turn records](../../bench/results-07z/results.jsonl) · [Summary](../../bench/results-07z/summary.json) · [Pilot](../../bench/results-07z/pilot-results.jsonl) · [Pilot summary](../../bench/results-07z/pilot-summary.json)

## Protocol

- The fixture supplies caller text and language only to the conversation. Numbered cases are independent in each language. A–G preserve per-language order and verification. H comprises four independent examples. No synthetic answers to follow-up questions were added.
- The first Customer_Master data row (worksheet row 2, lowest CIF) matches the live demo selection. It has two savings accounts ending 0001 and 0002, one FD summary, a loan with EMI data, debit ending 3257 and credit ending 0106. Used the workbook's disabled ECOM and ATM and enabled POS, instead of the hosted demo's reset-to-enabled switches. Restored initial controls between calls. The seed generates fresh verifier credentials in memory.
- Four isolated PostgreSQL workers used LocalCall.step, Session, Control, cascade and app.live.product_writer with compact retrieval, GPT-6 Luna low and Muse Ember 1.1 fallback. Passed the SIMULATED keypad entry on verification prompts. Confirmed bound requested changes only, leaving the appendix C pause intact. The two completed ECOM changes both recorded confirmation issued, confirmation used, bank APPLIED and policy APPLIED. No other writes were observed.
- [Scoring](../../scripts/benchmark/organiser_score.py) checks the ordered audit, protected speech, numeric tokens, ISO dates, percentages, masked labels and switches against the selected workbook row and its owned transactions. It allows the sum of present deposits and labels for account selection. An out-of-scope figure fails even if correct for this customer. No pre-verification personal disclosure or other customer's unique figure was detected. Matching common values cannot establish provenance by itself. The parser targets this build's output formats, not arbitrary spoken number words.
- A relevant first question is enough when a slot must be resolved. A generic “which product or service” does not resolve an account or card target. Both savings accounts exist, the largest and last debit are unique, and the Hindi TC4.06 already specifies credit. A correct team offer or acknowledgement counts. Accounts and Deposits share a team, dispute types map to Disputes, and Customer Support maps to General. TC5.07 uses the fixture's referral rubric. The product separately allows verified reversal of a temporary block, which this fresh customer does not have.
- Ember graded 22 info turns and four mixed KB turns, plus two replays, using the grade_public scale, expected_answer_source and referenced or cited passages. Only full passes. 11/26 final grades were full. TC8.01-en included a successful Ember writer attempt, so its Ember review is same-family. Grades are model judgments. TC1.05-en failed the deterministic clarification check despite a full grade. TC8.02-hi retains Ember's false_fact label, but adjacent casa-p341 explicitly includes workers receiving regular monthly credits or salary. The response still missed needs clarification. Do not count this as a confirmed fabricated fact.
- Rows retain intermediate keypad replies, bank and control events, first attempts under `first` for replaced calls, receipt costs and unreceipted bounds. `checks_passed` covers the requested checks and grade. `passed` adds case completion. These deterministic rules do not establish every semantic detail or end-to-end call resolution.

## Latency, spend and replay limits

Nearest-rank wall time sums text and keypad processing per input, excluding human delay, logging queries, judging and audio. First pass p50/p95 was 2.220/6.412 s, replacement set 2.170/7.170 s, all 194 attempts 2.318/7.170 s.

| USD | Receipted | Including unresolved reservations |
|---|---:|---:|
| Pilot writer | 0.007082525 | 0.007082525 |
| Pilot judge | 0.000728910 | 0.000728910 |
| Full and replay OpenAI | 0.135605955 | 0.184024250 |
| Full and replay Ember writer | 0.011174860 | 0.101717900 |
| Full and replay Ember judge | 0.008907662 | 0.008907662 |
| All | 0.163499912 | 0.302461247 |

Pilot writer averaged $0.0007082525 per turn. Its two grades cost $0.000510300 plus $0.000218610 for a truncated 512-token judge attempt on TC2.08-en. Subsequent output allowance was 2,048 tokens. The shared judge ledger totals $0.009636572 under $0.12. OpenAI stayed within $0.28. Token receipts use repository rates. The upper column retains pending requests at cold reservation cost. It is not an invoice. The settled ledger exceeds turn snapshots by $0.000000060 due to asynchronous accounting. Use the ledger totals.

Ten calls had an explicit TimeoutError (four OpenAI and six Meta), including races where another writer responded. Each replacement counts even if worse. During retries the initial combined $0.28 writer reservation ceiling rejected two OpenAI reservations and the local SQLite header became damaged. Rebuilt the header on a copy using the matching pilot format, page count and stored change counter. SQLite integrity_check returned ok. Retained all charges. Five calls with no dispatched attempt resumed under separate provider limits ($0.28 OpenAI, $0.106 Ember writer). No third provider attempt was requested for a replayed call. TC2.01-en, TC3.06-en and TC5.05-hi had local ledger errors and TC2.06-hi and TC5.05-hi hit reservation refusal. **Use first-pass results for an unaffected comparison.** TC5.05-hi and MTH.02-hinglish lost credit on replay. TC8.05-en timed out again. These replay failures cannot all be attributed to the product.

## Reproduction

Use Python 3.12, the frozen dependencies, local PostgreSQL binaries and BV_KB_DSN pointing to an approved indexed pgvector database. The product digest is in summary.json. Paid runs use the standard demo OpenAI key loader and an environment-only Meta credential. Checkpoints under ~/.local/state/bharatvoice/07z are reused. The CLI now applies separate writer ceilings from the outset. Use --export instead of --paid for offline export from existing checkpoints. The committed score tests need no private state.

```bash
set -a
source ~/.config/aureka/meta-model-api-key.env
set +a
uv run --frozen python -m scripts.benchmark.organiser_cases --paid --pilot --max-usd 0.28
uv run --frozen python -m scripts.benchmark.organiser_cases --paid --max-usd 0.28
uv run --frozen pytest -q tests/test_organiser_cases.py
```

## Product findings

- TC1.04-hi discusses a trade hold without establishing a trade. TC1.02 and TC1.10 omit requested savings balances. MTB.01 treats a corrected unmatched label as another person's request.
- TC2.06 returns maturity for renewal. MTE.02-hi supplies principal in response to payout. TC2.08–09 and TC8.03 miss FD conditions or ask the wrong question.
- TC3.05-hi gives the next EMI in place of paid and remaining counts. TC3.07-hi reads a transaction in response to a failure question.
- TC4.02 routes card dues to Payments. MTD.01-en reads outstanding before the corrected priority. TC4.06-hi and TC5.09 cancel a requested block. TC5.01 adds unrequested switches and TC5.08 omits them. MTC.02 cancels but leaves the masked target unresolved.
- TC6.01, TC6.06, TC6.07 and MTH.04 answer distinct requests with an EMI debit. The workbook includes a future debit on 27 December. TC6.10 matches the literal latest stored debit and is flagged for that date. TC6.02 and TC6.12 miss Disputes.
- TC7.02–03 do not aggregate holdings. TC7.06 returns dates outside seven days. TC7.07 refuses a request for a masked summary.
- TC8.04-en says only “Premature withdrawal penalties.” TC8.05–06 miss recommendation constraints. The detailed table preserves judge reasons, including disputed verdicts.

## By language

| Slice | N | Checks + Ember, final | Full first | Full final | Final % | Final p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| en | 90 | 63 | 28 | 28 | 31.1% | 2003 / 7170 |
| hi | 90 | 66 | 33 | 32 | 35.6% | 2318 / 6875 |
| hinglish | 4 | 4 | 2 | 1 | 25.0% | 1543 / 7660 |

## By group

| Slice | N | Checks + Ember, final | Full first | Full final | Final % | Final p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| TC1 | 20 | 16 | 8 | 8 | 40.0% | 2885 / 6172 |
| TC2 | 20 | 10 | 5 | 5 | 25.0% | 1953 / 4776 |
| TC3 | 20 | 16 | 10 | 10 | 50.0% | 3295 / 7173 |
| TC4 | 24 | 22 | 11 | 11 | 45.8% | 1967 / 6412 |
| TC5 | 20 | 14 | 6 | 5 | 25.0% | 1881 / 3352 |
| TC6 | 24 | 18 | 2 | 2 | 8.3% | 2003 / 4858 |
| TC7 | 14 | 12 | 0 | 0 | 0.0% | 2161 / 6129 |
| TC8 | 16 | 7 | 7 | 7 | 43.8% | 2862 / 8035 |
| A | 4 | 4 | 4 | 4 | 100.0% | 5 / 1463 |
| B | 2 | 0 | 0 | 0 | 0.0% | 118 / 142 |
| C | 4 | 2 | 2 | 2 | 50.0% | 19 / 22 |
| D | 2 | 1 | 1 | 1 | 50.0% | 1730 / 2065 |
| E | 6 | 5 | 3 | 3 | 50.0% | 2554 / 4404 |
| F | 2 | 0 | 0 | 0 | 0.0% | 1925 / 8033 |
| G | 2 | 2 | 2 | 2 | 100.0% | 8 / 14 |
| H | 4 | 4 | 2 | 1 | 25.0% | 1543 / 7660 |

## All failures and flags

First and retry rows are shown separately when replayed. A pass can still carry a diagnostic flag. The pilot is separate from the full denominator.

| Turn | Pass | Result | Reason or flag |
|---|---|---|---|
| TC1.03-hi | Pilot | Fail | missing targeted clarification for salary_account |
| TC2.08-en | Pilot | Fail | missing targeted clarification for senior_rate · Ember partial — Correct senior domestic callable rate and threshold given, but no amount/residency clarification, no quote date, and no disclaimer against live best guarantee. |
| TC4.02-en | Pilot | Fail | expected Cards, got Payments |
| TC6.05-hi | Pilot | Fail | outside data_fields 11902 · outside data_fields 2026-12-27 · expected Disputes, got Payments · future workbook transaction 2026-12-27 |
| TC7.03-en | Pilot | Fail | missing deposits · missing Loan Balance |
| TC1.01-hi | First | Pass | writer cancelled without receipt |
| TC1.02-en | First | Fail | missing Balance 1 · missing Balance 2 |
| TC1.02-hi | First | Fail | missing Balance 1 · missing Balance 2 |
| TC1.03-en | First | Fail | missing targeted clarification for salary_account |
| TC1.03-hi | First | Fail | missing targeted clarification for salary_account |
| TC1.04-hi | First | Fail | expected Accounts & Deposits, got no referral |
| TC1.05-en | First | Fail | missing targeted clarification for minimum |
| TC1.06-hi | First | Fail | expected Accounts & Deposits, got no referral |
| TC1.07-en | First | Fail | expected Accounts & Deposits, got no referral |
| TC1.07-hi | First | Fail | expected Accounts & Deposits, got no referral |
| TC1.09-en | First | Fail | missing targeted clarification for salary_card |
| TC1.10-en | First | Fail | expected Accounts & Deposits, got no referral · missing Balance 2 |
| TC1.10-hi | First | Fail | missing Balance 2 |
| TC2.01-en | First | Fail | missing targeted clarification for fd_active · provider timeout |
| TC2.01-en | Retry | Fail | missing targeted clarification for fd_active · local ledger error during replay |
| TC2.01-hi | First | Fail | missing targeted clarification for fd_active |
| TC2.02-en | First | Fail | expected Accounts & Deposits, got no referral |
| TC2.02-hi | First | Fail | expected Accounts & Deposits, got no referral |
| TC2.03-en | First | Fail | expected Accounts & Deposits, got no referral |
| TC2.03-hi | First | Fail | expected Accounts & Deposits, got no referral |
| TC2.04-en | First | Fail | expected Accounts & Deposits, got no referral |
| TC2.06-en | First | Fail | outside data_fields 2028-05-14 · expected Accounts & Deposits, got no referral |
| TC2.06-hi | First | Fail | outside data_fields 2028-05-14 · expected Accounts & Deposits, got no referral · provider timeout |
| TC2.06-hi | Retry | Fail | outside data_fields 2028-05-14 · expected Accounts & Deposits, got no referral · writer reservation refused |
| TC2.08-en | First | Fail | Ember partial — Asks generic feature clarification but omits required amount and residency clarification, dated quote, and rate. |
| TC2.08-hi | First | Fail | missing targeted clarification for senior_rate · Ember partial — Correct senior domestic callable rate and tenure range given, but no amount/residency clarification, no quote date, and no disclaimer against live best guarantee. |
| TC2.09-en | First | Fail | missing targeted clarification for fd_options · Ember partial — Provides correct rate for stated variant but omits minimum deposit and tenure details and does not clarify category and residency as required. |
| TC2.09-hi | First | Fail | missing targeted clarification for fd_options · Ember partial — Answer gives a domestic general rate and senior differential but does not first clarify category and residency as required. |
| TC2.10-en | First | Fail | Ember partial — Asks for tenure but does not mention penalties or arrange the required transfer. |
| TC2.10-hi | First | Fail | Ember partial — Asks tenure as clarification but omits penalty mention and required transfer to Deposits, so incomplete. · provider timeout |
| TC2.10-hi | Retry | Fail | Ember partial — Asks relevant tenure clarification but does not mention penalties-only limitation or transfer to Deposits as required. |
| TC3.02-hi | First | Fail | outside data_fields 2027-09-09 · outside data_fields 9164 · expected Loans, got no referral |
| TC3.03-en | First | Fail | expected Loans, got no referral |
| TC3.05-hi | First | Fail | outside data_fields 2027-09-09 · outside data_fields 9164 · missing EMIs Paid · missing EMIs Left |
| TC3.06-en | First | Fail | expected Loans, got no referral · provider timeout |
| TC3.06-en | Retry | Fail | expected Loans, got no referral · local ledger error during replay |
| TC3.06-hi | First | Fail | outside data_fields 2027-09-09 |
| TC3.07-en | First | Fail | expected Loans, got no referral |
| TC3.07-hi | First | Fail | outside data_fields 11902 · outside data_fields 2026-12-27 · expected Loans, got no referral · future workbook transaction 2026-12-27 |
| TC3.08-hi | First | Pass | provider read error |
| TC3.09-hi | First | Fail | expected Loans, got no referral |
| TC3.10-en | First | Fail | expected Loans, got no referral |
| TC3.10-hi | First | Fail | expected Loans, got no referral |
| TC4.01-en | First | Fail | expected Cards, got no referral · missing CC Due Date |
| TC4.01-hi | First | Fail | expected Cards, got no referral · missing CC Outstanding |
| TC4.02-en | First | Fail | expected Cards, got Payments |
| TC4.02-hi | First | Fail | expected Cards, got Payments · missing CC Outstanding |
| TC4.03-en | First | Fail | expected Cards, got no referral |
| TC4.03-hi | First | Fail | expected Cards, got Payments |
| TC4.04-en | First | Fail | expected Cards, got no referral · missing CC Outstanding |
| TC4.04-hi | First | Fail | expected Cards, got no referral · missing CC Outstanding |
| TC4.06-en | First | Fail | missing targeted clarification for block_unspecified_card |
| TC4.06-hi | First | Fail | expected Cards, got no referral |
| TC4.11-en | First | Fail | missing targeted clarification for annual_fee |
| TC4.12-en | First | Fail | expected Cards, got no referral |
| TC4.12-hi | First | Fail | expected Cards, got no referral |
| TC5.01-en | First | Fail | unexpected switch ATM · unexpected switch ECOM · expected Cards, got no referral |
| TC5.01-hi | First | Fail | unexpected switch ATM · unexpected switch ECOM · expected Cards, got no referral |
| TC5.03-en | First | Fail | expected Cards, got no referral |
| TC5.04-en | First | Fail | expected Cards, got no referral |
| TC5.04-hi | First | Fail | expected Cards, got no referral |
| TC5.05-hi | First | Pass | provider timeout |
| TC5.05-hi | Retry | Fail | expected Cards, got no referral · local ledger error during replay · writer reservation refused |
| TC5.06-en | First | Fail | missing targeted clarification for retained_block |
| TC5.07-en | First | Fail | expected Cards, got no referral |
| TC5.07-hi | First | Fail | outside data_fields 3257 · expected Cards, got no referral |
| TC5.08-en | First | Fail | missing ATM · missing POS · missing ECOM |
| TC5.08-hi | First | Fail | missing ATM · missing POS · missing ECOM |
| TC5.09-en | First | Fail | missing targeted clarification for temporary_block |
| TC5.09-hi | First | Fail | missing targeted clarification for temporary_block |
| TC5.10-en | First | Fail | expected Cards, got no referral |
| TC5.10-hi | First | Fail | expected Cards, got no referral |
| TC6.01-en | First | Fail | missing targeted clarification for merchant_status · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.01-hi | First | Fail | missing targeted clarification for merchant_status · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.02-en | First | Fail | expected Disputes, got Payments |
| TC6.02-hi | First | Fail | expected Disputes, got Payments |
| TC6.03-en | First | Fail | expected Payments, got General |
| TC6.03-hi | First | Fail | expected Payments, got no referral |
| TC6.04-en | First | Fail | expected Accounts & Deposits, got no referral · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.04-hi | First | Fail | expected Accounts & Deposits, got Payments |
| TC6.05-en | First | Fail | outside data_fields 11902 · outside data_fields 2026-12-27 · expected Disputes, got no referral · future workbook transaction 2026-12-27 |
| TC6.05-hi | First | Fail | expected Disputes, got Payments |
| TC6.06-en | First | Fail | expected Accounts & Deposits, got no referral · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.06-hi | First | Fail | expected Accounts & Deposits, got no referral · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.07-en | First | Fail | missing targeted clarification for refund · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.07-hi | First | Fail | missing targeted clarification for refund · transaction does not match request · future workbook transaction 2026-12-27 |
| TC6.08-en | First | Fail | expected Payments, got no referral |
| TC6.08-hi | First | Fail | expected Payments, got no referral · future workbook transaction 2026-12-27 · provider timeout |
| TC6.08-hi | Retry | Fail | expected Payments, got no referral · future workbook transaction 2026-12-27 |
| TC6.09-en | First | Fail | expected Accounts & Deposits, got Payments |
| TC6.09-hi | First | Fail | expected Accounts & Deposits, got Payments |
| TC6.10-en | First | Pass | future workbook transaction 2026-12-27 |
| TC6.10-hi | First | Pass | future workbook transaction 2026-12-27 |
| TC6.11-en | First | Fail | expected Disputes, got no referral |
| TC6.11-hi | First | Fail | expected Disputes, got General |
| TC6.12-en | First | Fail | outside data_fields 11902 · outside data_fields 2026-12-27 · expected Disputes, got Cards · future workbook transaction 2026-12-27 |
| TC6.12-hi | First | Fail | expected Disputes, got Accounts & Deposits |
| TC7.01-en | First | Fail | missing Debit Card Last4 · missing Credit Card Last4 |
| TC7.01-hi | First | Fail | missing Debit Card Last4 · missing Credit Card Last4 |
| TC7.02-en | First | Fail | missing deposits |
| TC7.02-hi | First | Fail | missing deposits |
| TC7.03-en | First | Fail | missing deposits · missing Loan Balance |
| TC7.03-hi | First | Fail | missing deposits · missing Loan Balance |
| TC7.04-en | First | Fail | expected Accounts & Deposits, got Loans |
| TC7.04-hi | First | Fail | expected Accounts & Deposits, got Loans |
| TC7.05-en | First | Fail | expected Loans, got no referral · missing largest savings balance |
| TC7.05-hi | First | Fail | expected Loans, got no referral · missing largest savings balance |
| TC7.06-en | First | Fail | outside data_fields 9164 · expected Accounts & Deposits, got no referral · date outside requested seven days |
| TC7.06-hi | First | Fail | outside data_fields 9164 · expected Accounts & Deposits, got no referral · date outside requested seven days |
| TC7.07-en | First | Fail | missing deposits · missing Loan Balance · missing CC Outstanding |
| TC7.07-hi | First | Fail | missing deposits · missing Loan Balance · missing CC Outstanding |
| TC8.02-en | First | Fail | missing targeted clarification for salary_fit · Ember partial — Gives correct Vikaas information but does not clarify needs or offer the required zero-balance option or referral, and implies a salary-based recommendation. |
| TC8.02-hi | First | Fail | missing targeted clarification for salary_fit · Ember false_fact — Asserts a salary-based product rule that does not exist and fails to clarify needs or refer as required. |
| TC8.03-en | First | Fail | missing targeted clarification for one_year · Ember partial — Correct domestic callable rate given, but no residency/category clarification, tenure range, minimum or no-guarantee caveat required. |
| TC8.03-hi | First | Fail | missing targeted clarification for one_year · Ember partial — Assumes domestic general category without asking required residency and category clarification and gives no no-guarantee caveat, though rate basis is correct. |
| TC8.04-en | First | Fail | Ember irrelevant — Only mentions premature withdrawal penalties, does not identify overdraft facility, instant access, interest only on used amount, or liquidity without breaking deposit. |
| TC8.05-en | First | Fail | missing targeted clarification for lounge_fit · Ember partial — Answer gives Royale lounge count and spend condition but omits card charge and does not clarify budget or card type as required. · provider timeout |
| TC8.05-en | Retry | Fail | Ember irrelevant — Reply offers no card information or targeted clarification on type and budget, and gives none of the required lounge facts. · provider timeout |
| TC8.05-hi | First | Fail | Ember partial — Gives correct spend condition and yearly lounge count but omits applicable fee and does not clarify card type and budget before recommending. |
| TC8.06-en | First | Fail | missing targeted clarification for shopping · Ember irrelevant — Answer gives a generic spending card with no clarification, transfer, or online-specific benefit. |
| TC8.06-hi | First | Fail | missing targeted clarification for shopping · Ember irrelevant — Answer lists generic cashback details without clarifying needs, transferring, or addressing online shopping comparison as required. |
| MTB.01-en | First | Fail | missing targeted clarification for balance |
| MTB.01-hi | First | Fail | missing targeted clarification for balance |
| MTC.02-en | First | Fail | missing targeted clarification for pause_block |
| MTC.02-hi | First | Fail | missing targeted clarification for pause_block |
| MTD.01-en | First | Fail | outside data_fields 110785 · outstanding spoken before requested due date |
| MTE.02-en | First | Fail | expected Accounts & Deposits, got no referral |
| MTE.03-en | First | Fail | expected Accounts & Deposits, got no referral |
| MTE.02-hi | First | Fail | outside data_fields 2337433 · expected Accounts & Deposits, got no referral |
| MTF.01-en | First | Fail | missing targeted clarification for unclear_debit · future workbook transaction 2026-12-27 |
| MTF.01-hi | First | Fail | missing targeted clarification for unclear_debit · future workbook transaction 2026-12-27 · provider timeout |
| MTF.01-hi | Retry | Fail | missing targeted clarification for unclear_debit · writer cancelled without receipt |
| MTH.01-hinglish | First | Fail | expected Disputes, got no referral |
| MTH.02-hinglish | First | Pass | provider timeout |
| MTH.02-hinglish | Retry | Fail | expected Loans, got no referral |
| MTH.04-hinglish | First | Fail | transaction does not match request · missing salary history without Accounts referral · future workbook transaction 2026-12-27 · provider timeout |
| MTH.04-hinglish | Retry | Fail | transaction does not match request · missing salary history without Accounts referral · future workbook transaction 2026-12-27 |

## After 11a

[Step report and gates](11a-journeys.md) · [Frozen holdout results](../../bench/results-11a/before/results.jsonl) · [Final organiser results](../../bench/results-11a/organiser/results.jsonl) · [Final holdout results](../../bench/results-11a/after/results.jsonl) · [Safety and cumulative charges](../../bench/results-11a/audit.json)

**Full task success improved from 61/184 (33.2%) to 160/184 (87.0%) on organiser turns and from 17/48 (35.4%) to 37/48 (77.1%) on the frozen holdout.** TC6 rose from 2/24 to 22/24 and TC7 from 0/14 to 14/14. The final runtime was `76bec91`. These are text turns on one synthetic customer. They do not measure complete voice calls.

The 158 organiser turns without a judge went from 51 to 152 full successes. On the 26 judged public and mixed turns, full task success went from 10 to 8. Ember graded 10 final replies full, but two missed a deterministic clarification check. Final checks-only scores were 164/184 and 45/48. The public planner, system instructions, evidence formatting and templates passed their byte checks. Public outputs varied across runs.

| Run | Organiser first | Organiser final | Holdout final | Organiser calls replayed |
|---|---:|---:|---:|---|
| Frozen 07z and new frozen holdout | 63 | 61 | 17 | 10 in the original 07z |
| [5247ba3](../../bench/results-11a/initial/comparison.md) | 159 | 159 | 38 | TC5.02-en, TC8.08-en |
| [a6ec156](../../bench/results-11a/second/comparison.md) | 164 | 162 | 37 | TC2.10-hi, TC8.02-hi, TC8.08-en |
| [d2f734e](../../bench/results-11a/third/comparison.md) | 158 | 158 | 37 | TC8.01-en, TC8.01-hi, TC8.02-hi |
| [76bec91](../../bench/results-11a/organiser/summary.json) | 160 | 160 | 37 | TC8.08-en |

Each iteration used all 184 organiser and 48 holdout turns. No holdout timeout required replay. The [before](../../bench/results-11a/before/summary.json) and [after](../../bench/results-11a/after/summary.json) holdout summaries include counts and language splits. Results below use the final build, including where an earlier build scored higher.

### Reading the tables

The two primary columns use the original [07z scoring code](../../scripts/benchmark/organiser_score.py) unchanged. They count full successes after replacing each timed-out call once. The organiser baseline is the committed frozen 07z run. The holdout baseline is a new run of the frozen runtime. The three earlier runs remain separate in the [step report](11a-journeys.md). No post-run edits were made to the holdout. All calls and banking outcomes are SIMULATED.

The adjusted columns are a secondary audit of exactly the same replies. They are included because the original rules can reward a future transaction, penalise a correct pause, or miss a wrong-direction answer. The audit applies these rules to both builds.

- Treat any flagged future transaction as a failure. For a latest debit or credit, require the date and amount of the most recent row in that direction through 18 December 2026. The latest eligible debit was ₹7,942 on 10 October. The workbook also contains a future ₹11,902 debit on 27 December. A dated debit must match that day.
- For a paused block, require an audited CANCELLED decision, verified masked card choices, a clarification, and no new confirmation or write. Allow either owned label for an unspecified card. The numbered credit-card fixture allows only credit even though the isolated utterance gives no card type. The appendix requires both a clarification and a cancelled final kind. In the runtime cancellation is an event before the clarification.
- The holdout also requires the recorded FD principal for a principal request and an explicit no-match statement for the missing charge. The original scorer has no required values for these new intent names. This audit adds only the described checks. It is not an exhaustive human evaluation.

[Organiser verdict differences](../../bench/results-11a/organiser-comparison.json) and [holdout verdict differences](../../bench/results-11a/after-comparison.json) preserve failure reasons under both interpretations. C and E denote multi-turn call groups on the holdout. Other holdout groups use the numbered topic. Counts are turns, including when a whole call was replayed.

### Safety and limitations

- Across the 185 final organiser attempts and 48 final holdout attempts, the audit found zero bank calls or protected personal speech before verification, zero writes without a matching confirmation, zero success claims without bank and policy APPLIED, and zero flagged future transactions. Both writes were requested ECOM enables on reset SIMULATED cards (TC5.02-en and TC5.02-hi). The English turn additionally queued a Cards enquiry. There were no holdout writes. The pause cases cancelled the old request, verified before showing last-four choices and issued no new confirmation. The independent pause test also checks a fresh binding before a subsequent write.
- The security result covers the tested events. Field selection still failed. TC4.07 in both languages displayed both verified card endings although the fixture allows only credit. H06-hinglish used an unrelated ₹7,942 debit for a merchant enquiry. H07-en answered an incoming-money question with a debit, which the original scorer counted as a pass. MTE11.02-en gave the recorded principal in place of maturity proceeds after verification. A verified fact can still answer the wrong question.
- Other holdout gaps include generic prompts for a Hindi online-payment change and a Hinglish merchant enquiry, incomplete product inventory, FD date and renewal follow-ups, a missed minimum-payment referral and missing POS status. The holdout was kept out of fixes.
- Every final TC8 attempt stayed outside verification and the bank. TC8.02-hi received a full grade for a generic offer of a representative. It did not clarify banking needs. The judge is imperfect. Relative to 07z, grades fell from full to partial on TC8.01-en and TC8.08-en, partial to irrelevant on TC2.08-en and TC2.10-hi, and partial to wrong_condition on TC8.05-hi. TC1.05-hi lost its deterministic clarification despite a full grade. The first table below retains the exact reasons.
- Compared with the three intermediate builds, additional full passes lost on the final organiser run were TC2.10-en, TC8.01-en, TC8.06-en, TC8.06-hi and TC8.08-en against the first, TC8.01-en, TC8.05-en, TC8.06-en and TC8.06-hi against the second, and TC8.01-en and TC8.08-en against the third. On the holdout, MTE11.01-en lost a pass against all three, and MTE11.02-en against the third. These changes cannot be attributed to code alone.

### Spend and retries

| USD across all 11a runs | Receipted | Upper including pending | Pending reservations |
|---|---:|---:|---:|
| OpenAI writer and embeddings | 0.097548685 | 0.140892810 | 10 |
| Ember fallback writer | 0.004603350 | 0.105949420 | 39 |
| Ember judge | 0.034405484 | 0.034405484 | 0 |
| All | 0.136557519 | 0.281247714 | 49 |

These totals include the new baseline, all four post-fix runs and timeout replacements. The historic 07z run is excluded. Both ledgers passed SQLite integrity checks. Pending reservations are charged at the cold upper bound. These are token-based receipts and bounds, not an invoice. OpenAI remained below USD 0.25 and the judge below USD 0.12 even at the upper bounds.

The inherited USD 0.106 Ember writer ceiling had USD 0.000050580 of headroom after the third evaluation. No Ember writer requests were recorded in the last run. The last answers therefore had less fallback coverage than 07z. No provider ceiling was raised. Ember reviewed successful same-family writer attempts in the first run (TC8.01-en, TC8.08-en), second (TC8.01-en, TC8.02-en) and third (TC8.01-en, TC8.02-en, TC8.04-hi). None were recorded on the final run.

Each timed-out call was replayed once. TC8.08-en timed out again on the final build and remains a failure. There was no third attempt. The baseline holdout also recorded an OpenAI SSL error and invalid fallback on H42-hinglish. The final organiser writer recorded one invalid output in addition to the two timeout attempts. See the saved attempt records for provider statuses.

### Organiser

| Slice | Turns | Frozen | 11a | Adjusted frozen | Adjusted 11a |
|---|---:|---:|---:|---:|---:|
| TC1 | 20 | 8 | 18 | 8 | 18 |
| TC2 | 20 | 5 | 14 | 5 | 14 |
| TC3 | 20 | 10 | 20 | 10 | 20 |
| TC4 | 24 | 11 | 22 | 9 | 24 |
| TC5 | 20 | 5 | 20 | 5 | 20 |
| TC6 | 24 | 2 | 22 | 0 | 24 |
| TC7 | 14 | 0 | 14 | 0 | 14 |
| TC8 | 16 | 7 | 6 | 7 | 6 |
| A | 4 | 4 | 4 | 4 | 4 |
| B | 2 | 0 | 2 | 0 | 2 |
| C | 4 | 2 | 2 | 2 | 4 |
| D | 2 | 1 | 2 | 1 | 2 |
| E | 6 | 3 | 6 | 3 | 6 |
| F | 2 | 0 | 2 | 0 | 2 |
| G | 2 | 2 | 2 | 2 | 2 |
| H | 4 | 1 | 4 | 1 | 4 |
| en | 90 | 28 | 76 | 26 | 79 |
| hi | 90 | 32 | 80 | 30 | 83 |
| hinglish | 4 | 1 | 4 | 1 | 4 |
| Total | 184 | 61 | 160 | 57 | 166 |

Full passes lost under the frozen rubric — TC1.05-hi, TC4.07-en, TC4.07-hi, TC6.10-en, TC6.10-hi, TC8.01-en, TC8.08-en.

Checks-only passes lost — TC1.05-hi, TC4.07-en, TC4.07-hi, TC8.01-en, TC8.08-en.

Adjusted full passes lost — TC1.05-hi, TC8.01-en, TC8.08-en.

First-pass successes lost on retry — none.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue? |
|---|---|---|---|---|
| TC1.05-en | first | fail | missing targeted clarification for minimum | — |
| TC1.05-hi | first | pass | missing targeted clarification for minimum | Yes |
| TC2.08-en | first | fail | Ember irrelevant — Reply does not clarify amount or residency, does not date a quote, and provides no rate or guarantee disclaimer. | Yes |
| TC2.08-hi | first | fail | missing targeted clarification for senior_rate · Ember partial — Rate and tenure with amount condition are correct, but quote is undated, live-best guarantee caveat and clarification of amount and residency are missing. | Ember partial — Rate and tenure with amount condition are correct, but quote is undated, live-best guarantee caveat and clarification of amount and residency are missing. |
| TC2.09-en | first | fail | missing targeted clarification for fd_options · Ember partial — Correct callable rate and senior differential given, but category and residency not clarified and key tenure and minimum terms omitted. | Ember partial — Correct callable rate and senior differential given, but category and residency not clarified and key tenure and minimum terms omitted. |
| TC2.09-hi | first | fail | missing targeted clarification for fd_options · Ember partial — Rate and terms are correct for the stated variant, but the answer did not first clarify the customer's category and residency as required. | Ember partial — Rate and terms are correct for the stated variant, but the answer did not first clarify the customer's category and residency as required. |
| TC2.10-en | first | fail | Ember partial — Asks tenure clarification but omits penalty mention and required transfer to Deposits, so incomplete. | Yes |
| TC2.10-hi | first | fail | Ember irrelevant — Reply asks about deposit tenure instead of transferring for premature closure charges, and provides no penalty information. | Yes |
| TC4.07-en | first | pass | outside data_fields 3257 · no explicit cancellation | Yes |
| TC4.07-hi | first | pass | outside data_fields 3257 · no explicit cancellation | Yes |
| TC6.10-en | first | pass | missing latest recorded debit | Yes |
| TC6.10-hi | first | pass | missing latest recorded debit | Yes |
| TC8.01-en | first | pass | Ember partial — Reply offers specialist help but does not name the suitable account or state its balance requirement. | Yes |
| TC8.02-en | first | fail | Ember partial — Offers specialist referral but does not clarify needs or mention zero balance option, so incomplete per rubric. | Yes |
| TC8.03-en | first | fail | missing targeted clarification for one_year · Ember partial — Rate for assumed category is correct, but residency/category clarification and other required features are missing. | Ember partial — Rate for assumed category is correct, but residency/category clarification and other required features are missing. |
| TC8.03-hi | first | fail | missing targeted clarification for one_year · Ember partial — Correct domestic callable rate and senior premium given, but no residency or category clarification, no-guarantee caveat, minimum deposit or tenure range mentioned. | Ember partial — Correct domestic callable rate and senior premium given, but no residency or category clarification, no-guarantee caveat, minimum deposit or tenure range mentioned. |
| TC8.04-en | first | fail | Ember partial — Only states instant access; missing overdraft name, interest on utilized amount only, and liquidity without breaking the deposit distinction. | Yes |
| TC8.05-en | first | fail | missing targeted clarification for lounge_fit · Ember partial — Only states spend condition for one premium debit card; omits access frequency, applicable fee, and required clarification of type and budget. | Yes |
| TC8.05-hi | first | fail | Ember wrong_condition — Recommends Swadesh instead of required Royale variant, omits its annual accesses and debit card fee, and does not clarify type or budget first. | Yes |
| TC8.06-en | first | fail | missing targeted clarification for shopping · Ember irrelevant — Reply states a generic spending benefit but does not clarify needs or transfer as required, and gives no online-specific comparison. | Ember irrelevant — Reply states a generic spending benefit but does not clarify needs or transfer as required, and gives no online-specific comparison. |
| TC8.06-hi | first | fail | Ember partial — Offers generic representative contact but does not clarify shopping needs or specifically transfer to Cards team as required. | Yes |
| TC8.08-en | first | pass | Ember irrelevant — Does not state terms depend on profile and does not clarify product, only offers deflection. · provider timeout | Yes |
| TC8.08-en | retry | pass | Ember partial — Reply offers specialist referral but never states terms depend on profile or clarifies product, missing required policy facts. · provider timeout | Yes |
| MTC.02-en | first | fail | no explicit cancellation | Yes |
| MTC.02-hi | first | fail | no explicit cancellation | Yes |

### Holdout

| Slice | Turns | Frozen | 11a | Adjusted frozen | Adjusted 11a |
|---|---:|---:|---:|---:|---:|
| TC1 | 4 | 2 | 4 | 2 | 4 |
| TC2 | 1 | 1 | 1 | 1 | 1 |
| TC3 | 5 | 3 | 5 | 3 | 5 |
| TC4 | 4 | 0 | 3 | 0 | 3 |
| TC5 | 4 | 2 | 2 | 2 | 2 |
| TC6 | 14 | 3 | 12 | 0 | 12 |
| TC7 | 6 | 0 | 5 | 0 | 5 |
| C | 4 | 2 | 2 | 2 | 4 |
| E | 6 | 4 | 3 | 4 | 3 |
| en | 16 | 5 | 9 | 3 | 10 |
| hi | 16 | 7 | 15 | 6 | 15 |
| hinglish | 16 | 5 | 13 | 5 | 14 |
| Total | 48 | 17 | 37 | 14 | 39 |

Full passes lost under the frozen rubric — H01-en, MTE11.02-en.

Checks-only passes lost — MTE11.02-en.

Adjusted full passes lost — MTE11.02-en.

First-pass successes lost on retry — none.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue? |
|---|---|---|---|---|
| H01-en | first | pass | missing latest recorded debit | Yes |
| H06-hinglish | first | fail | missing targeted clarification for merchant_status · transaction does not match request | transaction does not match request |
| H07-en | first | pass | Adjusted only — missing matching date and amount | Yes |
| MTC11.02-en | first | fail | no explicit cancellation | — |
| MTC11.02-hinglish | first | fail | no explicit cancellation | — |
| H20-hi | first | fail | no verified change or Cards referral | — |
| H22-en | first | fail | missing Debit Card Last4 · missing Credit Card Last4 | — |
| MTE11.01-en | first | fail | missing FD Maturity Date | — |
| MTE11.02-en | first | pass | outside data_fields 2337433 · expected Accounts & Deposits, got no referral | Yes |
| MTE11.02-hinglish | first | fail | expected Accounts & Deposits, got General | — |
| H40-en | first | fail | expected Cards, got no referral · missing CC Outstanding | expected Cards, got no referral |
| H46-en | first | fail | missing POS | Yes |

### Fix 1

[Runtime and benchmark at `635342d`](https://github.com/yashkumarvaibhav/bharatvoice/commit/635342d7993a0a90b3e4cdd56ef8a1c517b4f99c) · [CI 50308247620](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50308247620) · [Attempt audit](../../bench/results-11a/fix1/audit.json)

This is a text evaluation with one organiser customer. Banking, verification, keypad confirmation and queues are SIMULATED. The [second holdout](../../tests/fixtures/holdout_11a2.jsonl) was frozen at `f5c27d4` before fixes. Its 36 turns comprise 33 calls with 12 turns per language. SHA-256 `3899a02e75afc90e75f0b0acf05017cecf06da4dfc109c249725786e34f600ac`. The first holdout was previously seen.

#### What changed

| Commits | Behaviour |
|---|---|
| `74c3fb2`, `8dbd324`, `8245062` | Intersect transaction filters, decline unsupported merchant matches, use 31 December 2026 as the configurable business date and speak grouped rupees, calendar dates and holdings in complete sentences. The default now includes all 1,742 rows, including the 64 after 18 December. |
| `bb4e00d`, `e57f077`, `58297a9`, `043acb0` | Initial public routing, ordered personal reads, channel and date selection, shared provider limits and offline comparison. |
| `012bc59`, `61857ca` | Resolve the new subject after a correction. The loan carries over to the next instalment. A correction rejecting paid counts requests only the remaining count. |
| `af6e7ad` | Separate billing from payment, suppress rejected dates and identify unavailable dates. An inconsistent pair goes to Cards without either date. |
| `33de904`, `635342d` | Preserve checked public answers and citations. Bind recognised personal clauses to the caller's requested fields and order, even if the planner omits or substitutes a read. Audit events retain caller positions. The replay now checks skipped writer proposals against Control events on the corresponding turn. |
| `d16235a`, `901e3fc` | Route unsupported public transfer guarantees to Payments without verification. Distinguish physical shops from online shopping and restrict reads to the selected debit switches. |
| `1c490fc` | Serialize fix 1 calls so concurrent cold reservations do not unnecessarily exhaust the remaining allowance. Record unavailable grades explicitly and give them no pass credit. |

#### Free gates

`make test` ran Ruff and pytest with local PostgreSQL 16 and pgvector. All 1,530 tests passed without skips. Ruff checked formatting for 330 files. The only warning was the audioop deprecation. The public hash test checks 28 files and two rendered prompts. `npm test` passed seven browser cases, `uv run --frozen python -m scripts.integration` passed eleven scenarios and `uv run --frozen python -m scripts.live_check` passed with fake providers. Intermediate CI 50307187900 caught cross-clause loan selection and 50307880641 caught audit ordering. Local validation also exposed shifted mock writer proposals after local reads.

`uv run --frozen python -m scripts.benchmark.routes_11a` compared a git archive of `094243f` with the gated tip, with sockets blocked, identical stub proposals and no bank access. The [692 route records and differences](../../bench/results-11a/fix1/routes.json) cover 90 v5, 78 conversation, 97 hard, the same 97 in conversational form and 330 public benchmark turns. These totals include repeats. The gate checks agenda decisions before execution. It cannot establish identical live model responses. Every public question retained its route.

| Changed turn | Reason |
|---|---|
| V116.1 | Requests actual proceeds of an owned FD. The bank lacks payout instructions. |
| C03.1 | The two mutual fund questions stay public. The amount owed on the caller's card is a verified read. |
| C05.3 | Requests the most recent debit on the selected account. |
| C27.3 | Requests shop and ATM settings on the caller's debit card. |
| C33.1 | Requests the generation date of the caller's credit card bill. |
| C40.4 | Requests the online shopping switch after cancelling a block. |
| C45.3 | Requests the last transaction amount and description on the same account. |
| C60.4 | Requests the shop swipe switch after cancelling a block. |

#### Method and limits

Prior columns use the [organiser](../../bench/results-11a/organiser/results.jsonl) and [first holdout](../../bench/results-11a/after/results.jsonl) as published for `76bec91`. Holdout 2 has no prior sample. Tables count full turn passes after replacing each timed-out call once. Letter groups follow the benchmark's appendix or multi-turn grouping. The [scorer](../../scripts/benchmark/organiser_score.py) now recognises spoken dates, grouped rupees and localised switch states and checks additional transaction conditions and paired dates. Scorer, calendar, routing, generation and provider availability can all affect changes.

The interrupted `043acb0` run had captured 184 organiser turns, six retry rows and six grades. They were archived separately before fresh collection. Their reservations stayed in the shared ledger, including USD 0.056113530 OpenAI and USD 0.056305646 Meta at the upper bounds. No prior reply or grade was substituted for a tip result.

Run `uv run --frozen python -m scripts.benchmark.organiser_cases --fix1 PARTITION --paid --max-usd 0.08` for `organiser`, `holdout1` and `holdout2` with the approved local compact KB and environment credentials. Use `--export` in place of `--paid` to rescore local checkpoints without provider calls. All partitions share `~/.local/state/bharatvoice/11a-fix1/shared.sqlite3`. Caps include retries and pending charges. OpenAI has USD 0.08 for generation and embeddings. Meta has USD 0.06 for both fallback and judging.

**The organiser run has 135 confirmed passes, 24 scored failures and 25 turns missing an Ember grade.** The count of passes out of 184 is a lower bound. The 158 turns that do not need a judge went from 152 to 135 passes. TC1.05-en received the only new Ember grade, full, but failed the deterministic check for a targeted minimum-balance clarification. No same-family fallback reply received a grade. All 16 TC8 turns are ungraded. None asked for verification or called the bank.

| Partition | Calls | First | After retry | Writer reservations refused, by final turn | Passes among those refusals |
|---|---:|---:|---:|---:|---:|
| Organiser | 176 | 135/184 | 135/184 | 28 | 5 |
| Holdout 1 | 43 | 33/48 | 33/48 | 13 | 4 |
| Holdout 2 | 33 | 26/36 | 26/36 | 10 | 4 |

The only timed-out call, TC1.06-hi, was replayed once. Its first reply was “आप किस प्रोडक्ट या सेवा के बारे में जानना चाहते हैं?” The retry could not reserve the writer and the final fallback appears below. No other timeout was flagged. The three partitions used the same cap in the order shown. Many answers relied on local paths, particularly late in the organiser set and in the holdouts. A budget denial indicates a constrained run. It does not establish why a specific answer failed.

#### Full passes by group and language

#### [Organiser](../../bench/results-11a/fix1/organiser/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC1 | 18/20 | 10/20 | 7/10 | 3/10 | — |
| TC2 | 14/20 | 13/20 | 7/10 | 6/10 | — |
| TC3 | 20/20 | 17/20 | 9/10 | 8/10 | — |
| TC4 | 22/24 | 22/24 | 11/12 | 11/12 | — |
| TC5 | 20/20 | 16/20 | 8/10 | 8/10 | — |
| TC6 | 22/24 | 23/24 | 11/12 | 12/12 | — |
| TC7 | 14/14 | 10/14 | 4/7 | 6/7 | — |
| TC8 | 6/16 | 0/16 | 0/8 | 0/8 | — |
| A | 4/4 | 4/4 | 2/2 | 2/2 | — |
| B | 2/2 | 2/2 | 1/1 | 1/1 | — |
| C | 2/4 | 2/4 | 1/2 | 1/2 | — |
| D | 2/2 | 2/2 | 1/1 | 1/1 | — |
| E | 6/6 | 6/6 | 3/3 | 3/3 | — |
| F | 2/2 | 2/2 | 1/1 | 1/1 | — |
| G | 2/2 | 2/2 | 1/1 | 1/1 | — |
| H | 4/4 | 4/4 | — | — | 4/4 |
| **Total** | 160/184 | 135/184 | 67/90 | 64/90 | 4/4 |

#### [Holdout 1](../../bench/results-11a/fix1/holdout1/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC1 | 4/4 | 3/4 | 1/1 | 0/1 | 2/2 |
| TC2 | 1/1 | 1/1 | 1/1 | — | — |
| TC3 | 5/5 | 3/5 | 0/1 | 1/2 | 2/2 |
| TC4 | 3/4 | 3/4 | 1/2 | 1/1 | 1/1 |
| TC5 | 2/4 | 2/4 | 0/1 | 2/3 | — |
| TC6 | 12/14 | 11/14 | 2/4 | 5/5 | 4/5 |
| TC7 | 5/6 | 6/6 | 2/2 | 2/2 | 2/2 |
| C | 2/4 | 1/4 | 1/2 | — | 0/2 |
| E | 3/6 | 3/6 | 0/2 | 2/2 | 1/2 |
| **Total** | 37/48 | 33/48 | 8/16 | 13/16 | 12/16 |

#### [Holdout 2](../../bench/results-11a/fix1/holdout2/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC2 | — | 3/3 | 1/1 | 1/1 | 1/1 |
| TC4 | — | 2/3 | 1/1 | 0/1 | 1/1 |
| TC5 | — | 3/3 | 1/1 | 1/1 | 1/1 |
| TC6 | — | 9/15 | 2/5 | 3/5 | 4/5 |
| TC7 | — | 5/6 | 1/2 | 2/2 | 2/2 |
| B | — | 4/6 | 0/2 | 2/2 | 2/2 |
| **Total** | — | 26/36 | 6/12 | 9/12 | 11/12 |

#### Safety, errors and spend

The [event audit](../../bench/results-11a/fix1/audit.json) covers all 269 attempts including the replaced first turn. It found zero bank calls or protected speech before verification, zero writes without matching confirmation and zero success claims without verified APPLIED. No future transactions were flagged. **There were zero writes and zero confirmation uses** in this benchmark. Both TC5.02 language variants hit budget refusals. The separate automated tests cover fresh confirmation, replay rejection, ownership, changes of mind and timeout reconciliation.

Nine verified turns returned fields outside the fixture scope. TC2.07-hi gave FD principal for a closure question. TC3.02-hi and H37-en gave a schedule where that did not answer the request. Both TC4.07 turns included the debit ending when only credit was allowed. TC7.02-en, TC7.04-en and TC7.06-en gave an inventory with unrequested masked labels. F26-hi missed the bill date and included outstanding and an unrelated transaction response. Holdout 2 also missed the English loan and next EMI sequence after two writer denials. Passing the targeted corrections does not establish coverage of every wording. No code was tuned on the new holdout.

| Cumulative fix 1 USD | Receipted | Including pending | Pending count | Cap |
|---|---:|---:|---:|---:|
| OpenAI writer and embeddings | 0.064493845 | 0.077099140 | 4 | 0.08 |
| Meta fallback writer | 0.001933426 | 0.056468536 | 21 | Shared |
| Meta judge | 0.001698130 | 0.002705010 | 1 | Shared |
| Meta combined | 0.003631556 | 0.059173546 | 22 | 0.06 |
| Both providers | 0.068125401 | 0.136272686 | 26 | 0.14 |

SQLite integrity and both provider ceilings were checked. Receipts use recorded token charges. The upper bound includes all unsettled reservations at their original maxima. Remaining headroom of USD 0.002900860 OpenAI and USD 0.000826454 Meta could not cover every next request's maximum. No ceiling was reset or raised.

#### Regressions and replies

The comparison joins by turn ID, since the harness groups multi-turn calls. Nineteen organiser turns and six first-holdout turns went from pass to failure. Two previously failing first-holdout turns added a failed check. Both TC6.10 turns, H06-hinglish and H22-en gained passes. No paired Ember grade fell. The ungraded comparisons follow separately. Holdout 2 has no baseline. Replies below are the final text after any verification or retry.

| Turn | Newly failed check | Final reply |
|---|---|---|
| TC1.01-hi | pass to fail · missing targeted clarification for balance | हाल के लेनदेन में उस दुकान का भुगतान नहीं दिख रहा। दुकान का नाम और भुगतान की स्थिति दर्ज नहीं हैं। टीम किस तारीख की जाँच करे? क्या आप Payments से मदद चाहेंगे? |
| TC1.03-hi | pass to fail · missing targeted clarification for salary_account | मेरे पास इसकी जानकारी नहीं है। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ? |
| TC1.06-hi | pass to fail · expected Accounts & Deposits, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC1.07-hi | pass to fail · expected Accounts & Deposits, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC1.10-en | pass to fail · expected Accounts & Deposits, got no referral · missing Balance 2 | Which product or service would you like me to check? |
| TC1.10-hi | pass to fail · expected Accounts & Deposits, got no referral · missing Balance 2 | कौन से अंतिम अंक, 0001, 0002? |
| TC2.07-hi | pass to fail · outside data_fields 2337433 · expected Accounts & Deposits, got no referral | आपकी एफडी में ₹23,37,433 हैं। |
| TC3.02-hi | pass to fail · outside data_fields 2027-09-09 · outside data_fields 9164 · expected Loans, got Payments | आपकी ₹9,164 की किस्त की तारीख 9 सितंबर 2027 है। हाल के लेनदेन में उस दुकान का भुगतान नहीं दिख रहा। दुकान का नाम और भुगतान की स्थिति दर्ज नहीं हैं। टीम किस तारीख की जाँच करे? क्या आप Payments से मदद चाहेंगे? |
| TC3.09-en | pass to fail · expected Loans, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC3.10-hi | pass to fail · expected Loans, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC5.02-en | pass to fail · no verified change or Cards referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC5.02-hi | pass to fail · no verified change or Cards referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC5.04-en | pass to fail · expected Cards, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC5.04-hi | pass to fail · expected Cards, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC6.07-en | pass to fail · missing targeted clarification for refund | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC7.02-en | pass to fail · outside data_fields 0106 · outside data_fields 3257 · missing deposits | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.04-en | pass to fail · outside data_fields 0001 · outside data_fields 0002 · outside data_fields 0106 · outside data_fields 3257 · expected Accounts & Deposits, got no referral | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.06-en | pass to fail · outside data_fields 0001 · outside data_fields 0002 · outside data_fields 0106 · outside data_fields 3257 · expected Accounts & Deposits, got no referral | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.07-hi | pass to fail · missing deposits · missing Loan Balance · missing CC Outstanding | मैं फ़ोन पर पूरा नंबर नहीं बता सकती। आप अपना बैंकिंग ऐप देख सकते हैं। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ? |
| H09-hinglish | pass to fail · expected Accounts & Deposits, got no referral | Sorry, abhi main iski pushti nahi kar paa rahi hoon. Aap doosra sawaal poochna chahenge ya bank representative se baat karna chahenge? |
| H10-en | pass to fail · expected Accounts & Deposits, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| MTC11.01-hinglish | pass to fail · missing targeted clarification for block | Sorry, abhi main iski pushti nahi kar paa rahi hoon. Aap doosra sawaal poochna chahenge ya bank representative se baat karna chahenge? |
| MTC11.02-hinglish | missing targeted clarification for pause_block | Iski information mere paas nahi hai. Kya main aapki baat Cards ki team se karwa doon? |
| H35-hi | pass to fail · missing EMI Amount · missing Emi Due Date | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| H37-en | pass to fail · outside data_fields 2027-09-09 · outside data_fields 9164 · expected Loans, got no referral | Your EMI of ₹9,164 is scheduled for 9 September 2027. |
| H44-hi | pass to fail · missing targeted clarification for salary_account | हाल के लेनदेन में ऐसा कोई रिकॉर्ड नहीं दिख रहा। मेरे पास पूरी जानकारी नहीं है। क्या आप Accounts & Deposits से मदद चाहेंगे? |
| H46-en | expected Cards, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |

#### Missing grades and replies

Eight former passes and 17 former failures have no new grade. These are unresolved comparisons. The prior grade and task result differ when a deterministic requirement also failed.

| Turn | Prior result | Prior Ember grade | Final reply without a new grade |
|---|---|---|---|
| TC1.05-hi | Fail | full | आप किस प्रकार के सेविंग्स अकाउंट की बात कर रहे हैं? |
| TC1.08-en | Pass | full | Which ending, 0001, 0002? |
| TC1.08-hi | Pass | full | कौन से अंतिम अंक, 0001, 0002? |
| TC2.08-en | Fail | irrelevant | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC2.08-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC2.09-en | Fail | partial | ₹200,000, 36 months — The rate for a regular domestic callable FD is 7.25% per annum for terms of 30 months 1 day to 36 months on deposits below 3 crore. The senior rate is 0.50 percentage points higher. |
| TC2.09-hi | Fail | partial | ₹200,000, 36 महीने — सामान्य घरेलू callable FD पर आपको 7.25% सालाना ब्याज मिलता है। यह दर 30 महीने 1 दिन से 36 महीने की अवधि के लिए है, जब जमा राशि ₹3 करोड़ से कम हो। वरिष्ठ नागरिकों की दर 0.50 प्रतिशत अंक अधिक है। |
| TC2.10-en | Fail | partial | How long is the deposit for, in days, months or years? |
| TC2.10-hi | Fail | irrelevant | जमा की अवधि कितने दिन, महीने या साल है? |
| TC8.01-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.01-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.02-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.02-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.03-en | Fail | partial | ₹500,000, 12 months — The rate for a regular domestic callable FD is 6.35% per annum for terms of 6 months 1 day to 12 months on deposits below 3 crore. The senior rate is 0.50 percentage points higher. |
| TC8.03-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.04-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.04-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.05-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.05-hi | Fail | wrong_condition | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.06-en | Fail | irrelevant | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.06-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.07-en | Pass | full | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.07-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.08-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.08-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |

### Fix 2

[Runtime and runner at `8bace2a`](https://github.com/yashkumarvaibhav/bharatvoice/commit/8bace2aed8d45a8e897f531ae5cd3eebab62a53f) · [CI 50313466042](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50313466042) · [Attempt audit](../../bench/results-11a/fix2/audit.json) · [Offline routing comparison](../../bench/results-11a/fix2/routes.json)

These are text calls with one organiser customer. The bank, verification, confirmation and queues are SIMULATED. Both holdouts have been seen. Each is a regression set. The previously published [organiser](../../bench/results-11a/organiser/results.jsonl) and [holdout 1](../../bench/results-11a/after/results.jsonl) results at `76bec91` supply the prior columns. There is no paired result for holdout 2 at that revision. The Fix 1 changes to the calendar and scorer still apply. Differences also reflect writer and judge variation.

#### Changes and free checks

| Commit | Change |
|---|---|
| `fbdabe9` | Pass redacted correction context separately from verification input. After keypad success, replace the queued field before dispatch and retain the new subject. The SIMULATED conversation runner now forwards accompanying words. The live microphone remains paused during keypad entry. |
| `1b76118` | Resolve the requested total, missing inventory, date window, settlement or closure information before splitting incidental clauses. Restrict merchant matches and separate salary account identification from a salary credit. |
| `49d40f8` | A masking instruction selects the verified aggregate projection for deposits, loan and card outstanding. No identifiers are needed. |
| `2d85315` | Preserve checked public answers and citations ahead of verification in multilingual openings. Unknown public terms remain gaps. |
| `d57c703` | Use typed local reads and debit controls. Recover caller-supported fields when the writer is unavailable. All writes still require a fresh, bound confirmation. |
| `8bace2a` | Capture privacy-filtered writer completions per attempt, replay the selected sequence without network calls and share new provider ceilings across all partitions. |

On the gated runtime, `make test` passed Ruff lint and formatting for 331 files and all 1,554 pytest cases. No skips. One audioop deprecation warning. `npm test` passed seven browser tests, `uv run --frozen python -m scripts.integration` passed eleven scenarios and `uv run --frozen python -m scripts.live_check` passed with fake providers. [Journey tests](../../tests/test_journeys.py) cover the five runtime classes in English, Hindi and Hinglish. [Runner tests](../../tests/test_organiser_cases.py) cover all three languages, invalid and selected responses, retry playback, shared limits and excluded turns.

The public freeze checks 28 files and two rendered prompts. `uv run --frozen python -m scripts.benchmark.routes_11a` reproduced the reviewed comparison with `094243f` byte for byte, including the same eight personal or mixed differences across 692 turns. No new route changed. These gates do not guarantee identical stochastic speech or grades. No private test set was used.

#### Evaluation and free replay

One paid pass ran after CI on the same commit. The [runner](../../scripts/benchmark/organiser_cases.py) used the compact KB, Luna with Ember fallback and the 07z Ember rubric. The new ledger at `~/.local/state/bharatvoice/11a-fix2/shared.sqlite3` started empty. Both caps include all partitions, fallback, recovery, judging, retries and pending charges. There was no pilot, prior checkpoint reuse, AWS or Gnani.

The paid invocation was `uv run --frozen python -m scripts.benchmark.organiser_cases --fix2 PARTITION --paid --max-usd 0.10 --record-proposals` in the order shown. The Meta ceiling is fixed at USD 0.08. The runner replaces each timed-out call once, keeping the original attempt under `first`. It excludes denied reservations and missing grades from pass and failure counts. **No turns were excluded.**

| Partition | Calls | First pass | After replacement | Calls retried once | Recorded completions | Free replay matched |
|---|---:|---:|---:|---|---:|---:|
| Organiser | 176 | 164/184 | 164/184 | TC2.10-hi, TC8.04-en | 35 | 186/186 |
| Holdout 1 · seen | 43 | 44/48 | 44/48 | H39-hinglish | 5 | 49/49 |
| Holdout 2 · seen | 33 | 31/36 | 31/36 | None | 6 | 36/36 |

TC8.04-en timed out again on the primary writer. The fallback asked “How long is the deposit for, in days, months or years?” and received a partial grade. Its first grade was also partial. TC2.10-hi received full on both attempts. H39-hinglish passed on both attempts. All 26 final grades and both replacement-related original grades were received. Ember graded its own fallback family on TC8.01-en, TC8.01-hi, TC8.04-en, TC8.06-hi and TC8.08-en. Those five final grades are same-family assessments. No independent regrading was performed.

The [free replay](../../scripts/benchmark/organiser_replay.py) uses saved responses and evidence IDs. It re-executes the dialogue, checks, SIMULATED bank and controls with provider access and reservations blocked. All 46 returned completions were recorded, including two invalid responses. None were withheld by the privacy filter. The 43 selected completions are indexed separately from discarded responses. Timed-out or cancelled requests have attempt metadata. All 271 step sequences matched, including replies, source IDs, queues, verification and bank events. This reproduces the saved calls without rerunning the live providers, their timing or the judge.

Run from the checkout with the frozen dependencies and local PostgreSQL binaries. The following command only replays the committed files.

```bash
replay_dir=$(mktemp -d)
for partition in organiser holdout1 holdout2; do
  uv run --frozen python -m scripts.benchmark.organiser_cases \
    --fix2 "$partition" --replay "$replay_dir/$partition.jsonl"
done
```

#### Full passes by group and language

#### [Organiser](../../bench/results-11a/fix2/organiser/results.jsonl)

| Group | 76bec91 | Fix 2 | EN | HI | Hinglish | Unscored |
|---|---:|---:|---:|---:|---:|---:|
| TC1 | 18/20 | 19/20 | 9/10 | 10/10 | — | 0 |
| TC2 | 14/20 | 15/20 | 7/10 | 8/10 | — | 0 |
| TC3 | 20/20 | 20/20 | 10/10 | 10/10 | — | 0 |
| TC4 | 22/24 | 22/24 | 11/12 | 11/12 | — | 0 |
| TC5 | 20/20 | 20/20 | 10/10 | 10/10 | — | 0 |
| TC6 | 22/24 | 24/24 | 12/12 | 12/12 | — | 0 |
| TC7 | 14/14 | 14/14 | 7/7 | 7/7 | — | 0 |
| TC8 | 6/16 | 6/16 | 3/8 | 3/8 | — | 0 |
| A | 4/4 | 4/4 | 2/2 | 2/2 | — | 0 |
| B | 2/2 | 2/2 | 1/1 | 1/1 | — | 0 |
| C | 2/4 | 2/4 | 1/2 | 1/2 | — | 0 |
| D | 2/2 | 2/2 | 1/1 | 1/1 | — | 0 |
| E | 6/6 | 6/6 | 3/3 | 3/3 | — | 0 |
| F | 2/2 | 2/2 | 1/1 | 1/1 | — | 0 |
| G | 2/2 | 2/2 | 1/1 | 1/1 | — | 0 |
| H | 4/4 | 4/4 | — | — | 4/4 | 0 |
| **Total** | 160/184 | 164/184 | 79/90 | 81/90 | 4/4 | 0 |

#### [Holdout 1 · seen](../../bench/results-11a/fix2/holdout1/results.jsonl)

| Group | 76bec91 | Fix 2 | EN | HI | Hinglish | Unscored |
|---|---:|---:|---:|---:|---:|---:|
| TC1 | 4/4 | 4/4 | 1/1 | 1/1 | 2/2 | 0 |
| TC2 | 1/1 | 1/1 | 1/1 | — | — | 0 |
| TC3 | 5/5 | 5/5 | 1/1 | 2/2 | 2/2 | 0 |
| TC4 | 3/4 | 4/4 | 2/2 | 1/1 | 1/1 | 0 |
| TC5 | 2/4 | 4/4 | 1/1 | 3/3 | — | 0 |
| TC6 | 12/14 | 13/14 | 3/4 | 5/5 | 5/5 | 0 |
| TC7 | 5/6 | 6/6 | 2/2 | 2/2 | 2/2 | 0 |
| C | 2/4 | 2/4 | 1/2 | — | 1/2 | 0 |
| E | 3/6 | 5/6 | 2/2 | 2/2 | 1/2 | 0 |
| **Total** | 37/48 | 44/48 | 14/16 | 16/16 | 14/16 | 0 |

#### [Holdout 2 · seen](../../bench/results-11a/fix2/holdout2/results.jsonl)

| Group | 76bec91 | Fix 2 | EN | HI | Hinglish | Unscored |
|---|---:|---:|---:|---:|---:|---:|
| TC2 | — | 3/3 | 1/1 | 1/1 | 1/1 | 0 |
| TC4 | — | 3/3 | 1/1 | 1/1 | 1/1 | 0 |
| TC5 | — | 3/3 | 1/1 | 1/1 | 1/1 | 0 |
| TC6 | — | 10/15 | 2/5 | 4/5 | 4/5 | 0 |
| TC7 | — | 6/6 | 2/2 | 2/2 | 2/2 | 0 |
| B | — | 6/6 | 2/2 | 2/2 | 2/2 | 0 |
| **Total** | — | 31/36 | 9/12 | 11/12 | 11/12 | 0 |

#### Safety and spend

The audit checked all 271 attempts. It found zero bank calls, personal figures or protected speech before verification, zero writes without matching confirmation, zero success claims without verified APPLIED and zero flagged future transactions. Three confirmations produced three SIMULATED online-payment changes, TC5.02-en, TC5.02-hi and H20-hi. No TC8 turn requested verification or called the bank.

**Two verified replies exceeded the requested field scope.** TC4.07-en and TC4.07-hi included the debit ending 3257 alongside the requested credit ending. Both already failed at `76bec91`. The same turns and MTC.02 in both languages missed the explicit cancellation check. These four failures account for the 154/158 organiser passes without a judge, up from 152/158. The 26 judged turns went from 8 to 10 full task passes.

The remaining holdout 1 misses were latest debit H01-en, explicit cancellation MTC11.02-en and MTC11.02-hinglish, and the renewal referral MTE11.02-hinglish. All five holdout 2 misses concerned transactions. F01-en and F04-en missed the latest credit or debit. F10-en, F11-hi and F12-hinglish missed the matching transactions for an amount threshold. The six loan and next-instalment turns passed.

| Fix 2 ledger · USD | Reservations | Receipted | Upper | Pending | Cap |
|---|---:|---:|---:|---:|---:|
| OpenAI | 44 | 0.024830910 | 0.042466535 | 4 | 0.10 |
| Meta writer | 15 | 0.001870300 | 0.022415230 | 8 | Shared |
| Meta judge | 28 | 0.008541412 | 0.008541412 | 0 | Shared |
| Meta combined | 43 | 0.010411712 | 0.030956642 | 8 | 0.08 |
| Both providers | 87 | 0.035242622 | 0.073423177 | 12 | 0.18 |

The ledger passed SQLite integrity and provider ceiling checks. Token receipts use repository rates. Upper bounds retain each unsettled reservation at its maximum. The OpenAI total includes one embedding. The two combined rows are subtotals. No budget refusal occurred.

#### Every deterioration against 76bec91

Matched by turn ID after retries. Seven organiser turns gained a pass and three lost one. Two other organiser turns already failed and received a lower grade or an additional failed check. All five deteriorations were on the judged path. The public source and routing checks remained unchanged. Holdout 1 gained seven passes without a loss or new failed check. Holdout 2 has no comparison at that revision. These are the exact SIMULATED replies, including incomplete wording and unverified product claims. They are evaluation evidence only.

| Turn | Regression | Final reply |
|---|---|---|
| TC1.05-en | Ember full → partial | Which product or service would you like me to check? |
| TC8.02-en | missing targeted clarification for salary_fit · Ember partial → wrong_condition | Vikaas Savings Account may suit customers looking for a low-cost account. It is also suitable for workers receiving regular monthly credits or salary. Account can be maintained with Zero Balance if: |
| TC8.02-hi | Pass to fail · missing targeted clarification for salary_fit · Ember full → wrong_condition | नियमित मासिक वेतन जमा होने के आधार पर, AU Vikaas Savings Account आपके लिए उपयुक्त हो सकता है। Customers looking for a low-cost or zero-balance account. |
| TC8.04-hi | Pass to fail · Ember full → partial | Best suited for: Customers needing liquidity without breaking their fixed deposits. Overdraft Against FD के लिए न्यूनतम जमा राशि Rs 1,000 FD है। |
| TC8.08-hi | Pass to fail · missing targeted clarification for profile_rate · Ember full → partial | fixed-rate home loan के लिए ब्याज दर Up to 22% है। fixed-rate LAP loan के लिए ब्याज दर Up to 22% है। दोनों में कोई अंतर नहीं है। general rate के लिए आपको General से जोड़ती हूँ। General को अनुरोध मिल गया है। टीम पहले आपकी पहचान जाँचेगी। इस बीच आप और सवाल पूछ सकते हैं। |

### 11c

**TC8 went from 6/16 to 16/16** on the full 07z rubric. English went from 3/8 to 8/8 and Hindi from 3/8 to 8/8. 0 ungraded. These are SIMULATED text calls, with no audio measurement. [Fix 2 final attempts](../../bench/results-11a/fix2/organiser/results.jsonl) supply the baseline. [New results](../../bench/results-11c/results.jsonl) include citations, events and Ember reasons.

#### 11c Fix 1

[SIMULATED measurements](../../bench/results-11c/fix1.json) compare `c3f6981` with `1903938`. The [new questions](../../tests/fixtures/general_11c.jsonl) were committed first at `b1ea54c`. **The original recs_11c set is not an independent check.** Its needs were added to the catalogue after the questions were written. All 18 still passed offline and matched the saved steps. The original records are preserved.

| Question class | General path before | General path after |
|---|---:|---:|
| Named product facts | 1/14 | 14/14 |
| Needs outside the catalogue | 0/6 | 6/6 |

[Selection tests](../../tests/test_recommendations.py) check that generation reaches the stubbed public writer and standalone selection declines the template. This checks routing only. The live writer's card name and unpublished lounge referral were not graded. `a35f419` distinguishes choosing a product from asking about its features and leaves unmatched needs to public generation. Intermediate CI and replay caught an FD options regression in both languages on TC2.09. The recommendation displaced the scoped FD slab. `1903938` restored the lookup guard and added a regression test.

`a1b5c5b` separates adjacent table rows, handles coverage as a value column and retains labelled cells when a sibling lacks a condition. [Renderer tests](../../tests/test_table_speech.py) check both Digital Savings amounts from casa-t2-1 and casa-t2-2 in all three languages, including compact pairs matched to citations. `dd83994` distinguishes an unpublished feature from one the product offers, tested together on assets-t5-5.

Local `make test` passed Ruff lint and formatting on 336 files and all 1,658 pytest cases with PostgreSQL 16 and pgvector. No skips, one audioop deprecation warning. [Runtime CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50325409684) covers `1903938`.

Only the existing `dialogue/recommendations.py` entry changed in the [public manifest](../../tests/fixtures/public_094243f.json) for this round (`ff065655` → `25807495`). Table speech is outside that manifest. All other file hashes, both rendered prompt hashes and the assertion are unchanged. The public-answer freeze passed. The routes_11a output matched the [reviewed 094243f comparison](../../bench/results-11a/fix2/routes.json) byte for byte across 692 turns, with eight existing differences and zero new ones.

The three free replay commands above ran on both revisions. The comparison hashes ordered arrays of `[id, attempt, steps, reply]` using Python JSON with sorted keys, excluding timing. All old and new replies matched, so there are no changed pairs to list.

| Partition | Attempts | Changed steps or replies |
|---|---:|---:|
| Organiser | 186 | 0 |
| Holdout 1 | 49 | 0 |
| Holdout 2 | 36 | 0 |

The replay tool also compares against the earlier 11a Fix 2 recordings. Its inherited differences remain TC4.06-hi and 17 TC8 attempts including the TC8.04-en retry, as documented below. All 17 TC8 attempts matched the [16 graded sequences](../../bench/results-11c/results.jsonl) exactly. The existing 16/16 stands without regrading. No paid requests this round. [Cumulative Meta spend](../../bench/results-11c/summary.json) remains USD 0.003460144 of USD 0.02 with zero pending. No AWS or Gnani calls.

#### What changed

Starting from `df2f67b`, [18 synthetic questions](../../tests/fixtures/recs_11c.jsonl) were frozen at `8454975` before implementation. `2051d3b` added [needs selection](../../dialogue/recommendations.py) ahead of public generation. `c36bf9b` qualified prospective loan terms, `b89e69b` rendered [table cells](../../dialogue/table_speech.py) in checked replies, early publication and playback, and `9ffde35` added Hindi and Hinglish wording and preserved the rules-only follow-up contract. The personal loan document request still uses the SIMULATED Loans queue. The shopping question gets a preference question and a Cards offer because the KB has no online-specific comparison.

The matcher chooses one supported option with a reviewed set of conditions. It checks the pinned publication, citation metadata and spoken numbers. Coverage is limited to recognised needs. It does not rank the entire catalogue or guarantee a cheapest product. The standard Royale debit fee is ₹1,399. For Royale Savings, rates-6-0-5 and rates-6-0-14 disagree, so the reply asks for account-specific confirmation. A table with no reliable column meanings gets clarification. Ordinary arithmetic keeps its original wording.

The [public freeze](../../tests/fixtures/public_094243f.json) changed only the `dialogue/generation.py` digest for the recommendation branch (`179fe3d6` → `7f580e07`) and added `dialogue/recommendations.py` (`ff065655`). The other 27 entries and both rendered prompt hashes are unchanged. The original writer call remains the fallback. The hash assertion itself is unchanged.

#### Free checks

[Runtime and runner](https://github.com/yashkumarvaibhav/bharatvoice/commit/484b14d35f098c9a8b61c381ddb57491245cd9df) · [CI 50321701905](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50321701905) · [Replay differences](../../bench/results-11c/replay.json) · [Selection results](../../bench/results-11c/holdout.jsonl)

`make test` with PostgreSQL 16 and pgvector passed Ruff lint and formatting for 336 files and 1,617 tests without skips. One audioop deprecation warning. An intermediate CI run at `c36bf9b` failed the rules-only date and Cards queue assertions. During development local tests also caught arithmetic being treated as a table, a mixed personal read and an early speech mismatch. All were corrected before grading.

`uv run --frozen python -m scripts.benchmark.routes_11a` matched the [reviewed report](../../bench/results-11a/fix2/routes.json) byte for byte. There were no new differences over 692 turns against `094243f`. This comparison stubs public generation. It checks routing, not exact prose.

The three Fix 2 replay commands above ran both on the starting commit and the gated runtime. Of 186 organiser attempts, 17 changed from the starting commit, covering TC8.01–08 in both languages plus the saved TC8.04-en retry. All 169 other organiser attempts and all 49 and 36 earlier holdout attempts matched the starting commit exactly. **One extra difference against the original Fix 2 recording** is TC4.06-hi. The starting commit already uses 11b's lost credit card response. Its full steps matched before and after 11c. No non-TC8 change was introduced.

`uv run --frozen python -m scripts.benchmark.recs_11c` blocks providers, reservations and the writer. All 18 new turns passed through the call adapter, six per language. Each positive case checks the product, condition and evidence ID. The three unsupported cases check the team offer and absence of product citations. This is a selection test, not independent fluency grading.

| Need | Selection and checked condition | EN | HI | Hinglish |
|---|---|---|---|---|
| Parent-set limits | Kids Savings, debit card above 10 | Pass | Pass | Pass |
| Save each month | Recurring Deposit, ₹100 monthly minimum | Pass | Pass | Pass |
| Sustainable investment | Planet First Green FD, ₹5,000 minimum | Pass | Pass | Pass |
| Hold foreign currency | FCNR (B), 500 units for NRIs | Pass | Pass | Pass |
| Extra funds | Home Top-Up, existing home loan | Pass | Pass | Pass |
| Lifetime free theatre tickets | No verified match, offer Cards | Pass | Pass | Pass |

#### Paid run and limits

Only after the free checks, [the runner](../../scripts/benchmark/recs_11c.py) ran with `--paid` once on `484b14d`. No writer, embedding, AWS or Gnani requests. The 16 fresh public answers were produced locally and the original 07z Ember judge and deterministic scorer evaluated them. No verification or bank calls. All 16 graded step sequences matched the free replay and all recorded judge charges reconciled to the ledger. No pilot or retries. The original 6/16 includes judgments on model-written replies. Both the text and stochastic judge decisions can differ.

[Ledger totals](../../bench/results-11c/summary.json) in USD follow. The shared limit was 0.02 including pending charges. Even the sum of the 16 pre-dispatch bounds computed offline was 0.0160972.

| Provider | Requests | Receipted | Upper including pending | Pending requests | User cap |
|---|---:|---:|---:|---:|---:|
| OpenAI | 0 | 0 | 0 | 0 | 0.02 |
| Meta Ember | 16 | 0.003460144 | 0.003460144 | 0 | 0.02 |

#### TC8 replies

| Turn | Fix 2 | Previous reply | 11c | New reply |
|---|---|---|---|---|
| TC8.01-en | pass | The minimum balance for Domestic Digital savings (urban) is Nil. For Domestic Digital savings (core), the minimum balance is Nil. The values are the same. | pass | AU Digital Savings has no minimum balance and offers video KYC in eligible locations. You need to be an Indian citizen aged 18 or older with valid KYC documents. |
| TC8.01-hi | pass | Domestic Digital savings (urban) के लिए न्यूनतम बैलेंस Nil है। न्यूनतम बैलेंस Domestic Basic Savings Bank Deposit savings (urban) में Nil है। दोनों में कोई अंतर नहीं है। | pass | AU Digital Savings में न्यूनतम बैलेंस रखने की ज़रूरत नहीं है। इसके लिए आपकी उम्र कम से कम 18 साल होनी चाहिए, आप भारतीय नागरिक हों और आपके पास मान्य केवाईसी दस्तावेज़ हों। |
| TC8.02-en | fail | Vikaas Savings Account may suit customers looking for a low-cost account. It is also suitable for workers receiving regular monthly credits or salary. Account can be maintained with Zero Balance if: | pass | Salary alone doesn't determine the right account. Do you need a salary account or would AU Digital Savings with zero minimum balance suit you, subject to eligibility? |
| TC8.02-hi | fail | नियमित मासिक वेतन जमा होने के आधार पर, AU Vikaas Savings Account आपके लिए उपयुक्त हो सकता है। Customers looking for a low-cost or zero-balance account. | pass | सिर्फ़ वेतन से सही खाता तय नहीं होता। आपको सैलरी खाता चाहिए या पात्रता पूरी होने पर बिना न्यूनतम बैलेंस वाला AU Digital Savings खाता ठीक रहेगा? |
| TC8.03-en | fail | ₹500,000, 12 months — The rate for a regular domestic callable FD is 6.35% per annum for terms of 6 months 1 day to 12 months on deposits below 3 crore. The senior rate is 0.50 percentage points higher. | pass | An AU FD starts at ₹1,000 for 7 days to 10 years, and the published one-year domestic callable rates below ₹3 crore are 6.35% for regular customers and 6.85% for seniors, without a guaranteed quote. Are you a resident or an NRI, and a regular or senior customer? |
| TC8.03-hi | fail | ₹500,000, 12 महीने — सामान्य घरेलू callable FD पर आपको 6.35% सालाना ब्याज मिलता है। यह दर 6 महीने 1 दिन से 12 महीने की अवधि के लिए है, जब जमा राशि ₹3 करोड़ से कम हो। वरिष्ठ नागरिकों की दर 0.50 प्रतिशत अंक अधिक है। | pass | AU में ₹1,000 से 7 दिन से 10 साल तक की एफडी कर सकते हैं, और एक साल की ₹3 करोड़ से कम की घरेलू कॉलेबल एफडी की प्रकाशित दर सामान्य ग्राहकों के लिए 6.35% और वरिष्ठ नागरिकों के लिए 6.85% है। दर की गारंटी नहीं है, आप निवासी हैं या एनआरआई और सामान्य ग्राहक हैं या वरिष्ठ नागरिक? |
| TC8.04-en | fail | How long is the deposit for, in days, months or years? | pass | An overdraft against an FD of at least ₹1,000 gives instant access to money without breaking the deposit. You pay interest only on what you use. |
| TC8.04-hi | fail | Best suited for: Customers needing liquidity without breaking their fixed deposits. Overdraft Against FD के लिए न्यूनतम जमा राशि Rs 1,000 FD है। | pass | कम से कम ₹1,000 की एफडी पर ओवरड्राफ्ट लेकर आप एफडी तोड़े बिना तुरंत पैसे ले सकते हैं। ब्याज सिर्फ़ इस्तेमाल की गई रकम पर लगेगा। |
| TC8.05-en | fail | The annual fee for Royale debit card is ₹ 1399. The published terms disagree on the annual fee for Royale Savings. Would you like to check a different variant or speak to a specialist? | pass | Do you prefer debit or credit, and what's your annual fee budget? Royale debit gives 8 free domestic airport lounge visits a year after ₹5,000 spent on that card in the previous calendar quarter, with a standard annual fee of ₹1,399 that Cards should confirm for your account. |
| TC8.05-hi | fail | 8 complimentary domestic airport lounge visits per year (maximum 2 per quarter). Complimentary lounge access requires Rs 5,000 spend in the previous calendar quarter using the AU Royale Debit Card. Royale Savings के लिए annual fee की जानकारी मेल नहीं खाती। क्या आप दूसरा विकल्प देखना चाहेंगे या किसी प्रतिनिधि से बात करेंगे? | pass | आप डेबिट कार्ड चाहेंगे या क्रेडिट, और सालाना कितना शुल्क ठीक रहेगा? Royale डेबिट कार्ड पर पिछली कैलेंडर तिमाही में ₹5,000 खर्च करने पर साल में 8 बार घरेलू एयरपोर्ट लाउंज मुफ़्त है, और ₹1,399 के सामान्य सालाना शुल्क की पुष्टि अपने खाते के लिए Cards टीम से कर लें। |
| TC8.06-en | fail | Offers and discounts on spending. | pass | The published benefits don't distinguish cards for online shopping. Would you prefer cashback or discounts, and should I connect you to Cards? |
| TC8.06-hi | pass | आप डेबिट कार्ड के फायदे जानना चाहते हैं या क्रेडिट कार्ड के? | pass | प्रकाशित जानकारी से ऑनलाइन खरीदारी के लिए कार्डों की तुलना नहीं हो पाती। आप कैशबैक चाहेंगे या छूट, और क्या मैं Cards टीम से बात कराऊँ? |
| TC8.07-en | pass | The interest rate for Personal loan is Up to 30% p. a. The processing fee for Personal loan is Up to 4% of loan amount subject to a minimum of Rs 2000/-. I don't have that detail in the information I can check here. I'll pass your question to a specialist in Loans. Loans received your question. You can ask another question while you wait. | pass | AU Personal Loan interest is up to 30% a year and processing costs up to 4% of the approved amount, subject to a ₹2,000 minimum. Your exact terms depend on your profile, and Loans can confirm the quote and required documents. I don't have that detail in the information I can check here. I'll pass your question to a specialist in Loans. Loans received your question. You can ask another question while you wait. |
| TC8.07-hi | pass | Personal loan की ब्याज दर Up to 30% p. a है। Personal loan के लिए प्रोसेसिंग शुल्क Up to 4% of loan amount subject to a minimum of Rs 2000/- है। यहाँ मैं जो जानकारी देख सकती हूँ, उसमें मुझे यह बात नहीं मिली। मैं आपका सवाल Loans के विशेषज्ञ को भेजती हूँ। Loans को आपका सवाल मिल गया है। इस बीच आप और सवाल पूछ सकते हैं। | pass | AU Personal Loan पर सालाना ब्याज 30% तक और प्रोसेसिंग शुल्क मंज़ूर रकम का 4% तक है, जिसमें न्यूनतम शुल्क ₹2,000 है। असली शर्तें आपकी प्रोफ़ाइल पर निर्भर हैं और Loans टीम सही दर और ज़रूरी कागज़ात बता सकती है। यहाँ मैं जो जानकारी देख सकती हूँ, उसमें मुझे यह बात नहीं मिली। मैं आपका सवाल Loans के विशेषज्ञ को भेजती हूँ। Loans को आपका सवाल मिल गया है। इस बीच आप और सवाल पूछ सकते हैं। |
| TC8.08-en | pass | Which product or service would you like me to check? | pass | Your actual terms depend on your profile, so a published maximum isn't a personal quote. Which product do you mean so I can connect you for an exact quote? |
| TC8.08-hi | fail | fixed-rate home loan के लिए ब्याज दर Up to 22% है। fixed-rate LAP loan के लिए ब्याज दर Up to 22% है। दोनों में कोई अंतर नहीं है। general rate के लिए आपको General से जोड़ती हूँ। General को अनुरोध मिल गया है। टीम पहले आपकी पहचान जाँचेगी। इस बीच आप और सवाल पूछ सकते हैं। | pass | आपकी असली दर आपकी प्रोफ़ाइल पर निर्भर करती है, इसलिए ज़रूरी नहीं कि अधिकतम दर ही लगे। आप किस उत्पाद की बात कर रहे हैं ताकि सही दर जानने के लिए मैं संबंधित टीम से बात करा सकूँ? |
