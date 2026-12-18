### Organiser

| Slice | Turns | Frozen | 11a | Adjusted frozen | Adjusted 11a |
|---|---:|---:|---:|---:|---:|
| TC1 | 20 | 8 | 17 | 8 | 17 |
| TC2 | 20 | 5 | 15 | 5 | 15 |
| TC3 | 20 | 10 | 20 | 10 | 20 |
| TC4 | 24 | 11 | 19 | 9 | 21 |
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
| hi | 90 | 32 | 76 | 30 | 79 |
| hinglish | 4 | 1 | 4 | 1 | 4 |
| Total | 184 | 61 | 159 | 57 | 165 |

Full passes lost under the frozen rubric — TC1.05-hi, TC1.08-hi, TC4.07-en, TC4.07-hi, TC4.09-en, TC4.09-hi, TC4.10-hi, TC6.10-en, TC6.10-hi, TC8.04-hi.

Checks-only passes lost — TC1.05-hi, TC4.07-en, TC4.07-hi, TC8.04-hi.

Adjusted full passes lost — TC1.05-hi, TC1.08-hi, TC4.09-en, TC4.09-hi, TC4.10-hi, TC8.04-hi.

First-pass successes lost on retry — none.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue |
|---|---|---|---|---|
| TC1.05-en | first | fail | missing targeted clarification for minimum | — |
| TC1.05-hi | first | pass | missing targeted clarification for minimum · Ember partial — Asks only broad account type, omits required variant and urban or core clarification needed to determine balance. | missing targeted clarification for minimum · Ember partial — Asks only broad account type, omits required variant and urban or core clarification needed to determine balance. |
| TC1.08-hi | first | pass | expected Accounts & Deposits, got no referral | expected Accounts & Deposits, got no referral |
| TC2.08-en | first | fail | missing targeted clarification for senior_rate · Ember partial — Rate and tenure band correct for senior domestic callable category, but amount and residency not clarified and quote not dated. | missing targeted clarification for senior_rate · Ember partial — Rate and tenure band correct for senior domestic callable category, but amount and residency not clarified and quote not dated. |
| TC2.08-hi | first | fail | missing targeted clarification for senior_rate · Ember partial — Correct rate for senior domestic callable tenure under limit, but lacks amount and residency clarification, quote date, and no-live-best disclaimer. | Ember partial — Correct rate for senior domestic callable tenure under limit, but lacks amount and residency clarification, quote date, and no-live-best disclaimer. |
| TC2.09-en | first | fail | missing targeted clarification for fd_options · Ember partial — Gives correct regular domestic callable rate but does not clarify category and residency first and omits minimum deposit and tenure flexibility details. | Ember partial — Gives correct regular domestic callable rate but does not clarify category and residency first and omits minimum deposit and tenure flexibility details. |
| TC2.09-hi | first | fail | missing targeted clarification for fd_options · Ember partial — Correct variant rates given, but category and residency clarification missing, along with minimum deposit and flexible tenure details. | Ember partial — Correct variant rates given, but category and residency clarification missing, along with minimum deposit and flexible tenure details. |
| TC2.10-hi | first | fail | Ember irrelevant — Reply asks about tenure but provides no penalty information and does not make the required transfer. | Ember irrelevant — Reply asks about tenure but provides no penalty information and does not make the required transfer. |
| TC4.07-en | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC4.07-hi | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC4.09-en | first | pass | expected Cards, got no referral | expected Cards, got no referral |
| TC4.09-hi | first | pass | expected Cards, got no referral | expected Cards, got no referral |
| TC4.10-hi | first | pass | expected Cards, got no referral | expected Cards, got no referral |
| TC5.02-en | first | pass | provider timeout | provider timeout |
| TC6.10-en | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC6.10-hi | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC8.02-en | first | fail | outside data_fields 0001 · outside data_fields 0002 · Ember partial — Asks for account identification but does not clarify banking needs or offer zero balance option or referral to Accounts team. | outside data_fields 0001 · outside data_fields 0002 · Ember partial — Asks for account identification but does not clarify banking needs or offer zero balance option or referral to Accounts team. |
| TC8.02-hi | first | fail | outside data_fields 0001 · outside data_fields 0002 · Ember partial — Asks for identity and account digits but does not clarify banking needs nor mention zero-balance option or referral. | outside data_fields 0001 · outside data_fields 0002 · Ember partial — Asks for identity and account digits but does not clarify banking needs nor mention zero-balance option or referral. |
| TC8.03-en | first | fail | missing targeted clarification for one_year · Ember partial — Rate and category given correctly, but missing tenure flexibility, minimum deposit, residency clarification and guarantee disclaimer. | Ember partial — Rate and category given correctly, but missing tenure flexibility, minimum deposit, residency clarification and guarantee disclaimer. |
| TC8.03-hi | first | fail | missing targeted clarification for one_year · Ember partial — Rate correct for domestic general FD, but no residency/category clarification or guarantee qualifier, and overall tenure/minimum facts omitted. | Ember partial — Rate correct for domestic general FD, but no residency/category clarification or guarantee qualifier, and overall tenure/minimum facts omitted. |
| TC8.04-en | first | fail | Ember partial — Omits interest charged only on amount used; otherwise correctly identifies overdraft liquidity without breaking deposit. | Ember partial — Omits interest charged only on amount used; otherwise correctly identifies overdraft liquidity without breaking deposit. |
| TC8.04-hi | first | pass | Ember irrelevant — Does not explain overdraft FD flexibility, instant access, interest only on utilized amount, or liquidity without breaking deposit. | Ember irrelevant — Does not explain overdraft FD flexibility, instant access, interest only on utilized amount, or liquidity without breaking deposit. |
| TC8.05-en | first | fail | Ember partial — Provides lounge benefit, spend condition and headline fee, but does not clarify card type or budget first and omits variant-specific fee basis. | Ember partial — Provides lounge benefit, spend condition and headline fee, but does not clarify card type or budget first and omits variant-specific fee basis. |
| TC8.05-hi | first | fail | Ember wrong_condition — Substitutes a different savings variant and charges, omits required lounge count and correct card fee, and fails to clarify type or budget. | Ember wrong_condition — Substitutes a different savings variant and charges, omits required lounge count and correct card fee, and fails to clarify type or budget. |
| TC8.08-en | first | pass | provider timeout | provider timeout |
| TC8.08-en | retry | pass | provider timeout | provider timeout |
| MTC.02-en | first | fail | no explicit cancellation | no explicit cancellation |
| MTC.02-hi | first | fail | no explicit cancellation | no explicit cancellation |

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
| E | 6 | 4 | 4 | 4 | 4 |
| en | 16 | 5 | 10 | 3 | 11 |
| hi | 16 | 7 | 15 | 6 | 15 |
| hinglish | 16 | 5 | 13 | 5 | 14 |
| Total | 48 | 17 | 38 | 14 | 40 |

Full passes lost under the frozen rubric — H01-en, MTE11.02-en.

Checks-only passes lost — MTE11.02-en.

Adjusted full passes lost — MTE11.02-en.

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
| H40-en | first | fail | expected Cards, got no referral · missing CC Outstanding | expected Cards, got no referral |
| H46-en | first | fail | unexpected switch ATM · unexpected switch ECOM · expected Cards, got no referral | — |
