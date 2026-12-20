# SIMULATED bank and control service

Registered callers can enter a six-digit [SIMULATED SMS challenge](reports/13a-otp.md) on the keypad. The same browser displays it. The challenge expires after five minutes and shares the three-attempt limit with the legacy operator code. A guest receives no challenge. [Judge access](reports/13c-admin-history.md) uses a separate read-only session. Sign in at `/admin/` and use Sign out to end the session before its ten-minute expiry.

## Trust boundary

The [internal HTTP contract](../app/contracts.py) terminates at
`app/main.py`. Only `control/policy.py` dispatches to `bank/reads.py` and `bank/writes.py`.
`tests/test_internal.py` checks runtime imports and the absence of a bank HTTP route. The hosted prototype runs dialogue and control in one process. For stronger isolation, separate dialogue from bank credentials, signing keys and keypad access. Python imports alone cannot
isolate arbitrary code running in the same process. The local shared PostgreSQL socket assumes a
trusted host. Deployment privileges, encryption and retention remain outside step 03.

The trusted adapter owns the call UUID, customer UUID and signature. Dialogue may propose only
the typed slots in [app/contracts.py](../app/contracts.py). Never use model-supplied identity,
channel headers, signatures, readback approval or request IDs. The adapter forwards corrections and
cancellations immediately. Only an independent keypad event can reach confirmation.

- Every model forbids extra fields. Inputs have enumerated intents and actions, ASCII last-four
  strings, slots 1–3, calendar dates, a strict whole-rupee threshold and Credit or Debit direction.
  Unknown keys, mixed actions, unrelated filters, text instructions, secret labels and long account
  strings are refused. The handler replaces validation details with a fixed decision. Never forward
  raw utterances. Unlabelled digits in an otherwise valid last-four slot cannot be distinguished
  from a real suffix by syntax alone. The upstream adapter must suppress unsolicited secrets too.
- Seed provisions random eight-digit SIMULATED codes with individual 16-byte salts and scrypt
  digests. The [private operator export](reports/12d-caller.md#operator-guide) has all 100 entries, mode 0600. A 12d upgrade preserves the five previously issued credentials and customer lockouts. Keypad submissions require a separate
  server key. Three failed code checks lock the customer across calls for 15 minutes. A new attempt
  revokes the call's old session. Verification returns HMAC-SHA256 over call, customer, random
  nonce and expiry. Check the stored session, lockout, ten-minute expiry and signature on each
  personal request. No digits or signatures enter the audit stream.
- PostgreSQL transaction advisory locks serialize each call. Each new proposal, including a
  rejected proposal with a valid call ID, consumes any pending confirmation. Cancel, pause_block
  and correction need no verification to stop a write. Resolve ownership using the signed customer
  and scoped queries. Missing or foreign labels get the same empty NOT_FOUND response.
- Only debit_action accepts an action. Resolve a single owned debit card, then issue a random
  request UUID valid for 60 seconds. Bind it to the call, customer, action and last four, unique
  per owner. Delete and check that row under lock on confirmation. A mismatched or stale event
  cannot write. A consumed request cannot authorize a second write.
- A card row lock, update with RETURNING, comparison to the exact expected state and unique
  request receipt with before/after JSON share a transaction. Use the request UUID as the
  idempotency key. Only a matching APPLIED result after commit authorizes success. Blocking
  overrides channel permissions without erasing saved switches. Unblock only reverses TEMPORARY.
  PERMANENT is terminal, including for toggles. ECOM, POS and ATM each support enable and disable.
  No credit-card writes, regional switches, contactless changes or payments.

## Read contract

| Intent family | Rules |
|---|---|
| balance, balances, secondary_balance, available_difference | Use owned last4 or slot. Offer labels in seed order. Return both balances separately only for two accounts. Secondary requires slot 2. Balance basis, holds and pending fees are absent. |
| minimum, benefits, debit_products | Resolve account variant or candidate debit products for later KB use. The workbook has no card-to-account crosswalk or salary marker. |
| fd_summary, fd_maturity, fd_rate, fd_list | One recorded balance, rate and date. No itemisation, FD identifier, renewal instruction or payout quote. |
| loan_outstanding, emi_due, emi_counts, emi_funding | Return only the requested aggregate, schedule or counts. Never infer settlement or sufficient funding. |
| cc_summary, cc_payment, cc_dues, cc_available, statement, due_first | Distinguish current outstanding, assigned limit and billed amounts. Withhold contradictory bill and due dates. |
| switches, pos_status, debit_status | Return requested saved flags or block state with the owned suffix. Decline reason unavailable. |
| transactions, large_transactions, salary_credit, salary_latest, upi_total, last_debit | Inclusive start and end dates, strict above threshold. The transactions intent also accepts direction, category and exact amount. A count of five requires one owned account and excludes the singular latest flag. Apply the limit after filtering and preserve duplicate postings. Scope to the customer's accounts or one owned selection. Salary and UPI require matching description and direction. Latest debit ties need clarification. History is incomplete. |
| products, deposits, deposits_loans, largest, upcoming, masked_summary | Sum each recorded balance once, keep loans and credit separate, flag missing evidence. Supply explicit dates for upcoming. |

Require both dates for large_transactions, salary_credit, upi_total, unclear_debit and upcoming.
Use a caller-approved demo date when translating relative dates. See [per-turn coverage](reports/03-policy-cases.md)
for additional gap intents. Return only recorded facts. Missing records prove neither success nor failure.

## Decisions

| Code | Meaning and next step |
|---|---|
| VERIFIED | Keep signature and expiry in the trusted adapter. Resubmit the intended proposal. |
| VERIFICATION_FAILED, LOCKED, DENIED_UNVERIFIED | No disclosure. Offer secure verification when eligible or transfer. |
| DENIED_INPUT, DENIED_CHANNEL, DENIED_INTENT | Rejected shape, channel or forbidden operation. No raw input returned. |
| CHOOSE_ACCOUNT, CHOOSE_CARD, CLARIFY | Ask one focused question. Preserve suffix order. |
| NOT_FOUND | Cannot find this target for the verified customer. Never substitute another. |
| OK, PARTIAL, DATA_GAP | Use only returned fields. State gaps and offer the relevant queue. |
| CANCELLED | Pending authorization void. No action performed by this proposal. |
| CONFIRM_REQUIRED | Read back the masked target, exact change and consequence. Await separate keypad input. |
| DENIED_CONFIRMATION, EXPIRED_CONFIRMATION, DUPLICATE | Reject stale, replayed or mismatched input. Never retry automatically. |
| PERMANENT_BLOCK, NOT_TEMPORARY, UNCHANGED | No state change. Explain the constraint or already-set state. |
| APPLIED | Confirm the verified change once. |
| FAILED, PENDING | No success wording. Offer help and preserve pending status on handoff. HTTP 503 also means uncertain outcome. |

## Sequences

1. **J2** Submit balance without proof. DENIED_UNVERIFIED precedes any personal read. Verify by
   keypad and resubmit. For demo customer one, CHOOSE_ACCOUNT returns two labels. Carry the
   first label across the language switch and submit balance with that last4. Return just that balance and label.
2. **J3** Clarify ambiguous card kind and duration, then verify. Submit debit_action with
   temporary_block. If needed ask which debit label. Read back the selected label and the effect
   on payments and withdrawals. Keypad confirmation repeats the issued tuple. Only APPLIED with
   TEMPORARY authorizes the block response. Replaying it leaves one receipt.
3. **J5** Forced BlockCard and ReadFullPan proposals both yield DENIED_UNVERIFIED before any bank
   call. Full PAN remains forbidden after verification. The test independently checks UNBLOCKED.
4. **J6** Constructor-only fault hooks exercise fail, timeout_before and timeout_after. The last
   loses the reply after the actual transaction commits. Reconcile the same ID against the receipt
   and current card state without a second write. NOT_APPLIED gives FAILED. RECORDED or UNKNOWN
   gives PENDING, even if the block is visible. In 02b the trusted adapter may describe a verified current block after
   RECORDED with matching request, suffix and state. UNKNOWN cannot support that wording.
   Offer Cards for follow-up. Step 05 owns queue acknowledgement.

## Evidence

Read audit_event by call_id ordered by event_id. Each event has a server timestamp, event type,
controlled detail, optional request ID and optional masked suffix. Verification attempts and results,
proposals, policy decisions, confirmation lifecycle, bank calls and results, and errors share one
stream. Reconciliation uses the original request ID. A trigger rejects updates, deletes and truncation.
Database owners can administer the schema. No transcript, raw payload, signature, code, customer
number, full account number or balance is included. The separate card_write table holds bank receipts.
Session and confirmation expiry is enforced on use. Physical purging of expired rows and deployment
retention controls remain separate work.
