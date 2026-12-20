# 12-banking · SIMULATED card pauses and transaction history

## Progress

- Reproduced the English and Hindi card failures on `7e95ad7`. Scoped cancellation and stale confirmation checks pass against disposable PostgreSQL 16 schemas.
- Transaction matching and 12d regression checks in progress.

## Card pauses (#31 and #32)

The original TC4.07 and MTC.02 replies listed debit 3257 and credit 0106 after verification. “No block applied” did not explicitly acknowledge cancellation. Control already invalidated the pending request, but the dialogue replaced the cancellation reply with a lookup of both cards.

The replacement acknowledges cancellation only after Control returns CANCELLED. Without a selection it asks debit or credit without a lookup. A type answer requests only that verified ending. A pending block identifies only its bound debit card. A fresh action still requires a new confirmation.

[Offline tests](../../tests/test_banking.py) replay the case texts and MTC.01 prelude through 12d synthetic caller matching. They check both verification and confirmation interruptions. After a prepared block the original cursor is stale, a current confirm is unavailable, and direct replay returns DENIED_CONFIRMATION. SQL verifies issuance followed by invalidation, no pending row, no confirmation use or write API call, unchanged seed controls and zero receipts. The authenticated records route independently checks the cards and both receipt lists after hang-up.
