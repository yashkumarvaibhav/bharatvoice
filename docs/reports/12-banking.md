# 12-banking · SIMULATED card pauses and transaction history

## Progress

- Reproduced the English and Hindi card failures on `7e95ad7`. Scoped cancellation and stale confirmation checks pass against disposable PostgreSQL 16 schemas.
- Matched posted transactions to independent SQL and the workbook in three demo weeks. Added synthetic boundary rows in a disposable schema.
- Compared 186 offline attempts at the base and after the banking changes. Only the six English and Hindi target turns differed. See the [SIMULATED before and after evidence](12-banking-replay.json).
- The 12d caller and records suites passed alongside the new cases. The gate is the [branch CI run on the submitted tip](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-banking).

## Card pauses (#31 and #32)

The original TC4.07 and MTC.02 replies listed debit 3257 and credit 0106 after verification. “No block applied” did not explicitly acknowledge cancellation. Control already invalidated the pending request, but the dialogue replaced the cancellation reply with a lookup of both cards.

The replacement acknowledges cancellation only after Control returns CANCELLED. Without a selection it asks debit or credit without a lookup. A type answer requests only that verified ending. A pending block identifies only its bound debit card. A fresh action still requires a new confirmation.

[Offline tests](../../tests/test_banking.py) replay the case texts and MTC.01 prelude through 12d synthetic caller matching. They check both verification and confirmation interruptions. After a prepared block the original cursor is stale, a current confirm is unavailable, and direct replay returns DENIED_CONFIRMATION. SQL verifies issuance followed by invalidation, no pending row, no confirmation use or write API call, unchanged seed controls and zero receipts. The authenticated records route independently checks the cards and both receipt lists after hang-up.

For standalone TC4.07, the caller never says “credit”. The assistant asks for the type instead of inferring it from the test group. With verified credit context it gives 0106 only. With a prepared debit block it gives 3257 only. The SIMULATED bank rejects an unscoped label request and mismatched type and ending. A cancellation timeout offers Cards without claiming cancellation. Protected replies bypass public synthesis. The microphone is paused at keypad steps, so the pending-confirmation tests use replacement text turns. The unselected cases use the speech adapter with synthetic transcripts.

## Strict thresholds (#33)

The starting SQL already enforced owner, `amount > above` and the business-date ceiling. With the default date, the exact English and Hindi prompts returned the correct EMI debit and a generic offer, but never identified the account. Other inputs exposed missing third-slot selection, a stale slot combined with a new ending, and a Hindi first-account phrase routed to card switches. A single undated match could also drop the offer. [History handling](../../dialogue/history.py) now checks returned amounts, dates, direction and masked labels before speaking. The reply identifies each posting and explicitly offers Accounts & Deposits for a complete statement, including on empty results. Acceptance creates a verified SIMULATED queue receipt. An empty result proves nothing beyond the available records.

With no selected account, “all transactions” spans the verified owner's savings accounts. A singular account request with several possible targets asks for an owned ending. A current selection persists across follow-ups until replaced, explicitly broadened or expired. The bank applies the filters before returning rows. Identical postings in one threshold answer remain distinct.

### Seed comparison

The first synthetic caller owns 0001 and 0002. The English and Hindi TC6.04 tests read that caller's stored rows independently, filter in Python, and compare the exact ordered spoken dates, directions, descriptions, endings and amounts. Both ends of each seven-day period are inclusive.

| SIMULATED window in 2026 | Recorded amounts strictly above ₹5,000 | Other rows in window |
|---|---|---|
| 25–31 December | 0001 · 27 December · EMI Debit · debit ₹11,902 | None |
| 13–19 December | No matching record | None. The 27 December debit is in the future. |
| 9–15 July | 0002 · 14 July · Dividend Credit · credit ₹9,775 | 0001 · UPI Transfer ₹2,219 and 0002 · Mobile Recharge ₹737, both debits |

For 25 November–1 December the added SIMULATED rows include two identical ₹5,001 debits and one ₹5,002 credit on 0001, plus a ₹6,001 credit on 0002. The tests exclude ₹4,999 and exactly ₹5,000, the day before and after the window, and a different caller's ₹8,001. They check account changes, an unavailable ending, third accounts, zero threshold, credit-only requests and clarification of unsupported comparisons. The [12d records tests](../../tests/test_records.py) reconcile the original 100 profiles, 177 accounts and 1,742 rows independently of the extra test postings.

## Evaluation and reproducibility

- Run `DATABASE_URL=postgresql:///postgres uv run --frozen pytest -q tests/test_organiser_cases.py tests/test_banking.py tests/test_legacy_languages.py tests/test_caller.py tests/test_records.py --tb=short` against local PostgreSQL 16 with permission to create a disposable schema. All 88 passed before the final account-continuity test was added. The [protected speech suite](../../tests/test_private_voice.py) passed all 26 with simulated audio.
- Run `uv run --frozen python -m scripts.benchmark.organiser_cases --fix2 organiser --replay /tmp/after.jsonl` and repeat in a clean archive of `7e95ad7` with a separate output. Compare `steps` by attempt and ID between those outputs. The runner's own difference list is relative to the older 11a recording. Both replays already differed from that recording on 18 attempts outside this group. No provider access, reservations or fresh judging.
- The original checker accepted the revised TC4.07 and TC6.04 turns on the demo date. Its MTC.02 check required one final state to equal both `clarify` and `cancelled`. The [additional check](../../scripts/benchmark/organiser_score.py) accepts a combined cancelled reply only with the Control receipt, cancellation words, a debit-or-credit question and no confirmation use. [Negative tests](../../tests/test_organiser_cases.py) remove each of those safeguards in turn. The historical 07z replay scores still match their committed records.
- Regrading the same original TC6.04 replies at 19 December reproduced “transaction does not match request” in both languages. At 31 December both matched. Some export paths used the ledger day. New captures store the actual call business date, and export rejects mixed dates. Historical files keep their existing date rules. This demonstrates a cause of the mismatch without establishing which date an external run used.
- The first [CI run](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50627376161) failed two legacy literal checks. The [updated guard](../../tests/test_legacy_languages.py) accounts for the exact retired patterns and card templates, pins the revised literal sets and preserves the original fixtures and prompt checks.

### Account continuity rerun

The [second CI run](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50628065559) and local full suite exposed four follow-up regressions. Copying the slot from a verified balance reply erased the caller's explicit ordinal because that reply carries only the ending. The fix preserves the selected slot until the caller supplies a new target. The transfer guard, banking and language checks passed locally (66 tests). A separate new 12d test then passed for second balance → second-account transactions → explicit first ending → verification expiry without reusing that ending. The final branch run includes all these tests.

## Limits

These checks use synthetic text, local SIMULATED services and saved offline proposals. They do not measure microphone recognition, playback, paid providers or hosted behavior. Unsupported or ambiguous thresholds require clarification. The organiser workbook has limited history and no guarantee of completeness. No UI edits, AWS activity, deployment or real data.
