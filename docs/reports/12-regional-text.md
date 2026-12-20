# 12-regional-text · Gujarati and Punjabi routing

## Progress

- Reviewed the six clean references that clarified at `abd14cb` on `task/12-regional-text`. Five now reach verification or an offer. One still needs a question about what the caller means.
- Replayed saved synthetic text in a disposable PostgreSQL 16 database. All bank and queue operations were SIMULATED. No audio generation, ASR, provider requests, AWS, UI or deployment work.
- The [original report](12-regional.md), [baseline](../../bench/results-12-regional/before.json), [paired finals](../../bench/results-12-regional/pairs.json) and [historical routes](../../bench/results-12-regional/routes.json) remain unchanged. [Branch CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-regional-text) is the push gate.

## Changed routes

All five started at `clarify`. The [local matcher](../../dialogue/indic/caller.py) requires a complete request in the selected language. The route column records the first response to a saved reference on a fresh call.

| Language | Reference | Saved caller text | New route |
|---|---|---|---|
| Gujarati | block-2 | મારું ડેબિટ કાર્ડ થોડા સમય માટે બંધ કરી દો. | `verify/debit_action/temporary_block` |
| Gujarati | transfer-2 | મને બેંકના કોઈ કર્મચારી સાથે જોડશો? | `handoff/General` |
| Punjabi | balance-2 | ਮੇਰੇ ਖਾਤੇ ਵਿਚ ਹੁਣ ਕਿੰਨੀ ਰਕਮ ਬਚੀ ਹੈ? | `verify/balance` |
| Punjabi | block-2 | ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰ ਦਿਓ। | `verify/debit_action/temporary_block` |
| Punjabi | transfer-2 | ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਿਸੇ ਕਰਮਚਾਰੀ ਨਾਲ ਜੋੜੋਗੇ? | `handoff/General` |

Both handoffs set `offer` from false to true. No other replay fields changed. The block instructions specify the caller's debit card, a short period and an imperative. They request the existing temporary control. They specify no expiry time and the system promises no automatic unblock.

## Retained clarification

Gujarati **balance-2** — “મારા ખાતામાં કેટલી રકમ બાકી છે?” stays at `clarify`. The caller says “my account”, but “બાકી” can also refer to money owed, as in the [outstanding amount label](../../dialogue/indic/personal.py). The scenario labels it a balance enquiry. We leave it unresolved unless the caller specifies savings or uses clearer wording for available funds, such as “બચી છે”. Punjabi “ਬਚੀ ਹੈ” explicitly asks what is left in the caller's account. These judgments still need fluent review.

## Safety checks and limits

- The [evidence test](../../tests/test_regional_evidence.py) compares all 34 references and 152 saved decoder outcomes against the historical rows, allowing only the five changes above. All decoded outcomes stayed identical. Across the 186 first-turn checks there were zero bank calls, protected replies or card writes. Only the two existing positive consent controls issued SIMULATED transfer receipts.
- [Independent synthetic text tests](../../tests/test_regional_text.py) add two paraphrases per intent per language and paired controls for negation, amounts due, missing ownership or card type, credit cards, ATM controls, status questions, conflicting duration and employee mentions. These are regression examples written during development. They do not measure accuracy on unseen callers.
- Before the change, combining “for a little while” and “permanently” started permanent-block verification in both languages. Both now clarify. Negative block instructions cancel. Separate tests reject spoken assent during verification and confirmation, require the keypad and check a single SIMULATED write after confirmation, including a rejected replay.
- Mapping a new employee request directly to the existing human intent initially dispatched it on the typed path with the product model enabled. The [regional adapter](../../dialogue/indic/adapter.py) now requests consent for that turn as well. Tests check an offer without dispatch, separate assent, refusal and a stale yes. The original typed transfer cases retain their existing behavior.
- The replay uses saved text and no translator. Local tests also block translation for the ambiguous Gujarati reference, conflicting block instructions and employee refusals. Recognition, live translation, listening and real caller completion remain unmeasured here. The earlier speech findings for #40 and #41 still stand.

## Reproduction

Use Python 3.12 with `DATABASE_URL` pointing to a disposable local PostgreSQL 16 database. The replay test reads the saved files without writing new finals or replacing historical rows. Ruff checks passed and the following selection passed 409 tests with the existing `audioop` deprecation warning.

```sh
uv sync --offline --locked
.venv/bin/ruff check .
.venv/bin/ruff format --check .
CI=1 .venv/bin/pytest -q tests/test_{regional_text,regional_evidence,regional_pairs,regional_control,indic_numbers,languages,recognition_retry,recovery,legacy_languages,transfer_guard}.py
```
