# 12d · SIMULATED callers and bank records

## Progress

Implemented on `task/12d-caller` from `6920b31` against the supplied `12d-caller-admin.png` and `audit-checklists/12d-caller.md`. The live phone now binds one caller per socket. The existing console remains separate. The new bank viewer uses its own loopback service and credential.

[Browser contact sheet at 360 and 1280](12d-sheet.jpg) · [PostgreSQL and call checks](../../tests/test_caller.py) · [Chrome driver](../../scripts/live_check.js) · [Local HTTPS rehearsal](../../scripts/demo_check.sh)

## Fix 1 · Verified balance follow-ups

The audit’s two failures reproduced at `1d7261a` through `live.open_call` and `call.speech`. After a verified choice, the previous ending was present. The English question fell through to a handoff and the Hindi question started an untargeted read. Both now use the immediately preceding completed balance read. On the first workbook customer, after selecting •••• 0001, “What about the other account?” and “दूसरे खाते का बैलेंस बताओ” both return the balance for •••• 0002 without another keypad prompt.

The adapter checks proof expiry before reusing a selection. Control rechecks the current customer’s owned endings and authorizes each read. An explicit ordinal such as “second” always selects that slot. In a balance continuation, “other”, “दूसरे” and “doosre” ask for an alternative. “दूसरे नंबर के” explicitly means slot two. With three accounts, the original ordered menu is repeated so the ordinal positions stay stable. With one, the caller hears that there is no other savings account. Expired selections are cleared, and relative requests then require a fresh question. The narrow matcher leaves unrelated direct, transaction, EMI, product, owner and secret handling in place.

[Regression evidence](../../tests/test_caller.py) uses final synthetic transcripts through the live adapter and a disposable PostgreSQL seed. All ten original follow-up cases failed before the fix. After the fix, `pytest -q tests/test_caller.py -k 'spoken_balance or every_caller'` passed 20 tests. These include all 100 customers starting from the last owned account, both directions of a two-account switch, an explicit second account, expiry, reconnect, and a product-mode test that fails if the follow-up invokes the writer. The broader caller, transfer, conversation, journey, language, local adapter and readback suites passed all 236 tests. No speech provider, paid call or admin change was required.

## Operator guide

All data, verification, bank actions and queues are SIMULATED. Use an isolated PostgreSQL 16 database, a trusted computer and a private browser profile. Keep command tracing off. Never use real numbers or personal credentials. Avoid recording screens, network frames or request bodies. The local instructions use no external speech or model provider.

1. From the repository root run `uv sync --locked`. Supply `DATABASE_URL` privately in the environment. Use a different database and private directory for each installation. Back up both before upgrades. Stop calls and use one seeder at a time. The database role must be able to create and migrate the schema. Keep PostgreSQL parameter logging off.
2. Provision the verifier outside the checkout. Run this in Bash with the same private directory on each seed.

   ```sh
   set +x
   umask 077
   root=$PWD
   private="$HOME/.local/state/bharatvoice-12d"
   install -d -m 700 "$private"
   (cd "$private" && PYTHONPATH="$root" "$root/.venv/bin/python" -m bank.seed)
   ```

   The mode-0600 `.demo-codes.json` contains only opaque customer handles and random eight-digit demo codes. Keep it in protected operator storage. Use its **one-based** entry number to match the same data row in the organiser workbook’s `Customer_Master` sheet, excluding the header. Customer 001 means the first data row. Use the workbook’s synthetic mobile on the caller keypad. Issue only the corresponding credential privately to the assigned tester, separately from the invitation. Never paste the file into chat, logs, shell arguments or the app. Neither screen offers a code lookup.

   For an existing five-entry installation, put its matching private file in that directory **before** migration. The verifier checks those entries against the existing salts and digests, keeps them, and issues the remaining 95. A missing or mismatched legacy file stops the upgrade. With Compose the seeder works in `/state`. Preserve its volume with `dbdata`. For an older local Compose installation without a state volume, recover the file from the original container before recreating it and restore it in the new private state volume, owned by UID 10001. Do not delete volumes to fix a credential problem.

   A normal reseed leaves credentials, lockouts and controls intact. If a seed was interrupted, retain both the operator file and any `.demo-codes.pending` file. The latter is staged before database commit. Check which copy matches the database before distributing credentials. If recovery is impossible, an explicit `--rotate-demo` on the same seed command between sessions replaces **all 100** codes and invalidates proofs. Replace private copies securely. Rotation does not remove lockouts or undo permanent blocks.

3. Start the phone from the checkout. Open `http://127.0.0.1:8000/softphone`. Select a language, enter ten synthetic digits, then press Start call. An unmatched number may ask public questions and request support. In this free rehearsal any speech triggers a fixed permanent debit block request. Use a disposable database. Verification pauses microphone forwarding. Confirm and Cancel are separate controls.

   ```sh
   SPEECH=fake DIALOGUE=rules uv run --frozen uvicorn app.live:app --host 127.0.0.1 --port 8000 --no-access-log
   ```

4. In another terminal supply the same database location. Generate an independent random admin key of at least 32 characters in a password manager. Enter it at the silent prompt below. Keep it separate from invitation, keypad and signing keys. For regular viewing, use a database role granted only SELECT on customer, savings, debit_card, card_controls and card_write.

   ```sh
   set +x
   read -rsp 'Bank viewer key ' BV_ADMIN_KEY
   export BV_ADMIN_KEY
   uv run --frozen uvicorn app.admin:app --host 127.0.0.1 --port 8012 --no-access-log
   unset BV_ADMIN_KEY
   ```

   Open `http://127.0.0.1:8012/` as `admin` with that key. The browser uses HTTP Basic authentication. Leave this service on loopback and close the private profile to clear cached credentials. It is absent from the public phone and agent console. Change customer selects a masked ordinal. Current controls and receipts come from a single read-only, repeatable-read snapshot. The viewer checks every five seconds and on Refresh. A failed request marks a previous snapshot stale. Changing customer clears the old snapshot immediately. Times are IST. Legacy receipts have their own section because pre-migration calls could use temporary controls.

## Evidence

| Check | Observed result on disposable PostgreSQL and synthetic inputs |
|---|---|
| [Caller cohort](../../tests/test_caller.py) | All 100 workbook numbers mapped to their own private handles. All 100 received a cited public reply before authentication and passed separate silent verification. All 100 codes were distinct. No input digits in the inspected replies, public history, audit fields or captured logs. |
| Account selection | 42 single-account customers received a direct balance. 39 two-account and 19 three-account customers received only their ordered endings. Spoken digit choices selected the last offered account. Additional checks cover ordinals, Devanagari digits, expiry, follow-up target and wrong-owner proofs. |
| Original flags and migration | All 79 debit cards matched the workbook’s ECOM, POS and ATM flags. The pre-12d schema rehearsal kept all five issued digests and failure counters. All 100 upgraded codes verified. The other 21 customers have no debit card. |
| Guests | Unknown and duplicate mobiles reached public help and a support offer with no personal bank dispatch. The mixed-turn test uses a mocked writer. Invalid input cannot start a call. A second identity frame cannot rebind it. |
| Durable controls | Temporary block, unblock, ECOM enable, POS disable, ATM enable and permanent block were each confirmed separately. After each hang-up an independent SQL connection, a newly verified call and authenticated admin data agreed. Receipts matched the changed field before and after, with IST timestamps. Reseeding preserved state. |
| Failed and concurrent writes | A deferred trigger rejected COMMIT. A missing receipt forced rollback. Neither produced success. Stale revisions and replay were denied. [Control tests](../../tests/test_control.py) also exercise concurrent duplicate delivery, cancellation, expiry, permanent block, lockout, timeout before write and lost reply after commit. |
| Browser | Chrome used a synthetic mic, a real WebSocket and the real verifier. The masked caller pad precedes capture. Verification and confirmation pause the input track. The viewer observed the committed change on an automatic check after hang-up, accepted manual refresh and flagged an interrupted refresh. The TLS driver checked caller denial of admin paths and scanned logs for private inputs. |

The [contact sheet](12d-sheet.jpg) shows caller entry, silent verification, confirmation, Customer 001 after a separate confirmed temporary block, a channel change and the stale state. Full captures are ignored in `docs/reports/12d-screens/{360,1280}/` and uploaded by CI in `screens-<sha>`.

### Reproduce

Use a disposable pgvector-enabled PostgreSQL 16 database via `DATABASE_URL`, Node 22 or 24, Chrome, uv and Docker Compose. The final command starts and removes an isolated loopback HTTPS stack on ports 80 and 443.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
make test
uv run --frozen python -m scripts.integration
CAPTURE=1 uv run --frozen python -m scripts.live_check
CAPTURE=1 scripts/demo_check.sh
```

The private seed CLI passed fresh export, five-entry upgrade, rotation and repeated seed checks in a disposable schema. Gitleaks found no secrets in the branch diff. The local HTTPS/WSS rehearsal passed at 360, 390, 768, 1024, 1280, 1440 and 1920 pixels. The eight Node browser tests and the integration replay passed. The language regression check retains the old fixtures, excludes six retired SQL statements by digest and pins the updated session literals including the new public-only support copy. The original legacy language strings remain checked.

## Limits

The mobile is a SIMULATED routing hint. It proves no identity. Only a unique match is eligible for separate verification. A caller can distinguish a keypad request from a support offer. Neither discloses names or holdings. The raw frame exists transiently in the browser and server transport. The server sends only a transient digest to the lookup query and retains only the matched handle on the call. This is not a telephony integration or proof of mobile ownership.

The admin ordinal follows the fixed workbook’s sorted customer order. The operator export is a private plaintext demo file. PostgreSQL commit and filesystem rename are separate operations. Back them up together. Earlier receipts cannot reconstruct historical persistent state. The admin profile, local filesystem and database host are trusted. Tests cover synthetic text, mocked recognition and local playback. They establish no live speech accuracy, external provider behavior or hosted readiness. No AWS, deployment, paid calls or real customer data were used.
