# 13b · Judge access and SIMULATED video calls

The [13c sign-in form](13c-admin-history.md) supersedes the browser challenge described below.

## Progress

- Kept `cefa3c1` for callers whose mobile is unregistered.
- Added conditional Basic-authenticated access on the public phone socket at
  `/admin/`. The console stays on the private socket. The existing read-only
  viewer serves relative resources and rechecks its key on every request.
- Passed the demo, records and deploy test modules against disposable PostgreSQL 16
  (37 tests) and validated the Caddy configuration with an internal issuer.
  The HTTPS rehearsal also exercises the redirect and nested routes.
- The two typed calls passed with the revised transaction line. Local checks
  passed with Ruff lint and format, 2,314 pytest tests (two deprecation warnings)
  and eight Node tests. [Admin CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50649247156)
  passed the local HTTPS rehearsal on `5b873a7`.
- No AWS changes or deployment. The orchestrator supplies the optional
  `/bharatvoice/admin-key` separately.

## Guest wording on the product path

The first typed rehearsal reached the correct `PUBLIC_ONLY` decision but the
conversation planner replaced its reply with “I can't confirm that part
(balance enquiry). Would you like help from Accounts & Deposits?” The planner
now preserves the original General offer on a single protected request,
including the registered-mobile instruction from `cefa3c1`. Verification,
routing of mixed requests and transfer consent are unchanged. A mocked writer
regression and a second OpenAI rehearsal both reached the instruction.

## Rehearsal setup

[Recording script](../video/SCRIPT-v2.md) · [Typed pre-test](../../scripts/video/pretest.py) · [Chrome contact sheet](13b-sheet.jpg)

With `DATABASE_URL` set to a loopback PostgreSQL 16 database with the current
approved compact index and a role with CREATEDB, run
`uv run --frozen python -m scripts.video.pretest`. This uses the phone's local
OpenAI demo credential. The script creates a fresh database per rehearsal,
seeds it with `bank.seed`, reads the selected entry from a private temporary
operator file, and removes both on exit. The separate local KB was populated by
copying only the existing 2,408 public chunks with the approved hash. No index
build or speech calls were needed.

The calls used `DIALOGUE=cascade`, `app.live.open_call`, `policy.lookup_key`,
offered-choice handling, `spoken_turn`, `speech` and separate keypad `step` events.
No Meta fallback was enabled. The existing budget ledger at
`~/.local/state/bharatvoice/13b-video.sqlite3` enforces six cents across reruns.
The cumulative OpenAI ledger for three paired runs was 26 GPT-6 Luna requests,
173,463 input tokens, 2,095 output tokens and 11,159,770 nanodollars
(**USD 0.01115977**). The ledger estimates cost from token usage. The initial run
used 7,007,805 nanodollars. The second reached 9,424,425 cumulatively and
revealed the ₹1 lakh readback. The final run answered both readbacks and
finished without flags. No audio, recognition, provider failover or hosted
deployment was tested in these calls.

### SIMULATED customer

Amit Kumar is **Customer 012**, data row 12 in `Customer_Master` (Excel row 13,
including the header). Use the synthetic caller number in the recording script.
The private hosted operator entry must match that database. The local rehearsal
credential is disposable.

- Platinum •0017 ₹2,55,934 with ten postings, Digital •0018 ₹15,99,528 with seven.
- Debit •4861 unblocked at seed, online, POS and ATM enabled.
- FD ₹16,87,547 at 6.87%, maturity 20 July 2028. This existing deposit has its own recorded rate.
- Loan ₹15,10,858, EMI ₹20,211 on 14 May 2027, 43 paid and 50 remaining.
- Laksya credit •0936, ₹1,24,987 outstanding against ₹1,50,000.

### Final typed replies

Both English greetings were “Hello. I'm A U's automated assistant. How can I help?”

**Guest**

1. “Flexible tenure from 7 days to 10 years.”
2. “I can help with general questions. For your account details, please call from your registered mobile number, or I can connect you to support. Would you like help from General?”
3. “Regular rate chahiye ya senior citizen rate?”
4. “1 lakh rupees, sahi?”
5. After “Haan” the reply was “₹100,000, 24 mahine — regular domestic callable FD par aapko 7.00% saalana byaaj milta hai. Yeh rate 18 mahine 1 din se 24 mahine ke liye hai, jab rakam ₹3 crore se kam ho.”

**Customer 012**

1. “Flexible tenure from 7 days to 10 years.”
2. “आपके खाते का बैलेंस के लिए पहले पहचान की पुष्टि कर लूँ। कृपया सुरक्षित कीपैड पर अपना कोड डालें।”
3. After silent verification, “कौन से अंतिम अंक, 0017, 0018?”
4. “Account ending 0017 has ₹2,55,934.”
5. “1, 31, is that right?”
6. After “Yes” the reply was “On 18 December 2026, ₹20,287 was debited from your account for IMPS Transfer. On 27 November 2026, ₹9,575 was debited from your account for ATM Withdrawal. On 4 November 2026, ₹18,633 was debited from your account for ATM Withdrawal. On 11 September 2026, ₹8,342 was credited to your account for Dividend Credit. On 4 July 2026, ₹6,581 was credited to your account for Cheque Deposit. I can only see your recent transactions. Would you like help from Accounts & Deposits?”
7. “Shall I temporarily block your debit card ending in 4861? Payments and ATM withdrawals will stop. Please confirm on the keypad.”
8. After separate confirmation, “Debit card 4861 now has a temporary block.”
9. “Your EMI of ₹20,211 is scheduled for 14 May 2027.”
10. “Your fixed deposit matures on 20 July 2028.”

The tenure source was `CASA+TD KB.docx`, AU Term Deposits → 1. Fixed Deposit (FD)
→ Key Features, `casa-p948` (no page or effective date stated). The rate source
was `rates-at-a-glance_23rdApr'2026 - Copy.pdf`, Domestic fixed deposit FD
interest rate, page 2, effective 23 April 2026, `rates-2-0-12` and `rates-2-0-2`.

### Findings and limits

- “Show my last five transactions” returned only the 18 December IMPS debit.
  The existing history filter treats “last” as latest and has no row-count field.
  Use `--original` to reproduce the flagged mismatch. The script uses a date
  range instead of extending the bank contract. On the SIMULATED 31 December
  2026 business date this matches the five newest postings in the first account.
- The guest and transaction support offers were left unanswered. Neither caused
  a transfer. No clarification loop, wrong-language response or secret warning
  occurred on the final run. Amount and date checks were ordinary readbacks.
- The independent record read showed no change before confirmation, then one
  durable `UNBLOCKED` → `TEMPORARY` change on •4861 after hang-up. A separate
  offline Chrome check of the locally mounted viewer at 360 and 1280 px verified
  customer search, the first account's five newest amounts, filter persistence
  and the receipt after a confirmed SIMULATED change. The [sheet](13b-sheet.jpg)
  shows that check. It does not establish the current hosted card state.
