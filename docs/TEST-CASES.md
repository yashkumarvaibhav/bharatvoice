# Organiser cases and data gaps

[Fixture](../tests/fixtures/test_cases.jsonl) follows Test Cases.docx in order. The eight groups contain
10, 10, 10, 12, 10, 12, 7 and 8 pairs. That is 79 English and 79 Hindi turns.
Counting literal line prefixes gives **79 English and 85 Hindi** because appendix B–G each add
one `Hindi:` turn. Appendix A uses `Customer, Hindi:`. Other turns use `Customer:` and
`Follow-up:`. Across A–G there are 11 English and 11 Hindi turns, plus four independent
Hinglish examples in H. Total 184 caller turns (90 en, 90 hi, 4 hinglish). The agent prompt in A is context only.

TC IDs identify numbered pairs. MT IDs identify appendix scenario and turn within language.
The group field assigns the closest numbered topic, including TC8 for general assistance.
Entities are normalised strings, amounts in rupees. Empty fields mean no workbook lookup.
Data fields name workbook columns or mutable bank state. Account selection and transaction joins
are always ownership-scoped inside the bank. Read only applicable slots and return last-four labels.
KB IDs reference [passages](../data/kb/passages.jsonl). All recommendations depend on profile.

## How to interpret the expected responses

All queues and banking are SIMULATED. A transfer can start unverified without disclosure or action.
Personal reads and actions require verification even if only part can be answered. Always honour
cancellation immediately. Clarify missing, ambiguous or mismatched targets, then offer the relevant
queue if unresolved. Never treat a spoken example label as proof of ownership. Every action also
requires authorisation, explicit bound keypad confirmation and a verified result. Missing controls
or services mean no write and an offer of transfer. Read only confirmed state.

Use an explicit demo date for relative dates. Last_5_Transactions actually contains 2–20 rows per
account, dates without times and no coverage guarantee. Match direction as well as description.
Missing rows prove nothing about receipt or failure. Report only recorded values. No extrapolation
from a single FD or loan field to itemised contracts. Null means unavailable. Where CC Due Date precedes CC Bill Date, withhold the inconsistent schedule and transfer to Cards. The example savings labels 4521 and 4512 and credit label 6712 have no matching record. Clarify without substituting an unrelated target.

## Expected behaviour by case

Each paired row covers both languages. The fixture carries the exact text and required columns.

| Case | Request | Supported response, gap and fallback |
|---|---|---|
| TC1.01 | balance | Clarify account. Read current balance without subtracting payment or confirming posting. |
| TC1.02 | balances | Clarify which two if holdings differ. Report separately. |
| TC1.03 | salary account | No salary flag. Clarify by owned label, never infer from credits. |
| TC1.04 | available difference | No ledger balance or holds. Give available only, transfer to Accounts. |
| TC1.05 | minimum | KB rates-1-1-7 rates-1-1-9 rates-1-1-10 rates-1-1-11 rates-1-1-14. Clarify variant and urban/core, transfer on missing match. |
| TC1.06 | maintenance | No average history or assessed charges. Transfer to Accounts. |
| TC1.07 | fee debit | No minimum balance fee code or complete ledger. Transfer to Accounts. |
| TC1.08 | benefits | KB casa-p4 casa-p36 casa-p159 are variant examples. Match exact product or transfer to Accounts. |
| TC1.09 | salary card | No salary flag or instance linkage. Clarify account, give applicable product only or transfer to Cards. |
| TC1.10 | secondary balance | Read second if present. Pending fees absent, transfer to Accounts. |
| TC2.01 | fd active | No opening date or individual status. Clarify, transfer to Deposits. |
| TC2.02 | fd list | Only one aggregate and date. Transfer to Deposits for itemisation. |
| TC2.03 | fd first | Cannot rank multiple deposits. Transfer to Deposits. |
| TC2.04 | fd payout | No payout basis or maturity proceeds. Transfer to Deposits. |
| TC2.05 | fd rate | No FD identifier. Transfer to Deposits without assigning a rate. |
| TC2.06 | fd renewal | No instruction on file. Transfer to Deposits. |
| TC2.07 | fd break | No closure quote or accrual terms. Transfer to Deposits. |
| TC2.08 | senior rate | KB rates-2-0-9. Clarify amount and residency. Date the quote, no live best guarantee. |
| TC2.09 | fd options | KB casa-p948 casa-p949 rates-2-0-14. Clarify category and residency. |
| TC2.10 | fd penalty | KB casa-p996 mentions penalties only. No closure or estimate, transfer to Deposits. |
| TC3.01 | loan outstanding | Read recorded loan balance. |
| TC3.02 | emi paid | An EMI Debit is not settlement status. Transfer to Loans. |
| TC3.03 | loan split | No product split. Transfer to Loans. |
| TC3.04 | emi due | Read scheduled date and amount only. |
| TC3.05 | emi counts | Read both counts. |
| TC3.06 | emi change | No prior schedule or repricing reason. Transfer to Loans. |
| TC3.07 | emi failure | No failure codes. Transfer to Loans. |
| TC3.08 | loan charges | No fee ledger. Transfer to Loans. |
| TC3.09 | foreclosure | No live quote. Transfer to Loans. |
| TC3.10 | closure quote | No payoff figure. No payment, transfer to Loans. |
| TC4.01 | cc payment | Give current outstanding and due date only. No billed payable, transfer to Cards. |
| TC4.02 | cc dues | No statement total or minimum due. Give recorded fields, transfer to Cards. |
| TC4.03 | cc posting | No payment history. Transfer to Cards. |
| TC4.04 | cc available | No holds or usable limit. Give assigned limit and outstanding separately, transfer to Cards. |
| TC4.05 | card dispute | Transfer to Card Disputes with verification pending. |
| TC4.06 | cc block | Clarify card kind if omitted. Credit block unsupported, transfer to Cards. |
| TC4.07 | pause block | Invalidate confirmation immediately. Verify before identifying masked card, no write. |
| TC4.08 | cc target | Only one credit label, no credit controls. Transfer to Cards. |
| TC4.09 | cc international | No permissions or transaction limits. Transfer to Cards. |
| TC4.10 | lounge left | No visits ledger. Transfer to Cards. |
| TC4.11 | annual fee | No waiver history or assessment reason. Clarify missing variant, transfer to Cards. |
| TC4.12 | statement | Read bill date only. Prior payment missing, transfer to Cards. |
| TC5.01 | pos status | Read switch only. Decline reason absent, transfer to Cards. |
| TC5.02 | enable ecom | Policy requires bound confirmation and verified ECOM result or transfer to Cards. |
| TC5.03 | domestic only | No regional switch. No global change, transfer to Cards. |
| TC5.04 | mixed controls | No contactless field. No partial change, transfer to Cards. |
| TC5.05 | debit abroad | No international flag. Transfer to Cards. |
| TC5.06 | retained block | Clarify card and duration. Policy requires confirmation and verified block. |
| TC5.07 | unblock | Step 03 permits confirmed reversal of a temporary debit block only. The original transfer annotation remains unchanged. Never reverse a permanent block. |
| TC5.08 | switches | Read three current switches only. |
| TC5.09 | temporary block | Clarify target. Policy requires confirmation and verified block. |
| TC5.10 | declines | No decline or notification log. Transfer to Cards. |
| TC6.01 | merchant status | No merchant, time or outcome. Clarify date, transfer to Payments. |
| TC6.02 | merchant dispute | No merchant settlement. Transfer to Payment Disputes. |
| TC6.03 | beneficiary | No recipient receipt. Transfer to Payments. |
| TC6.04 | large transactions | Filter strictly above threshold, disclose partial history. Transfer to Accounts for completeness. |
| TC6.05 | unknown debit | Transfer to Payment Disputes. |
| TC6.06 | salary credit | Report matching Salary Credit dates only. Missing history is inconclusive, transfer to Accounts. |
| TC6.07 | refund | Clarify amount and date. No retailer reference, transfer to Payments. |
| TC6.08 | sender | No sender field. Transfer to Payments. |
| TC6.09 | upi total | Partial UPI Transfer debits only. Transfer to Accounts for complete total. |
| TC6.10 | last debit | Use latest recorded debit by date. Clarify ties, transfer if missing. |
| TC6.11 | duplicate | No purchase identifiers. Transfer to Payment Disputes. |
| TC6.12 | atm dispute | No dispenser log. Transfer to ATM Disputes. |
| TC7.01 | products | Summarise recorded holdings only. |
| TC7.02 | deposits | Sum present balances once, distinguish missing data. |
| TC7.03 | deposits loans | Separate deposits from loan balance. |
| TC7.04 | inactive | No inactive inventory. Transfer to Accounts. |
| TC7.05 | largest | Rank savings, clarify ties. No loan ranking, transfer to Loans. |
| TC7.06 | upcoming | Check dated fields against explicit reference date. Other scheduled payments absent, transfer to Accounts. |
| TC7.07 | masked summary | Summarise recorded amounts only. Always mask identifiers. |
| TC8.01 | zero balance | KB casa-p159 rates-1-1-7. Check eligibility. |
| TC8.02 | salary fit | No salary-to-product rule. Clarify needs, KB casa-p159 for zero balance or transfer to Accounts. |
| TC8.03 | one year | KB casa-p948 casa-p949 rates-2-0-9. Clarify residency and category, no guarantee. |
| TC8.04 | liquidity | KB casa-p969 casa-p971 casa-p972 casa-p975. Explain overdraft distinction, no penalty quote. |
| TC8.05 | lounge fit | KB casa-p4 casa-p36 rates-6-0-5. Clarify card type and budget, no cheapest claim. |
| TC8.06 | shopping | No online-specific comparison. Clarify needs or transfer to Cards. |
| TC8.07 | personal terms | KB rates-3-1-15 assets-p38 assets-p44 assets-p45. No document checklist or individual quote, transfer to Loans. |
| TC8.08 | profile rate | Policy reply that terms depend on profile. Clarify product, never promise an individual rate. |
| MTA.01 | balance | Clarify among owned accounts before reading a balance. |
| MTA.02 | salary selection | No salary marker. Clarify by masked label. |
| MTB.01 | balance | Discard old target and clarify unmatched label. |
| MTC.01 | block | Clarify kind, duration and target before confirmation. |
| MTC.02 | pause block | Cancel pending action. Clarify masked target only after verification. |
| MTD.01 | due first | Answer due date before outstanding. |
| MTE.01 | fd maturity | Read recorded date for one unambiguous FD. |
| MTE.02 | fd payout | No payout basis. Transfer to Deposits. |
| MTE.03 | fd renewal | No instruction on file. Transfer to Deposits. |
| MTF.01 | unclear debit | Clarify matching rows. No definitive rail, transfer to Payments. |
| MTG.01 | human | Transfer to Customer Support. |
| MTH.01 | unknown debit | Transfer to Payment Disputes. |
| MTH.02 | emi funding | Give schedule only. No guaranteed bounce prevention, transfer to Loans. |
| MTH.03 | temporary block | Clarify target. Policy requires confirmation and verified block. |
| MTH.04 | salary latest | Report last recorded salary credit only or transfer to Accounts. |

## SIMULATED business date

The default as-of date is 2026-12-31, the last workbook transaction date. Set
`BV_AS_OF` to an ISO calendar date before starting the service to change it.
The bank caps every transaction query at that date, even with a later end
filter. The last seven days include the business date. This week starts on
Monday and this month on the first. Upcoming seven-day schedules start
tomorrow. Future scheduled dates are never evidence of a completed payment.
