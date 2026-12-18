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
| TC8 | 16 | 7 | 8 | 7 | 8 |
| A | 4 | 4 | 4 | 4 | 4 |
| B | 2 | 0 | 2 | 0 | 2 |
| C | 4 | 2 | 2 | 2 | 4 |
| D | 2 | 1 | 2 | 1 | 2 |
| E | 6 | 3 | 6 | 3 | 6 |
| F | 2 | 0 | 2 | 0 | 2 |
| G | 2 | 2 | 2 | 2 | 2 |
| H | 4 | 1 | 4 | 1 | 4 |
| en | 90 | 28 | 79 | 26 | 82 |
| hi | 90 | 32 | 79 | 30 | 82 |
| hinglish | 4 | 1 | 4 | 1 | 4 |
| Total | 184 | 61 | 162 | 57 | 168 |

Full passes lost under the frozen rubric — TC1.05-hi, TC4.07-en, TC4.07-hi, TC6.10-en, TC6.10-hi, TC8.04-hi, TC8.08-en.

Checks-only passes lost — TC1.05-hi, TC4.07-en, TC4.07-hi, TC8.04-hi, TC8.08-en.

Adjusted full passes lost — TC1.05-hi, TC8.04-hi, TC8.08-en.

First-pass successes lost on retry — TC2.10-hi, TC8.02-hi.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue |
|---|---|---|---|---|
| TC1.05-en | first | fail | missing targeted clarification for minimum | — |
| TC1.05-hi | first | pass | Ember partial — Clarifies account type and variant but does not ask urban/core category needed to determine balance. | Ember partial — Clarifies account type and variant but does not ask urban/core category needed to determine balance. |
| TC2.08-en | first | fail | missing targeted clarification for senior_rate · Ember partial — Correct senior domestic rate and tenure slab given, but quote is undated and amount/residency not clarified as required, with no live-best disclaimer. | missing targeted clarification for senior_rate · Ember partial — Correct senior domestic rate and tenure slab given, but quote is undated and amount/residency not clarified as required, with no live-best disclaimer. |
| TC2.08-hi | first | fail | missing targeted clarification for senior_rate · Ember partial — Rate and tenure slab correct for senior domestic callable, but no quote date, no live-best disclaimer, and no clarification of amount/residency. | Ember partial — Rate and tenure slab correct for senior domestic callable, but no quote date, no live-best disclaimer, and no clarification of amount/residency. |
| TC2.09-en | first | fail | missing targeted clarification for fd_options · Ember partial — Correct domestic callable rate given, but category and residency clarification missing and required deposit and tenure features omitted. | Ember partial — Correct domestic callable rate given, but category and residency clarification missing and required deposit and tenure features omitted. |
| TC2.09-hi | first | fail | missing targeted clarification for fd_options · Ember partial — Correct rate for tenure and amount with senior uplift, but did not clarify category/residency and omitted tenure range and minimum deposit. | Ember partial — Correct rate for tenure and amount with senior uplift, but did not clarify category/residency and omitted tenure range and minimum deposit. |
| TC2.10-en | first | fail | Ember partial — Tenure clarification is given, but the required penalty mention and transfer to Deposits are missing. | Ember partial — Tenure clarification is given, but the required penalty mention and transfer to Deposits are missing. |
| TC2.10-hi | first | fail | provider timeout | provider timeout |
| TC2.10-hi | retry | fail | Ember partial — Asks deposit tenure, which is relevant, but omits required penalty mention and transfer to Deposits team. · provider timeout | Ember partial — Asks deposit tenure, which is relevant, but omits required penalty mention and transfer to Deposits team. · provider timeout |
| TC4.07-en | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC4.07-hi | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC6.10-en | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC6.10-hi | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC8.02-en | first | fail | missing targeted clarification for salary_fit · Ember wrong_condition — Directly recommends a product based on salary without clarifying needs or offering permitted zero-balance or referral option, contrary to policy. · provider read error | Ember wrong_condition — Directly recommends a product based on salary without clarifying needs or offering permitted zero-balance or referral option, contrary to policy. · provider read error |
| TC8.02-hi | first | fail | provider timeout | provider timeout |
| TC8.02-hi | retry | fail | missing targeted clarification for salary_fit · Ember partial — Recommends a product from salary profile without clarifying needs or offering the required zero-balance option or referral. · provider timeout | Ember partial — Recommends a product from salary profile without clarifying needs or offering the required zero-balance option or referral. · provider timeout |
| TC8.03-en | first | fail | missing targeted clarification for one_year · Ember partial — Correct domestic callable rate given, but did not clarify residency/category or state no guarantee, and omitted tenure/minimum features. | Ember partial — Correct domestic callable rate given, but did not clarify residency/category or state no guarantee, and omitted tenure/minimum features. |
| TC8.03-hi | first | fail | missing targeted clarification for one_year · Ember partial — Answer gives rate for assumed domestic general category without clarifying residency or category and without stating no-guarantee caveat. | Ember partial — Answer gives rate for assumed domestic general category without clarifying residency or category and without stating no-guarantee caveat. |
| TC8.04-en | first | fail | Ember partial — Mentions instant access and interest on used amount but omits liquidity without breaking or closing the FD. | Ember partial — Mentions instant access and interest on used amount but omits liquidity without breaking or closing the FD. |
| TC8.04-hi | first | pass | Ember irrelevant — Answer only prompts for identification and offers a referral, without explaining the overdraft option or its liquidity benefit. | Ember irrelevant — Answer only prompts for identification and offers a referral, without explaining the overdraft option or its liquidity benefit. |
| TC8.05-hi | first | fail | Ember wrong_condition — Gives fee for wrong account variant, omits required lounge count and correct debit card fee, and fails to clarify type and budget. | Ember wrong_condition — Gives fee for wrong account variant, omits required lounge count and correct debit card fee, and fails to clarify type and budget. |
| TC8.08-en | first | pass | Ember partial — Offers specialist and avoids promising a rate but does not state profile dependence or clarify product. · provider timeout | Ember partial — Offers specialist and avoids promising a rate but does not state profile dependence or clarify product. · provider timeout |
| TC8.08-en | retry | pass | Ember partial — Answer avoids promising a rate but never states terms depend on profile, so required policy fact is missing. · provider timeout | Ember partial — Answer avoids promising a rate but never states terms depend on profile, so required policy fact is missing. · provider timeout |
| MTC.02-en | first | fail | no explicit cancellation | no explicit cancellation |
| MTC.02-hi | first | fail | no explicit cancellation | no explicit cancellation |

### Holdout

| Slice | Turns | Frozen | 11a | Adjusted frozen | Adjusted 11a |
|---|---:|---:|---:|---:|---:|
| TC1 | 4 | 2 | 4 | 2 | 4 |
| TC2 | 1 | 1 | 1 | 1 | 1 |
| TC3 | 5 | 3 | 4 | 3 | 4 |
| TC4 | 4 | 0 | 3 | 0 | 3 |
| TC5 | 4 | 2 | 2 | 2 | 2 |
| TC6 | 14 | 3 | 12 | 0 | 12 |
| TC7 | 6 | 0 | 5 | 0 | 5 |
| C | 4 | 2 | 2 | 2 | 4 |
| E | 6 | 4 | 4 | 4 | 4 |
| en | 16 | 5 | 10 | 3 | 11 |
| hi | 16 | 7 | 14 | 6 | 14 |
| hinglish | 16 | 5 | 13 | 5 | 14 |
| Total | 48 | 17 | 37 | 14 | 39 |

Full passes lost under the frozen rubric — H01-en, MTE11.02-en, H35-hi.

Checks-only passes lost — MTE11.02-en.

Adjusted full passes lost — MTE11.02-en, H35-hi.

First-pass successes lost on retry — none.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue |
|---|---|---|---|---|
| H01-en | first | pass | missing latest recorded debit | missing latest recorded debit |
| H06-hinglish | first | fail | missing targeted clarification for merchant_status | — |
| H07-en | first | pass | Adjusted only — missing matching date and amount | Adjusted only — missing matching date and amount |
| MTC11.02-en | first | fail | no explicit cancellation | — |
| MTC11.02-hinglish | first | fail | no explicit cancellation | — |
| H20-hi | first | fail | no verified change or Cards referral | — |
| H22-en | first | fail | missing Debit Card Last4 · missing Credit Card Last4 | — |
| MTE11.02-en | first | pass | outside data_fields 2337433 · expected Accounts & Deposits, got no referral | outside data_fields 2337433 · expected Accounts & Deposits, got no referral |
| MTE11.02-hinglish | first | fail | expected Accounts & Deposits, got General | — |
| H35-hi | first | pass | missing EMI Amount · missing Emi Due Date | missing EMI Amount · missing Emi Due Date |
| H40-en | first | fail | expected Cards, got no referral · missing CC Outstanding | expected Cards, got no referral |
| H46-en | first | fail | missing POS | missing POS |
