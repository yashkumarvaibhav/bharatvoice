# 07z · Organiser text cases

## Progress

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
