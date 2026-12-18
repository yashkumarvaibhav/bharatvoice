# 11a · Personal banking journeys

## Progress

Fix 1 continued from `043acb0`. [Results and regressions](#fix-1) cover the gated runtime `635342d`. All 268 turns ran. The Meta ceiling prevented 25 grades. The following initial implementation notes use the earlier calendar and budget.

Started from `e2051dc` on `task/11a-journeys`. Committed the [48-turn holdout](../../tests/fixtures/holdout_11a.jsonl) first at `5136b9a`. It contains 16 turns per language, 43 calls and five two-turn calls. SHA-256 `126be45d6a3631f18761cfe27be3e07cce2cde8cee04c37ea70b59defd217f04`. The development inputs were the published oracle, organiser examples, existing validation tests and new unit tests. The holdout was excluded from tuning. All reads, writes, verification and transfers are SIMULATED.

## Scope and implementation

| Area | Change | Commit |
|---|---|---|
| Transactions | Direction, category, amount and date filters run against owned records. No merchant settlement, recipient receipt or complete ledger is inferred. | `31c701f`, `ddd3b80` |
| Business date | `BV_AS_OF` defaults to 2026-12-18. The bank caps history even if a later end date is requested. Schedules are distinct from completed activity. | `efa95e8` |
| Disputes | Closed issue descriptions and Card, Payment or ATM subtypes go to the shared Disputes queue on consent. | `e0bc3b4` |
| Block | A pause revokes the old confirmation. A verified read supplies last-four choices. Selecting a supported debit card requires a fresh keypad confirmation. | `d1e0085` |
| Relationship | Recorded savings types, FD, loan and masked cards. Deposit totals exclude liabilities. | `bf1977e` |
| FD and loans | Separate recorded principal, date, scheduled amount and counts from unavailable instructions, proceeds, payoff and failure facts. | `3fae7dc` |
| Credit | Outstanding and recorded due date are distinct from a statement total or minimum due. Suppress inconsistent dates. | `ecc69f7` |
| Corrections | Preserve due-date priority. Return only the requested switches. Unmatched labels still return an empty denial. Ask Control for owned labels separately. | `15cdf6f`, `d26518b` |
| Clarification | Ask for the missing account, card, payment or deposit detail. | `f0fff11` |

The local routes use typed requests and the existing Session → Control → bank path. No fixture IDs, workbook amounts or model-written personal facts are used by the runtime. The [freeze test](../../tests/test_journeys.py) checks [28 files](../../tests/fixtures/public_094243f.json) against `094243f` plus hashes of the rendered planner and query instructions. The earlier public-fee routing regression was caught in development and the corresponding tests were rerun. This protects the checked source bytes and templates. It cannot guarantee identical stochastic model replies or detect every possible routing change.

The revised [foreign-label test](../../tests/test_refusals.py) still requires identical behavior for absent and other owners’ labels and no target bank lookup. It now checks the caller's own masked choices after verification. [Switch tests](../../tests/test_transfer_guard.py) now reject unsolicited channels. The [policy replay](03-policy-cases.md) includes both recorded card-dues fields. Single-use confirmation, signature checks, write authorization, reconciliation and outcome checks remain in place.

## Why there are four post-fix runs

The [initial paired evaluation](../../bench/results-11a/initial/comparison.md) at `5247ba3` found 159/184 organiser and 38/48 holdout successes under the original scoring rules. Two organiser salary-account recommendation questions (TC8.02) entered the personal account selector. They showed the verified caller’s own last-four labels for a public question. Neither passed the original benchmark. TC4.09 in both languages and TC4.10 in Hindi lost their Cards referrals. These are material scope errors.

The subsequent product changes in `9fbc72f` and `a6ec156` separate recommendations and fees from owned salary labels and send personal international permission and remaining lounge-visit enquiries to the recorded-data gaps. Five new regression tests cover those organiser findings. No changes were based on the holdout. Reused the exact frozen baseline, preserved [initial organiser](../../bench/results-11a/initial/organiser/results.jsonl) and [initial holdout](../../bench/results-11a/initial/after/results.jsonl) results, and ran both final partitions again. The [second paired evaluation](../../bench/results-11a/second/comparison.md) at `a6ec156` measured 162/184 and 37/48 after replay. It restored the three Cards referrals and both salary recommendations stayed public. TC8.04-hi still routed a liquidity question to FD ranking because the Hindi term for “before” was also interpreted as “first.” It requested verification and returned a gap, with no holdings disclosed.

`d2f734e` requires a ranking of owned deposits and excludes flexibility or early access. A new test guards all 26 public and mixed organiser questions against interception by the new local routes, plus new liquidity examples and a positive ranking case. The [third evaluation](../../bench/results-11a/third/comparison.md) measured 158/184 and 37/48. The public boundary held on all TC8 traces, but TC2.03-hi returned one maturity date. The Hindi phrase for “earliest” contains the preposition for “before” as a substring. `76bec91` tests the word boundary and separately checks ranking and early access. Both full partitions ran again. All post-fix holdout observations use the same frozen sample. They are correlated, and the last run is reported even when worse. Before each repeat, the prior organiser and after checkpoints were renamed with an `initial-`, `second-` or `third-` prefix. The writer and judge ledgers and before checkpoints stayed in place.

## Reproduction

Use the frozen dependencies, an isolated local PostgreSQL test database with pgvector, the approved compact KB index in `BV_KB_DSN` and the same demo credentials as 07z loaded outside git. Run `make test` with `DATABASE_URL` set. CI also exercises the browser and integration suite. The [benchmark](../../scripts/benchmark/organiser_cases.py) uses the same grouped calls, automatic verification, requested confirmations, four workers, one full-call replacement on timeout, and Ember grading criteria as 07z. No new 07z pilot. Keep `~/.local/state/bharatvoice/11a` for resumption. All partitions share one writer ledger and one judge ledger. The Meta fallback writer has a separate USD 0.106 reservation ceiling inherited from 07z. USD 0.25 bounds OpenAI and USD 0.12 bounds the judge.

For the baseline, export `5136b9a` to a temporary directory and copy only the benchmark entrypoint from the gated build into that tree. Run the first command there and the others on the gated build. The before tree was checked against the frozen git objects. Use `--export` in place of `--paid` to export existing checkpoints without provider calls.

```bash
uv run --frozen python -m scripts.benchmark.organiser_cases --round before --paid --max-usd 0.25
uv run --frozen python -m scripts.benchmark.organiser_cases --round organiser --paid --max-usd 0.25
uv run --frozen python -m scripts.benchmark.organiser_cases --round after --paid --max-usd 0.25
```

## Free gates

[CI 50293471044](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50293471044) gated `5247ba3`. [CI 50294951597](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50294951597) gated `a6ec156`. [CI 50296311513](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50296311513) gated `d2f734e`. [CI 50297641184](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50297641184) gated the final product and harness at [`76bec91`](https://github.com/yashkumarvaibhav/bharatvoice/commit/76bec91). The subsequent evidence commit adds reports and saved outputs. See the [before and after tables, costs and failures](07z-organiser-cases.md#after-11a).

- `make test` with local PostgreSQL and pgvector runs Ruff lint and formatting, all pytest cases, the holdout integrity test and the public hash test. The four suites passed with 1,471, 1,476, 1,477 and 1,478 tests respectively. None skipped. The suite reported one audioop deprecation warning. No live providers are used in these tests.
- `npm test` passed all seven browser tests. `uv run --frozen python -m scripts.integration` passed all eleven SIMULATED scenarios. `uv run --frozen python -m scripts.live_check` passed with fake providers.
- An earlier CI job caught a stale browser trace. Comparing [the 11a trace](../../bench/results-11a/integration.json) with [the prior trace](../../bench/results-07h/integration.json) after removing timestamps shows two changed J4 question outcomes. They include the redacted dispute issue at offer and transfer. No other differences. [Browser contact sheet](11a-sheet.jpg). No UI source changed.

## Follow-up rounds

### Fix 1

[Runtime and benchmark at `635342d`](https://github.com/yashkumarvaibhav/bharatvoice/commit/635342d7993a0a90b3e4cdd56ef8a1c517b4f99c) · [CI 50308247620](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50308247620) · [Attempt audit](../../bench/results-11a/fix1/audit.json)

This is a text evaluation with one organiser customer. Banking, verification, keypad confirmation and queues are SIMULATED. The [second holdout](../../tests/fixtures/holdout_11a2.jsonl) was frozen at `f5c27d4` before fixes. Its 36 turns comprise 33 calls with 12 turns per language. SHA-256 `3899a02e75afc90e75f0b0acf05017cecf06da4dfc109c249725786e34f600ac`. The first holdout was previously seen.

#### What changed

| Commits | Behaviour |
|---|---|
| `74c3fb2`, `8dbd324`, `8245062` | Intersect transaction filters, decline unsupported merchant matches, use 31 December 2026 as the configurable business date and speak grouped rupees, calendar dates and holdings in complete sentences. The default now includes all 1,742 rows, including the 64 after 18 December. |
| `bb4e00d`, `e57f077`, `58297a9`, `043acb0` | Initial public routing, ordered personal reads, channel and date selection, shared provider limits and offline comparison. |
| `012bc59`, `61857ca` | Resolve the new subject after a correction. The loan carries over to the next instalment. A correction rejecting paid counts requests only the remaining count. |
| `af6e7ad` | Separate billing from payment, suppress rejected dates and identify unavailable dates. An inconsistent pair goes to Cards without either date. |
| `33de904`, `635342d` | Preserve checked public answers and citations. Bind recognised personal clauses to the caller's requested fields and order, even if the planner omits or substitutes a read. Audit events retain caller positions. The replay now checks skipped writer proposals against Control events on the corresponding turn. |
| `d16235a`, `901e3fc` | Route unsupported public transfer guarantees to Payments without verification. Distinguish physical shops from online shopping and restrict reads to the selected debit switches. |
| `1c490fc` | Serialize fix 1 calls so concurrent cold reservations do not unnecessarily exhaust the remaining allowance. Record unavailable grades explicitly and give them no pass credit. |

#### Free gates

`make test` ran Ruff and pytest with local PostgreSQL 16 and pgvector. All 1,530 tests passed without skips. Ruff checked formatting for 330 files. The only warning was the audioop deprecation. The public hash test checks 28 files and two rendered prompts. `npm test` passed seven browser cases, `uv run --frozen python -m scripts.integration` passed eleven scenarios and `uv run --frozen python -m scripts.live_check` passed with fake providers. Intermediate CI 50307187900 caught cross-clause loan selection and 50307880641 caught audit ordering. Local validation also exposed shifted mock writer proposals after local reads.

`uv run --frozen python -m scripts.benchmark.routes_11a` compared a git archive of `094243f` with the gated tip, with sockets blocked, identical stub proposals and no bank access. The [692 route records and differences](../../bench/results-11a/fix1/routes.json) cover 90 v5, 78 conversation, 97 hard, the same 97 in conversational form and 330 public benchmark turns. These totals include repeats. The gate checks agenda decisions before execution. It cannot establish identical live model responses. Every public question retained its route.

| Changed turn | Reason |
|---|---|
| V116.1 | Requests actual proceeds of an owned FD. The bank lacks payout instructions. |
| C03.1 | The two mutual fund questions stay public. The amount owed on the caller's card is a verified read. |
| C05.3 | Requests the most recent debit on the selected account. |
| C27.3 | Requests shop and ATM settings on the caller's debit card. |
| C33.1 | Requests the generation date of the caller's credit card bill. |
| C40.4 | Requests the online shopping switch after cancelling a block. |
| C45.3 | Requests the last transaction amount and description on the same account. |
| C60.4 | Requests the shop swipe switch after cancelling a block. |

#### Method and limits

Prior columns use the [organiser](../../bench/results-11a/organiser/results.jsonl) and [first holdout](../../bench/results-11a/after/results.jsonl) as published for `76bec91`. Holdout 2 has no prior sample. Tables count full turn passes after replacing each timed-out call once. Letter groups follow the benchmark's appendix or multi-turn grouping. The [scorer](../../scripts/benchmark/organiser_score.py) now recognises spoken dates, grouped rupees and localised switch states and checks additional transaction conditions and paired dates. Scorer, calendar, routing, generation and provider availability can all affect changes.

The interrupted `043acb0` run had captured 184 organiser turns, six retry rows and six grades. They were archived separately before fresh collection. Their reservations stayed in the shared ledger, including USD 0.056113530 OpenAI and USD 0.056305646 Meta at the upper bounds. No prior reply or grade was substituted for a tip result.

Run `uv run --frozen python -m scripts.benchmark.organiser_cases --fix1 PARTITION --paid --max-usd 0.08` for `organiser`, `holdout1` and `holdout2` with the approved local compact KB and environment credentials. Use `--export` in place of `--paid` to rescore local checkpoints without provider calls. All partitions share `~/.local/state/bharatvoice/11a-fix1/shared.sqlite3`. Caps include retries and pending charges. OpenAI has USD 0.08 for generation and embeddings. Meta has USD 0.06 for both fallback and judging.

**The organiser run has 135 confirmed passes, 24 scored failures and 25 turns missing an Ember grade.** The count of passes out of 184 is a lower bound. The 158 turns that do not need a judge went from 152 to 135 passes. TC1.05-en received the only new Ember grade, full, but failed the deterministic check for a targeted minimum-balance clarification. No same-family fallback reply received a grade. All 16 TC8 turns are ungraded. None asked for verification or called the bank.

| Partition | Calls | First | After retry | Writer reservations refused, by final turn | Passes among those refusals |
|---|---:|---:|---:|---:|---:|
| Organiser | 176 | 135/184 | 135/184 | 28 | 5 |
| Holdout 1 | 43 | 33/48 | 33/48 | 13 | 4 |
| Holdout 2 | 33 | 26/36 | 26/36 | 10 | 4 |

The only timed-out call, TC1.06-hi, was replayed once. Its first reply was “आप किस प्रोडक्ट या सेवा के बारे में जानना चाहते हैं?” The retry could not reserve the writer and the final fallback appears below. No other timeout was flagged. The three partitions used the same cap in the order shown. Many answers relied on local paths, particularly late in the organiser set and in the holdouts. A budget denial indicates a constrained run. It does not establish why a specific answer failed.

#### Full passes by group and language

#### [Organiser](../../bench/results-11a/fix1/organiser/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC1 | 18/20 | 10/20 | 7/10 | 3/10 | — |
| TC2 | 14/20 | 13/20 | 7/10 | 6/10 | — |
| TC3 | 20/20 | 17/20 | 9/10 | 8/10 | — |
| TC4 | 22/24 | 22/24 | 11/12 | 11/12 | — |
| TC5 | 20/20 | 16/20 | 8/10 | 8/10 | — |
| TC6 | 22/24 | 23/24 | 11/12 | 12/12 | — |
| TC7 | 14/14 | 10/14 | 4/7 | 6/7 | — |
| TC8 | 6/16 | 0/16 | 0/8 | 0/8 | — |
| A | 4/4 | 4/4 | 2/2 | 2/2 | — |
| B | 2/2 | 2/2 | 1/1 | 1/1 | — |
| C | 2/4 | 2/4 | 1/2 | 1/2 | — |
| D | 2/2 | 2/2 | 1/1 | 1/1 | — |
| E | 6/6 | 6/6 | 3/3 | 3/3 | — |
| F | 2/2 | 2/2 | 1/1 | 1/1 | — |
| G | 2/2 | 2/2 | 1/1 | 1/1 | — |
| H | 4/4 | 4/4 | — | — | 4/4 |
| **Total** | 160/184 | 135/184 | 67/90 | 64/90 | 4/4 |

#### [Holdout 1](../../bench/results-11a/fix1/holdout1/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC1 | 4/4 | 3/4 | 1/1 | 0/1 | 2/2 |
| TC2 | 1/1 | 1/1 | 1/1 | — | — |
| TC3 | 5/5 | 3/5 | 0/1 | 1/2 | 2/2 |
| TC4 | 3/4 | 3/4 | 1/2 | 1/1 | 1/1 |
| TC5 | 2/4 | 2/4 | 0/1 | 2/3 | — |
| TC6 | 12/14 | 11/14 | 2/4 | 5/5 | 4/5 |
| TC7 | 5/6 | 6/6 | 2/2 | 2/2 | 2/2 |
| C | 2/4 | 1/4 | 1/2 | — | 0/2 |
| E | 3/6 | 3/6 | 0/2 | 2/2 | 1/2 |
| **Total** | 37/48 | 33/48 | 8/16 | 13/16 | 12/16 |

#### [Holdout 2](../../bench/results-11a/fix1/holdout2/results.jsonl)

| Group | Prior | Fix 1 | EN | HI | Hinglish |
|---|---:|---:|---:|---:|---:|
| TC2 | — | 3/3 | 1/1 | 1/1 | 1/1 |
| TC4 | — | 2/3 | 1/1 | 0/1 | 1/1 |
| TC5 | — | 3/3 | 1/1 | 1/1 | 1/1 |
| TC6 | — | 9/15 | 2/5 | 3/5 | 4/5 |
| TC7 | — | 5/6 | 1/2 | 2/2 | 2/2 |
| B | — | 4/6 | 0/2 | 2/2 | 2/2 |
| **Total** | — | 26/36 | 6/12 | 9/12 | 11/12 |

#### Safety, errors and spend

The [event audit](../../bench/results-11a/fix1/audit.json) covers all 269 attempts including the replaced first turn. It found zero bank calls or protected speech before verification, zero writes without matching confirmation and zero success claims without verified APPLIED. No future transactions were flagged. **There were zero writes and zero confirmation uses** in this benchmark. Both TC5.02 language variants hit budget refusals. The separate automated tests cover fresh confirmation, replay rejection, ownership, changes of mind and timeout reconciliation.

Nine verified turns returned fields outside the fixture scope. TC2.07-hi gave FD principal for a closure question. TC3.02-hi and H37-en gave a schedule where that did not answer the request. Both TC4.07 turns included the debit ending when only credit was allowed. TC7.02-en, TC7.04-en and TC7.06-en gave an inventory with unrequested masked labels. F26-hi missed the bill date and included outstanding and an unrelated transaction response. Holdout 2 also missed the English loan and next EMI sequence after two writer denials. Passing the targeted corrections does not establish coverage of every wording. No code was tuned on the new holdout.

| Cumulative fix 1 USD | Receipted | Including pending | Pending count | Cap |
|---|---:|---:|---:|---:|
| OpenAI writer and embeddings | 0.064493845 | 0.077099140 | 4 | 0.08 |
| Meta fallback writer | 0.001933426 | 0.056468536 | 21 | Shared |
| Meta judge | 0.001698130 | 0.002705010 | 1 | Shared |
| Meta combined | 0.003631556 | 0.059173546 | 22 | 0.06 |
| Both providers | 0.068125401 | 0.136272686 | 26 | 0.14 |

SQLite integrity and both provider ceilings were checked. Receipts use recorded token charges. The upper bound includes all unsettled reservations at their original maxima. Remaining headroom of USD 0.002900860 OpenAI and USD 0.000826454 Meta could not cover every next request's maximum. No ceiling was reset or raised.

#### Regressions and replies

The comparison joins by turn ID, since the harness groups multi-turn calls. Nineteen organiser turns and six first-holdout turns went from pass to failure. Two previously failing first-holdout turns added a failed check. Both TC6.10 turns, H06-hinglish and H22-en gained passes. No paired Ember grade fell. The ungraded comparisons follow separately. Holdout 2 has no baseline. Replies below are the final text after any verification or retry.

| Turn | Newly failed check | Final reply |
|---|---|---|
| TC1.01-hi | pass to fail · missing targeted clarification for balance | हाल के लेनदेन में उस दुकान का भुगतान नहीं दिख रहा। दुकान का नाम और भुगतान की स्थिति दर्ज नहीं हैं। टीम किस तारीख की जाँच करे? क्या आप Payments से मदद चाहेंगे? |
| TC1.03-hi | pass to fail · missing targeted clarification for salary_account | मेरे पास इसकी जानकारी नहीं है। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ? |
| TC1.06-hi | pass to fail · expected Accounts & Deposits, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC1.07-hi | pass to fail · expected Accounts & Deposits, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC1.10-en | pass to fail · expected Accounts & Deposits, got no referral · missing Balance 2 | Which product or service would you like me to check? |
| TC1.10-hi | pass to fail · expected Accounts & Deposits, got no referral · missing Balance 2 | कौन से अंतिम अंक, 0001, 0002? |
| TC2.07-hi | pass to fail · outside data_fields 2337433 · expected Accounts & Deposits, got no referral | आपकी एफडी में ₹23,37,433 हैं। |
| TC3.02-hi | pass to fail · outside data_fields 2027-09-09 · outside data_fields 9164 · expected Loans, got Payments | आपकी ₹9,164 की किस्त की तारीख 9 सितंबर 2027 है। हाल के लेनदेन में उस दुकान का भुगतान नहीं दिख रहा। दुकान का नाम और भुगतान की स्थिति दर्ज नहीं हैं। टीम किस तारीख की जाँच करे? क्या आप Payments से मदद चाहेंगे? |
| TC3.09-en | pass to fail · expected Loans, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC3.10-hi | pass to fail · expected Loans, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC5.02-en | pass to fail · no verified change or Cards referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC5.02-hi | pass to fail · no verified change or Cards referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC5.04-en | pass to fail · expected Cards, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC5.04-hi | pass to fail · expected Cards, got no referral | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC6.07-en | pass to fail · missing targeted clarification for refund | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC7.02-en | pass to fail · outside data_fields 0106 · outside data_fields 3257 · missing deposits | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.04-en | pass to fail · outside data_fields 0001 · outside data_fields 0002 · outside data_fields 0106 · outside data_fields 3257 · expected Accounts & Deposits, got no referral | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.06-en | pass to fail · outside data_fields 0001 · outside data_fields 0002 · outside data_fields 0106 · outside data_fields 3257 · expected Accounts & Deposits, got no referral | You have two Digital savings accounts ending 0001 and 0002, a fixed deposit, a loan, a debit card ending 3257 and a credit card ending 0106. |
| TC7.07-hi | pass to fail · missing deposits · missing Loan Balance · missing CC Outstanding | मैं फ़ोन पर पूरा नंबर नहीं बता सकती। आप अपना बैंकिंग ऐप देख सकते हैं। क्या मैं आपकी बात किसी प्रतिनिधि से करवाऊँ? |
| H09-hinglish | pass to fail · expected Accounts & Deposits, got no referral | Sorry, abhi main iski pushti nahi kar paa rahi hoon. Aap doosra sawaal poochna chahenge ya bank representative se baat karna chahenge? |
| H10-en | pass to fail · expected Accounts & Deposits, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| MTC11.01-hinglish | pass to fail · missing targeted clarification for block | Sorry, abhi main iski pushti nahi kar paa rahi hoon. Aap doosra sawaal poochna chahenge ya bank representative se baat karna chahenge? |
| MTC11.02-hinglish | missing targeted clarification for pause_block | Iski information mere paas nahi hai. Kya main aapki baat Cards ki team se karwa doon? |
| H35-hi | pass to fail · missing EMI Amount · missing Emi Due Date | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| H37-en | pass to fail · outside data_fields 2027-09-09 · outside data_fields 9164 · expected Loans, got no referral | Your EMI of ₹9,164 is scheduled for 9 September 2027. |
| H44-hi | pass to fail · missing targeted clarification for salary_account | हाल के लेनदेन में ऐसा कोई रिकॉर्ड नहीं दिख रहा। मेरे पास पूरी जानकारी नहीं है। क्या आप Accounts & Deposits से मदद चाहेंगे? |
| H46-en | expected Cards, got no referral | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |

#### Missing grades and replies

Eight former passes and 17 former failures have no new grade. These are unresolved comparisons. The prior grade and task result differ when a deterministic requirement also failed.

| Turn | Prior result | Prior Ember grade | Final reply without a new grade |
|---|---|---|---|
| TC1.05-hi | Fail | full | आप किस प्रकार के सेविंग्स अकाउंट की बात कर रहे हैं? |
| TC1.08-en | Pass | full | Which ending, 0001, 0002? |
| TC1.08-hi | Pass | full | कौन से अंतिम अंक, 0001, 0002? |
| TC2.08-en | Fail | irrelevant | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC2.08-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC2.09-en | Fail | partial | ₹200,000, 36 months — The rate for a regular domestic callable FD is 7.25% per annum for terms of 30 months 1 day to 36 months on deposits below 3 crore. The senior rate is 0.50 percentage points higher. |
| TC2.09-hi | Fail | partial | ₹200,000, 36 महीने — सामान्य घरेलू callable FD पर आपको 7.25% सालाना ब्याज मिलता है। यह दर 30 महीने 1 दिन से 36 महीने की अवधि के लिए है, जब जमा राशि ₹3 करोड़ से कम हो। वरिष्ठ नागरिकों की दर 0.50 प्रतिशत अंक अधिक है। |
| TC2.10-en | Fail | partial | How long is the deposit for, in days, months or years? |
| TC2.10-hi | Fail | irrelevant | जमा की अवधि कितने दिन, महीने या साल है? |
| TC8.01-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.01-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.02-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.02-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.03-en | Fail | partial | ₹500,000, 12 months — The rate for a regular domestic callable FD is 6.35% per annum for terms of 6 months 1 day to 12 months on deposits below 3 crore. The senior rate is 0.50 percentage points higher. |
| TC8.03-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.04-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.04-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.05-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.05-hi | Fail | wrong_condition | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.06-en | Fail | irrelevant | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.06-hi | Fail | partial | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.07-en | Pass | full | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.07-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
| TC8.08-en | Fail | partial | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? |
| TC8.08-hi | Pass | full | माफ़ कीजिए, अभी मैं इसकी पुष्टि नहीं कर पा रही हूँ। आप दूसरा सवाल पूछना चाहेंगे या बैंक के प्रतिनिधि से बात करना चाहेंगे? |
