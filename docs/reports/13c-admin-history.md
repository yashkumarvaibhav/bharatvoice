# 13c · Bank records sign-in and recent transactions

## Progress

The SIMULATED viewer now has a sign-in form and revocable sessions. Counted transaction reads now ask for one owned account and retain matching duplicate entries. These are task-branch changes only. See the [empty sign-in screens](13c-sheet.jpg) and [branch CI runs](https://github.com/yashkumarvaibhav/bharatvoice/actions?query=branch%3Atask%2F13c-admin-history).

## Bank records

Open `/admin/` over HTTPS. Use the existing operator credentials. A bad attempt clears the password and displays a generic inline error. Sign out clears the displayed customer, search results and pending reads, revokes the session on the server and expires its cookie. If the request fails, the records stay hidden and the button offers a retry. A denied refresh or search returns to sign-in.

The previous browser challenge is gone. Only the sign-in shell, its script and shared stylesheet are available before authentication. The [admin service](../../app/admin.py) requires same-origin JSON POSTs for sign-in and sign-out. It sets a host-only Secure, HttpOnly, SameSite=Strict cookie scoped to `/admin/`. The cookie contains a random identifier with a fixed ten-minute lifetime. Page refresh does not renew it. Only keyed digests and expiry times live in process memory. Restarting the single server process signs everyone out. The 129th active session evicts the oldest. Browser password managers remain under the operator's control.

Missing, short or shared keys keep the viewer disabled. The viewer uses the same masked read-only snapshots. The call socket, private console and bank mutation paths are unchanged.

## Recent history

Try “last 5 transaction”, “last five transactions”, “मेरे पिछले पाँच लेनदेन बताइए” or “Mere pichhle paanch transactions batao”. Verify on the keypad, then select an account if asked. An explicit owned account or applicable prior choice can resolve the request directly.

The [local parser](../../dialogue/history.py) binds five to a posting noun before extracting dates and amounts. [Control](../../control/policy.py) permits the count only for transactions and rejects a simultaneous singular latest flag. The [bank](../../bank/reads.py) checks ownership and filters before limiting results. Dates descend, with descending source row for same-day ties. The workbook has no posting times. A singular latest request still asks for clarification on a tie. Zero matches and fewer than five matches are explained against the available history. Duplicate rows remain separate in protected local speech. Other requested counts are outside this change.

## Verification

- Run `uv run --frozen pytest -q tests/test_recent.py tests/test_banking.py tests/test_private_voice.py tests/test_reads.py tests/test_transfer_guard.py tests/test_legacy_languages.py tests/test_demo.py tests/test_records.py tests/test_caller.py` with disposable PostgreSQL 16. The [count tests](../../tests/test_recent.py) cover the call path, role of each number, single and multiple accounts, filters, ties, duplicate rows, short results, ownership and the local speech flag. [Admin tests](../../tests/test_demo.py) cover direct reads, origin checks, expiry, rotation and replay after logout.
- `CAPTURE=1 uv run --frozen python -m scripts.live_check` passed with fake speech, including viewer filtering, stale data and sign-out at 360 and 1280 px. `CAPTURE=1 scripts/demo_check.sh` passed the disposable local HTTPS/WSS rehearsal at seven widths. [Chrome](../../scripts/records_check.js) checks the sign-in flow at 390 and 1440 px over HTTPS. The raw empty captures are in the CI screens artifact.
- The [first CI run](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50656916585) flagged the changed parser literals. The updated [language guard](../../tests/test_legacy_languages.py) pins the revised history module. Both legacy checks pass locally with the original fixtures and no additional retired literals.

These tests use synthetic records and simulated recognition. They measure neither microphone accuracy nor speech quality. No hosted changes or paid calls were made.
