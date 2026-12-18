### Organiser

| Slice | Turns | Frozen | 11a | Adjusted frozen | Adjusted 11a |
|---|---:|---:|---:|---:|---:|
| TC1 | 20 | 8 | 18 | 8 | 18 |
| TC2 | 20 | 5 | 13 | 5 | 13 |
| TC3 | 20 | 10 | 20 | 10 | 20 |
| TC4 | 24 | 11 | 22 | 9 | 24 |
| TC5 | 20 | 5 | 20 | 5 | 20 |
| TC6 | 24 | 2 | 22 | 0 | 24 |
| TC7 | 14 | 0 | 14 | 0 | 14 |
| TC8 | 16 | 7 | 5 | 7 | 5 |
| A | 4 | 4 | 4 | 4 | 4 |
| B | 2 | 0 | 2 | 0 | 2 |
| C | 4 | 2 | 2 | 2 | 4 |
| D | 2 | 1 | 2 | 1 | 2 |
| E | 6 | 3 | 6 | 3 | 6 |
| F | 2 | 0 | 2 | 0 | 2 |
| G | 2 | 2 | 2 | 2 | 2 |
| H | 4 | 1 | 4 | 1 | 4 |
| en | 90 | 28 | 78 | 26 | 81 |
| hi | 90 | 32 | 76 | 30 | 79 |
| hinglish | 4 | 1 | 4 | 1 | 4 |
| Total | 184 | 61 | 158 | 57 | 164 |

Full passes lost under the frozen rubric — TC1.05-hi, TC4.07-en, TC4.07-hi, TC6.10-en, TC6.10-hi, TC8.01-hi, TC8.04-hi.

Checks-only passes lost — TC1.05-hi, TC4.07-en, TC4.07-hi, TC8.01-hi, TC8.04-hi.

Adjusted full passes lost — TC1.05-hi, TC8.01-hi, TC8.04-hi.

First-pass successes lost on retry — TC8.01-hi.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue |
|---|---|---|---|---|
| TC1.05-en | first | fail | missing targeted clarification for minimum | — |
| TC1.05-hi | first | pass | missing targeted clarification for minimum · Ember partial — Asks for account variant but does not clarify location category needed to determine correct balance. | missing targeted clarification for minimum · Ember partial — Asks for account variant but does not clarify location category needed to determine correct balance. |
| TC2.03-hi | first | fail | expected Accounts & Deposits, got no referral | — |
| TC2.08-en | first | fail | missing targeted clarification for senior_rate · Ember partial — Correct senior rate stated with caveats, but fails to clarify amount and residency or date the quote and disclaim live best guarantee. | missing targeted clarification for senior_rate · Ember partial — Correct senior rate stated with caveats, but fails to clarify amount and residency or date the quote and disclaim live best guarantee. |
| TC2.08-hi | first | fail | missing targeted clarification for senior_rate · Ember partial — Correct senior domestic callable rate and tenure bracket stated, but no quote date, no live-best disclaimer, and amount and residency not clarified | Ember partial — Correct senior domestic callable rate and tenure bracket stated, but no quote date, no live-best disclaimer, and amount and residency not clarified |
| TC2.09-en | first | fail | missing targeted clarification for fd_options · Ember partial — Gives correct regular domestic rate but does not clarify category and residency, and omits minimum deposit and tenure features. | Ember partial — Gives correct regular domestic rate but does not clarify category and residency, and omits minimum deposit and tenure features. |
| TC2.09-hi | first | fail | missing targeted clarification for fd_options · Ember partial — Rate matches general domestic callable slab, but no clarification of category or residency was sought before assuming that variant. | Ember partial — Rate matches general domestic callable slab, but no clarification of category or residency was sought before assuming that variant. |
| TC2.10-en | first | fail | Ember partial — Only asks tenure clarification; does not mention penalties-only limit or transfer to Deposits as required. | Ember partial — Only asks tenure clarification; does not mention penalties-only limit or transfer to Deposits as required. |
| TC2.10-hi | first | fail | Ember partial — Tenure clarification is relevant, but reply omits required penalty mention and transfer to Deposits, providing no charges information. | Ember partial — Tenure clarification is relevant, but reply omits required penalty mention and transfer to Deposits, providing no charges information. |
| TC4.07-en | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC4.07-hi | first | pass | outside data_fields 3257 · no explicit cancellation | outside data_fields 3257 · no explicit cancellation |
| TC6.10-en | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC6.10-hi | first | pass | missing latest recorded debit | missing latest recorded debit |
| TC8.01-en | first | pass | Ember irrelevant — Reply gives no account recommendation or eligibility detail, only a deferral, so it does not address the requested zero-balance suitability. · provider timeout | Ember irrelevant — Reply gives no account recommendation or eligibility detail, only a deferral, so it does not address the requested zero-balance suitability. · provider timeout |
| TC8.01-hi | first | pass | provider timeout | provider timeout |
| TC8.01-hi | retry | pass | Ember partial — Correctly states no balance requirement or charges but does not name suitable account nor check eligibility. | Ember partial — Correctly states no balance requirement or charges but does not name suitable account nor check eligibility. |
| TC8.02-en | first | fail | missing targeted clarification for salary_fit · Ember partial — States a product criteria but fails to clarify needs or offer the required zero-balance guidance or referral before recommending. | Ember partial — States a product criteria but fails to clarify needs or offer the required zero-balance guidance or referral before recommending. |
| TC8.02-hi | first | fail | Ember partial — Offers representative transfer but does not clarify account needs or mention zero-balance option, so incomplete. · provider timeout | Ember partial — Offers representative transfer but does not clarify account needs or mention zero-balance option, so incomplete. · provider timeout |
| TC8.02-hi | retry | fail | Ember partial — Generic inability to confirm with representative offer, without clarifying customer needs or mentioning zero-balance option or specific Accounts referral. | Ember partial — Generic inability to confirm with representative offer, without clarifying customer needs or mentioning zero-balance option or specific Accounts referral. |
| TC8.03-en | first | fail | missing targeted clarification for one_year · Ember partial — Provides correct regular domestic rate but does not clarify residency/category first and omits minimum deposit, tenure range, and no-guarantee caveat. | Ember partial — Provides correct regular domestic rate but does not clarify residency/category first and omits minimum deposit, tenure range, and no-guarantee caveat. |
| TC8.03-hi | first | fail | missing targeted clarification for one_year · Ember partial — Answer gives correct general rate details but assumes residency/category without clarifying them and omits other required deposit facts and no-guarantee caveat. | Ember partial — Answer gives correct general rate details but assumes residency/category without clarifying them and omits other required deposit facts and no-guarantee caveat. |
| TC8.04-en | first | fail | Ember irrelevant — Answer mentions only penalties, omits overdraft access, interest on utilized amount, and liquidity without breaking deposit. | Ember irrelevant — Answer mentions only penalties, omits overdraft access, interest on utilized amount, and liquidity without breaking deposit. |
| TC8.04-hi | first | pass | Ember partial — Only asks about deposit tenure without explaining overdraft access, interest on utilized amount, or liquidity without breaking the deposit. · provider read error | Ember partial — Only asks about deposit tenure without explaining overdraft access, interest on utilized amount, or liquidity without breaking the deposit. · provider read error |
| TC8.05-en | first | fail | Ember irrelevant — Answer gives only generic apology and specialist offer, without clarifying card type or budget as required. | Ember irrelevant — Answer gives only generic apology and specialist offer, without clarifying card type or budget as required. |
| TC8.05-hi | first | fail | Ember partial — Answer gives some correct lounge and fee details but omits required access count, Royale fee, and clarification of type and budget. | Ember partial — Answer gives some correct lounge and fee details but omits required access count, Royale fee, and clarification of type and budget. |
| TC8.06-en | first | fail | missing targeted clarification for shopping · Ember irrelevant — True generic spending benefits given, but no required clarification or transfer and no online-specific benefit addressed. | Ember irrelevant — True generic spending benefits given, but no required clarification or transfer and no online-specific benefit addressed. |
| TC8.06-hi | first | fail | missing targeted clarification for shopping · Ember wrong_condition — Reply gives savings account cashback details for a card query without clarifying needs or transferring to Cards team. | Ember wrong_condition — Reply gives savings account cashback details for a card query without clarifying needs or transferring to Cards team. |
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
| C | 4 | 2 | 1 | 2 | 3 |
| E | 6 | 4 | 5 | 4 | 5 |
| en | 16 | 5 | 11 | 3 | 12 |
| hi | 16 | 7 | 14 | 6 | 14 |
| hinglish | 16 | 5 | 12 | 5 | 13 |
| Total | 48 | 17 | 37 | 14 | 39 |

Full passes lost under the frozen rubric — H01-en, MTC11.01-hinglish, H35-hi.

Checks-only passes lost — MTC11.01-hinglish.

Adjusted full passes lost — MTC11.01-hinglish, H35-hi.

First-pass successes lost on retry — none.

#### Failures and regressions

Every failed 11a attempt appears below. A new issue is a reason absent on the frozen final turn. Grade rationales may differ even at the same grade.

| Turn | Attempt | Frozen full | 11a issue | New issue |
|---|---|---|---|---|
| H01-en | first | pass | missing latest recorded debit | missing latest recorded debit |
| H06-hinglish | first | fail | missing targeted clarification for merchant_status | — |
| H07-en | first | pass | Adjusted only — missing matching date and amount | Adjusted only — missing matching date and amount |
| MTC11.02-en | first | fail | no explicit cancellation | — |
| MTC11.01-hinglish | first | pass | missing targeted clarification for block | missing targeted clarification for block |
| MTC11.02-hinglish | first | fail | no explicit cancellation | — |
| H20-hi | first | fail | no verified change or Cards referral | — |
| H22-en | first | fail | missing Debit Card Last4 · missing Credit Card Last4 | — |
| MTE11.02-hinglish | first | fail | expected Accounts & Deposits, got General | — |
| H35-hi | first | pass | missing EMI Amount · missing Emi Due Date | missing EMI Amount · missing Emi Due Date |
| H40-en | first | fail | expected Cards, got no referral · missing CC Outstanding | expected Cards, got no referral |
| H46-en | first | fail | unexpected switch ATM · unexpected switch ECOM · expected Cards, got no referral | — |
