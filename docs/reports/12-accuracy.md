# 12-accuracy · Public answers and SIMULATED calls

## Progress

- Started at `8c9c612`. Reviewed the recordings and grouped overlapping misses before changing the product. The organiser and private baselines refer to `1eb8f66`. The regional baseline is the separate 10a pilot.
- First push `56ff6e2` failed [CI 50633211285](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50633211285) on two existing tests. A standalone named savings variant can give both branch prices. A question about which of two cards is cheaper calls for comparison. Narrowed both clarification rules and reran the unchanged tests. [Final branch gate](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-accuracy).
- Implemented and replayed through `37b6178`. See the [replay output](12-accuracy-replay.json), [offline harness](../../scripts/benchmark/accuracy.py) and [regressions](../../tests/test_accuracy.py). All bank access, verification, queues and transport failures here are SIMULATED. No provider, speech, AWS or deployment runs.

## What was measured

| Population | Original record | Offline check on this branch |
|---|---|---|
| Organiser #28–30, #38 | TC1.05 and TC2.08–10 missed in both languages. Two appendix failures in the actual file. | All 34 selected original turns passed the existing deterministic checks, including all 26 appendix turns. Separate English and Hindi continuations and simple-mode pairs are in `clarifications`. |
| Public #34–37 | 139/160 full after replacements. 21 misses across 17 calls, including 13 turns in nine difficult calls. | All 21 missed turns matched the listed passage IDs and required details in both modes. See `recorded_misses`, `calls` and the explicit checks in `FACTS`. These checks allow other text and cannot certify every claim. |
| Timeouts #39 | 11 whole calls replaced for grading, two also in the missed calls | Replayed all 21 first-run turns separately. The union of missed and replacement calls has 26 calls and 61 turns. Each ran in normal and simple mode, including clarification, keypad and handoff steps. |
| Regional and simplification #44–45 | 65/80 full in 10a | Replayed all 80 questions in eight languages in both modes. Each pair had matching text, sources and outcome. All passed the expected source, script, name or figure checks. |

No scores above supersede the [published evaluation](../EVALUATION.md). The replay uses the same synthetic questions and saved writer proposals, with no new writer or judge samples. `simple: identical` records equality of the exported fields after suppressing protected replies. No private question files or keypad values are copied into the output. H02 turns 1 and 3 had withheld proposals. The harness reconstructs just their typed slots from the recorded caller words and flags both. The executor selects the rates. Other turns use the recorded proposals when the product needs a writer. The harness skips the rejected first schema in H12 turn 2. It cannot reproduce original provider timing, ordering of concurrent responses or unrecorded proposals.

## Causes and source checks

Re-extracted all 2,408 passages from the three organiser Word files and the 23 April 2026 PDF in [Knowledge Base](../../data/organiser/Knowledge%20Base/) and checked equality against the [pinned corpus](../../data/kb/passages.jsonl). Word files have no stated effective date. PDF IDs below identify page, table and row. Source metadata stays attached to the turn. The tests retain the prompt hashes and legacy literal checks. Only the changed implementation hashes for calculation, binding, query resolution and execution were refreshed in the public file manifest.

### Missing terms and unsupported requests

- **#28** TC1.05 now asks for variant and Urban/Core. A caller can give Value first and the branch next. The domestic Value monthly average is ₹10,000 Urban or ₹5,000 Core (rates-1-1-2, 11). The public clarification does not select an owned account or disclose its type.
- **#29–30** TC2.08 retains senior and one year, then asks for amount and residency. TC2.09 retains ₹2 lakh and three years, then asks for residency and category. The standard FD minimum is ₹1,000 and term 7 days to 10 years (casa-p948–949). Senior begins at 60 (p988). The clarified domestic callable examples below ₹3 crore give 6.85% and 7.25% p.a. respectively (rates-2-0-2, 9, 14). The reply dates the sheet and disclaims a live best-rate guarantee. A separate two-tenure example selects the second option, then corrects category to senior and gets 7.75% on the same basis. Ambiguous dimensions remain unresolved.
- **TC2.10** asks about a charge, not a rate. CASA p996 mentions a premature withdrawal penalty without a formula. Both calls say the FD will stay open, give no estimate and obtain a SIMULATED Accounts & Deposits acknowledgement. Voice transfer consent still applies.
- **#38** The detailed final file and the checked-in fixture both have A–H counts of 4, 2, 4, 2, 6, 2, 2 and 4. That is 26, of which 24 passed originally. The other groups total 158. The published 24/28 cannot be reconciled with 184 turns. Only MTC.02-en and MTC.02-hi failed, both in the cancellation work already covered by [12-banking](12-banking.md). Replayed from MTC.01 in both languages. Cancellation precedes card selection with no ending, verification or write. No additional failures were invented.

### Nine difficult calls, counted once

Each row covers all four turns in order. Asterisks mark the 13 originally missed turns. The other eight misses were standalone or mixed requests below.

| Call | 1 | 2 | 3 | 4 | Cause and evidence |
|---|---|---|---|---|---|
| H02 | 36 months, ₹1.5 crore callable 7.25% | Non-callable 7.35% | *₹1 crore is below ₹1,00,01,000 | Add ₹1,000, 7.35% | Missing lower bound on no match. rates-2-0-2, 14 |
| H06 | *Savings Royale ₹499 with conflict | Salary zero | Current zero | Lists all five zero-fee categories, flags savings conflict | Competing headings on page 6. rates-6-0-5, 14 |
| H12 | Higher of 2.5% or ₹500, so ₹500 | ₹40,000 gives ₹1,000 | *Standard Zenith outside waiver | Zenith+ and Traverse (NRI) zero | Missing exception and arithmetic basis. rates-5-0-27 |
| H19 | Women Urban ₹10,000 | Core ₹5,000 | *Both prices for Senior Citizen and Value | *Swadesh ₹5,000 in both | Previous Core filter hid Urban. rates-1-1-11, 12 |
| H25 #35 | Visa Gold, age and KYC conditions | Nine is too young | *Parent or legal guardian manages | Parents set transaction limits | Account management differs from spending controls. casa-p408–411, 430–432, 439 |
| H27 | FD ₹1,000 | RD ₹100 monthly | *Planet First Green FD ₹5,000 | *₹500 meets only the RD minimum | Retain all three deposit minima across changes of product. casa-t28-1, 2, 5 and p976, 979–980 |
| H29 | Xpress 1%, ₹99 minimum plus GST | *1% of ₹5,000 is ₹50, so ₹99 plus GST | Instant ₹199 plus GST per transaction | Two purchases ₹398 before GST | Show intermediate amount before applying floor. rates-5-0-34 |
| H36 | LIT lifetime free, customization depends on choices | 3.49% forex | *Ixigo lifetime free and nil markup | *Ixigo lower by 3.49 points | Resolve product possessive against preceding public markup. rates-5-0-7, 13, 32 |
| H44 #34 | NOMO ₹199 joining, SPONT ₹299 annual | Clarify which card for forex | *One-time means NOMO, 0.99% | *SPONT 3.49%, difference 2.50 points | Previous fee rows displaced the requested attribute. rates-5-0-24, 25, 32 |

H44-t4 requests a percentage-point difference. A separate explicit one-of-each example totals the two INR charges to ₹498. It does not treat a joining fee as recurring. V156 now counts two old duplicate physical statements at ₹100 each for ₹200 (rates-5-0-37). Comparisons retain the unit and billing basis.

### Single and mixed requests

- V035 covers both RTGS directions, inward nil and outward ₹10 per transaction (rates-7-0-7). V096 covers both outward cheque returns per cheque, savings ₹200 and current ₹100 (rates-7-0-8–10). Previously one direction or account displaced the comparison.
- V038 retains the entire 3-in-1 order condition. Only the trade amount is held temporarily. Interest on available savings continues until execution (mf-p108–111). The word “stop” in this interest question had interrupted public routing.
- C23-t1 recovers the ₹100 starting amount **in some mutual fund schemes** (mf-p14) before card verification. The unsupported insurance part stays separate. C29-t1 gives the unsecured personal loan fact (assets-p13), offers the two teams and honors the SIP priority on turn 2. C44-t1 gives the ₹100 monthly RD minimum (casa-p956) before verifying the caller for personal maturity. UPI goes to Payments. C49-t1 gives 7 days to 10 years (casa-p948) and asks which unsupported topic to handle first. The caller selects Payments.

## First attempts and retries (#39)

**First attempts.** The original organiser file has no timeout replacements. The private run selected eleven calls for replacement. Ten have a writer TimeoutError. V014 has a ReadError. Five calls lost a Luna attempt and have an Ember result (H25, V010, V065, V131, V154). Four lost an Ember attempt and have a Luna result (H12, C22, V042, V111). H38 turn 4 had an invalid primary and a timed-out backup and asked for the amount again. A failed worker is not necessarily a failed turn. The first attempts have no full independent grades. There is no first-pass 139/160 claim.

**Replacement calls.** The saved reruns still show a timeout on H12, H38, C22, V065 and V131, each alongside another worker's response. H12 also had an invalid turn-2 proposal. The original 139/160 used the replacements. See `reruns` for each recorded worker and outcome, `first_replay` for offline replay of the original calls and `calls` for the adjusted set. No fresh rerolls.

**Bounded recovery.** The primary and backup share a wall deadline. The timer reserves at least 35% of the remaining window for the backup when hedging is enabled. The timer, serial fallback and evidence repair compete for one additional writer slot. No late winner can update history. Exhaustion yields a safe question under the existing control checks. The short-deadline tests exercise both a checked winner and exhaustion with mocked transport. The replay also recovers the three outward channels on H38 from a common ₹2 lakh principal (RTGS ₹10, NEFT ₹10, IMPS ₹15, rates-7-0-5–7). C22 rejects unrelated zero administration and documentation charges as evidence for a date-change fee (assets-p48, 50), preserves the loan term and sends the gap to Loans. The other replacement calls cover overdraft interest, Kisan balance, premature withdrawal, FD slab boundaries, unspecified debit card, Vikaas cash fees and inward IMPS/NEFT. No banking write was retried.

## Regional and simple answers

The original 15 flagged rows group as follows. The same concept and source checks apply across languages. The [original pilot](../../bench/results-10a/public.jsonl) supplies the questions. The paired output is under `regional`.

| Language | Missed items | What was missing |
|---|---|---|
| Bengali | 03, 04, 08 | Home Top-Up, Home Improvement, interest only on used overdraft |
| Gujarati | 02, 03, 04, 05 | Green FD, both loan names, FD term limits |
| Kannada | 09 | Late payment basis and both bounds |
| Malayalam | 01, 04 | Monthly saving product and home repair product |
| Marathi | 03, 04 | Both loan names |
| Punjabi | 03, 04, 07 | Both loan names and video KYC |
| Tamil and Telugu | none | Retained all ten questions each as controls |

Short regional questions with matching object and feature cues now use a checked local translation and catalogue entry. Home Top-Up requires an existing home loan (assets-p92–93). Home Improvement covers repairs to an existing home (p86–87). The FD overdraft charges interest only on the amount used (casa-p972). Digital Savings video KYC depends on eligible location, age, citizenship and documents (casa-p162, 189–192). Late payment is 15% of total due, minimum ₹10 and maximum ₹1,300 (rates-5-0-29). The other controls cover personal loan term and processing fee (assets-p9, rates-3-1-15). Monthly RD, green FD and FD term use the same sources as H27 and TC2.

Simple mode expands monthly and quarterly averaging terms and splits the FD amount and duration into separate sentences. The other deterministic bundles retain their conditions verbatim. Replaying one proposal twice checks the renderer. It does not test variation between independently generated simplifications.

## Disputes

- Page 6 explicitly names ₹499 for Savings Royale under Debit Cards. A separate annual/replacement note under Drafts says free for Royale Savings. Both are cited. The reply points to Cards for confirmation. No definite waiver is promised.
- The Kids comparison table says 10+ (casa-t14-3). The description says above 10 (casa-p409). Nine is below both. A separate exact-ten replay cites both and refers to Cards.
- The original grader treated C29, C44 and C49 as misses even though the relevant public fact was present. Separate unsupported and private requests still required a team choice or verification. C44’s earlier wording did not clearly name which part was unsupported. The new notice identifies UPI. H19 turn 4 explicitly asked about Urban. Both prices are now stated.
- Comparing the stored grader replies with `094243f` found nine label changes, three byte-identical replies (H02-t3, H29-t2 and C49-t1). The prior audit reported four. C44-t1 has equivalent amounts but different wording. The original labels are preserved in `grade_changes`.

## Gaps and reproduction

The owner-side logs are required for the private replay. They stay outside the repository. The replay uses a disposable PostgreSQL cluster and blocks external provider transport and reservations. The tests use disposable schemas. The first combined local run started before the two CI corrections and reproduced both failures. The focused run including both failed test modules subsequently passed. No control, refusal, confirmation or cancellation assertions were relaxed.

```sh
DATABASE_URL=postgresql:///postgres uv run --frozen pytest -q tests/test_accuracy.py tests/test_public_completion.py tests/test_public_subject.py tests/test_live_correctness.py tests/test_legacy_languages.py tests/test_control.py tests/test_banking.py tests/test_recovery.py tests/test_regional_control.py tests/test_organiser_cases.py tests/test_kb.py
uv run --frozen python -m scripts.benchmark.accuracy /path/to/AUreka/logs > /tmp/accuracy.json
cmp /tmp/accuracy.json docs/reports/12-accuracy-replay.json
```

The checks cover these typed paths and selected paraphrases. Other wording still depends on extraction, retrieval, translation and writer quality. No fresh independent semantic score, native-speaker evaluation, live provider availability, audio intelligibility or timing claim follows from this work.
