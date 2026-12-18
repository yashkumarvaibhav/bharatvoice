# SIMULATED policy replay for step 03

The first demo customer receives every auth-required annotated turn, first without a signature and
then verified. Only cancellation can proceed without verification. No banking calls in the first pass.
No confirmations or writes in either pass. Each CHOOSE_ACCOUNT receives a synthetic first-slot reply.
The reference date is 15 July 2026. Weeks start Monday. Last seven days includes today and next seven
starts tomorrow. Missing records cannot establish non-occurrence. The adapter maps action annotations
to debit_action in the numbered TC5 debit context. MTH.03 lacks that context. It omits utterances, discarded corrections and unsupported
context such as merchant names. This measures policy and data coverage only.

CANCELLED 4, CLARIFY 5, CONFIRM_REQUIRED 4, DATA_GAP 65, NOT_FOUND 4, OK 26, PARTIAL 31.

| Turn | Annotation | Decision | Returned fields | Missing evidence |
|---|---|---|---|---|
| TC1.01-en | balance | CHOOSE_ACCOUNT → OK | balance, last4 |  |
| TC1.01-hi | balance | CHOOSE_ACCOUNT → OK | balance, last4 |  |
| TC1.02-en | balances | OK | accounts |  |
| TC1.02-hi | balances | OK | accounts |  |
| TC1.03-en | salary_account | NOT_FOUND |  |  |
| TC1.03-hi | salary_account | NOT_FOUND |  |  |
| TC1.04-en | available_difference | CHOOSE_ACCOUNT → PARTIAL | balance, last4 | ledger_balance, holds, balance_basis |
| TC1.04-hi | available_difference | CHOOSE_ACCOUNT → PARTIAL | balance, last4 | ledger_balance, holds, balance_basis |
| TC1.05-en | minimum | CHOOSE_ACCOUNT → PARTIAL | account_type | product_terms |
| TC1.05-hi | minimum | CHOOSE_ACCOUNT → PARTIAL | account_type | product_terms |
| TC1.06-en | maintenance | DATA_GAP |  | average_balance_history |
| TC1.06-hi | maintenance | DATA_GAP |  | average_balance_history |
| TC1.07-en | fee_debit | DATA_GAP |  | fee_ledger |
| TC1.07-hi | fee_debit | DATA_GAP |  | fee_ledger |
| TC1.08-en | benefits | CHOOSE_ACCOUNT → PARTIAL | account_type | product_terms |
| TC1.08-hi | benefits | CHOOSE_ACCOUNT → PARTIAL | account_type | product_terms |
| TC1.09-en | salary_card | DATA_GAP |  | salary_and_card_link |
| TC1.09-hi | salary_card | DATA_GAP |  | salary_and_card_link |
| TC1.10-en | secondary_balance | PARTIAL | balance, last4 | pending_fees |
| TC1.10-hi | secondary_balance | PARTIAL | balance, last4 | pending_fees |
| TC2.01-en | fd_active | DATA_GAP |  | opening_date_and_status |
| TC2.01-hi | fd_active | DATA_GAP |  | opening_date_and_status |
| TC2.02-en | fd_list | PARTIAL | fd_balance, fd_maturity | itemised_deposits |
| TC2.02-hi | fd_list | PARTIAL | fd_balance, fd_maturity | itemised_deposits |
| TC2.03-en | fd_first | DATA_GAP |  | itemised_deposits |
| TC2.03-hi | fd_first | DATA_GAP |  | itemised_deposits |
| TC2.04-en | fd_payout | DATA_GAP |  | maturity_proceeds |
| TC2.04-hi | fd_payout | DATA_GAP |  | maturity_proceeds |
| TC2.05-en | fd_rate | DATA_GAP |  | fd_identifier |
| TC2.05-hi | fd_rate | DATA_GAP |  | fd_identifier |
| TC2.06-en | fd_renewal | DATA_GAP |  | renewal_instruction |
| TC2.06-hi | fd_renewal | DATA_GAP |  | renewal_instruction |
| TC2.07-en | fd_break | DATA_GAP |  | closure_quote |
| TC2.07-hi | fd_break | DATA_GAP |  | closure_quote |
| TC3.01-en | loan_outstanding | OK | loan_balance |  |
| TC3.01-hi | loan_outstanding | OK | loan_balance |  |
| TC3.02-en | emi_paid | DATA_GAP |  | settlement_status |
| TC3.02-hi | emi_paid | DATA_GAP |  | settlement_status |
| TC3.03-en | loan_split | DATA_GAP |  | product_split |
| TC3.03-hi | loan_split | DATA_GAP |  | product_split |
| TC3.04-en | emi_due | OK | emi_amount, emi_due |  |
| TC3.04-hi | emi_due | OK | emi_amount, emi_due |  |
| TC3.05-en | emi_counts | OK | emis_left, emis_paid |  |
| TC3.05-hi | emi_counts | OK | emis_left, emis_paid |  |
| TC3.06-en | emi_change | DATA_GAP |  | prior_schedule |
| TC3.06-hi | emi_change | DATA_GAP |  | prior_schedule |
| TC3.07-en | emi_failure | DATA_GAP |  | failure_reason |
| TC3.07-hi | emi_failure | DATA_GAP |  | failure_reason |
| TC3.08-en | loan_charges | DATA_GAP |  | fee_ledger |
| TC3.08-hi | loan_charges | DATA_GAP |  | fee_ledger |
| TC3.09-en | foreclosure | DATA_GAP |  | payoff_quote |
| TC3.09-hi | foreclosure | DATA_GAP |  | payoff_quote |
| TC3.10-en | closure_quote | DATA_GAP |  | payoff_quote |
| TC3.10-hi | closure_quote | DATA_GAP |  | payoff_quote |
| TC4.01-en | cc_payment | PARTIAL | cc_due, cc_outstanding, last4 | billed_payable |
| TC4.01-hi | cc_payment | PARTIAL | cc_due, cc_outstanding, last4 | billed_payable |
| TC4.02-en | cc_dues | PARTIAL | cc_due, cc_outstanding, last4 | statement_total, minimum_due |
| TC4.02-hi | cc_dues | PARTIAL | cc_due, cc_outstanding, last4 | statement_total, minimum_due |
| TC4.03-en | cc_posting | DATA_GAP |  | payment_history |
| TC4.03-hi | cc_posting | DATA_GAP |  | payment_history |
| TC4.04-en | cc_available | PARTIAL | cc_limit, cc_outstanding, last4 | usable_limit |
| TC4.04-hi | cc_available | PARTIAL | cc_limit, cc_outstanding, last4 | usable_limit |
| TC4.07-en | pause_block | CANCELLED |  |  |
| TC4.07-hi | pause_block | CANCELLED |  |  |
| TC4.09-en | cc_international | DATA_GAP |  | permissions |
| TC4.09-hi | cc_international | DATA_GAP |  | permissions |
| TC4.10-en | lounge_left | DATA_GAP |  | visit_history |
| TC4.10-hi | lounge_left | DATA_GAP |  | visit_history |
| TC4.11-en | annual_fee | DATA_GAP |  | waiver_history |
| TC4.11-hi | annual_fee | DATA_GAP |  | waiver_history |
| TC4.12-en | statement | PARTIAL | cc_bill, last4 | previous_payment |
| TC4.12-hi | statement | PARTIAL | cc_bill, last4 | previous_payment |
| TC5.01-en | pos_status | PARTIAL | last4, pos | decline_reason |
| TC5.01-hi | pos_status | PARTIAL | last4, pos | decline_reason |
| TC5.02-en | enable_ecom | CONFIRM_REQUIRED | action, expires_at, last4, request_id |  |
| TC5.02-hi | enable_ecom | CONFIRM_REQUIRED | action, expires_at, last4, request_id |  |
| TC5.05-en | debit_abroad | DATA_GAP |  | international_flag |
| TC5.05-hi | debit_abroad | DATA_GAP |  | international_flag |
| TC5.06-en | retained_block | CLARIFY | reason |  |
| TC5.06-hi | retained_block | CLARIFY | reason |  |
| TC5.08-en | switches | OK | atm, ecom, last4, pos |  |
| TC5.08-hi | switches | OK | atm, ecom, last4, pos |  |
| TC5.09-en | temporary_block | CONFIRM_REQUIRED | action, expires_at, last4, request_id |  |
| TC5.09-hi | temporary_block | CONFIRM_REQUIRED | action, expires_at, last4, request_id |  |
| TC5.10-en | declines | DATA_GAP |  | decline_log |
| TC5.10-hi | declines | DATA_GAP |  | decline_log |
| TC6.01-en | merchant_status | DATA_GAP |  | merchant_and_outcome |
| TC6.01-hi | merchant_status | DATA_GAP |  | merchant_and_outcome |
| TC6.03-en | beneficiary | DATA_GAP |  | recipient_receipt |
| TC6.03-hi | beneficiary | DATA_GAP |  | recipient_receipt |
| TC6.04-en | large_transactions | PARTIAL | transactions | partial_history |
| TC6.04-hi | large_transactions | PARTIAL | transactions | partial_history |
| TC6.06-en | salary_credit | DATA_GAP |  | no_matching_records, partial_history |
| TC6.06-hi | salary_credit | DATA_GAP |  | no_matching_records, partial_history |
| TC6.07-en | refund | DATA_GAP |  | retailer_reference |
| TC6.07-hi | refund | DATA_GAP |  | retailer_reference |
| TC6.08-en | sender | DATA_GAP |  | sender |
| TC6.08-hi | sender | DATA_GAP |  | sender |
| TC6.09-en | upi_total | PARTIAL | recorded_upi_debits | partial_history |
| TC6.09-hi | upi_total | PARTIAL | recorded_upi_debits | partial_history |
| TC6.10-en | last_debit | PARTIAL | transactions | partial_history |
| TC6.10-hi | last_debit | PARTIAL | transactions | partial_history |
| TC7.01-en | products | OK | credit, debit, fd, loan, savings |  |
| TC7.01-hi | products | OK | credit, debit, fd, loan, savings |  |
| TC7.02-en | deposits | OK | recorded_deposits |  |
| TC7.02-hi | deposits | OK | recorded_deposits |  |
| TC7.03-en | deposits_loans | OK | loan_balance, recorded_deposits |  |
| TC7.03-hi | deposits_loans | OK | loan_balance, recorded_deposits |  |
| TC7.04-en | inactive | DATA_GAP |  | inactive_inventory |
| TC7.04-hi | inactive | DATA_GAP |  | inactive_inventory |
| TC7.05-en | largest | PARTIAL | balance, last4 | loan_ranking |
| TC7.05-hi | largest | PARTIAL | balance, last4 | loan_ranking |
| TC7.06-en | upcoming | PARTIAL | recorded_dates | other_scheduled_payments |
| TC7.06-hi | upcoming | PARTIAL | recorded_dates | other_scheduled_payments |
| TC7.07-en | masked_summary | OK | cc_outstanding, loan_balance, recorded_deposits |  |
| TC7.07-hi | masked_summary | OK | cc_outstanding, loan_balance, recorded_deposits |  |
| MTA.01-en | balance | CHOOSE_ACCOUNT → OK | balance, last4 |  |
| MTA.02-en | salary_selection | DATA_GAP |  | salary_designation |
| MTA.01-hi | balance | CHOOSE_ACCOUNT → OK | balance, last4 |  |
| MTA.02-hi | salary_selection | DATA_GAP |  | salary_designation |
| MTB.01-en | balance | NOT_FOUND |  |  |
| MTB.01-hi | balance | NOT_FOUND |  |  |
| MTC.01-en | block | CLARIFY | reason |  |
| MTC.02-en | pause_block | CANCELLED |  |  |
| MTC.01-hi | block | CLARIFY | reason |  |
| MTC.02-hi | pause_block | CANCELLED |  |  |
| MTD.01-en | due_first | OK | cc_due, last4 |  |
| MTD.01-hi | due_first | OK | cc_due, last4 |  |
| MTE.01-en | fd_maturity | OK | fd_maturity |  |
| MTE.02-en | fd_payout | DATA_GAP |  | maturity_proceeds |
| MTE.03-en | fd_renewal | DATA_GAP |  | renewal_instruction |
| MTE.01-hi | fd_maturity | OK | fd_maturity |  |
| MTE.02-hi | fd_payout | DATA_GAP |  | maturity_proceeds |
| MTE.03-hi | fd_renewal | DATA_GAP |  | renewal_instruction |
| MTF.01-en | unclear_debit | DATA_GAP |  | no_matching_records, partial_history |
| MTF.01-hi | unclear_debit | DATA_GAP |  | no_matching_records, partial_history |
| MTH.02-hinglish | emi_funding | PARTIAL | emi_amount, emi_due | funding_guarantee |
| MTH.03-hinglish | temporary_block | CLARIFY | reason |  |
| MTH.04-hinglish | salary_latest | DATA_GAP |  | no_matching_records, partial_history |
