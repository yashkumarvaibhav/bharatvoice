# 07h · SIMULATED writer comparison

## Progress

Started on task/07h-compare from 49c4f44. The comparison keeps the live default
unchanged. The accuracy gate is independent of the cost projection. Validation
proposals and synthetic call transcripts stay outside the public checkout.

FIX1 was offline. The [validation replay](../../bench/results-07h/transfer-fix1.json)
changed R7 from 91/96 to 96/96 across the recorded writer and knowledge combinations.
The 15 spoken personal follow-ups each produced one verified read. Deployment, live
retention measurement and independent grading remain separate.

## FIX1 · Transfer decisions

The controller previously recovered an omitted personal request only if that clause
had a possessive. This missed references to an already selected holding. The team
router could then treat the word debit as a card product, even when the caller had
named an account.

- [Conversation](../../control/conversation.py) checks proposed gaps against
  [supported operations](../../control/capabilities.py) before scheduling work.
  An exact caller span or an independently detected clause supplies the evidence.
  An unsupported label cannot authorize a read or a change. The recognized operation
  goes through the existing session and SIMULATED Control. Missing or expired proof
  still requires the keypad. Writes still require a fresh, bound confirmation.
- The local context keeps the holding, previous read and selected account. An
  explicit ordinal correction replaces the old selection. A label from a verified
  account choice stays local. Cancellation clears the action binding while retaining
  the card subject for a status question. Ambiguous references prompt once.
  Unnumbered reads that the privacy filter withholds from the planner can resolve
  locally, including Hindi words that also introduce a last-four label.
- [Team selection](../../dialogue/routing.py) uses the part's product, issue
  and caller context. A savings debit stays with Accounts & Deposits. Explicit
  card, payment rail, fraud and dispute cues keep their specialist paths. Unknown
  destinations use General. A choice among teams still belongs to the caller.
- The [multilingual examples](../../dialogue/planner.py) follow the immutable
  first message. The whole prefix remains 298,772 bytes, SHA-256
  `ef4a2adfced6d49d498e550c03a84df380cb2c3c68b943f3e9a3662d563a5b65`.
  The compact prefix remains 5,038 bytes, SHA-256
  `a8a961e768399df11da57ff7505606d882ce4c9b14f94417bff06fda11b7147f`.
  [OpenAI options](../../dialogue/prompt_cache.py) request 24h retention on
  streaming and structured KB requests. Meta and non-KB requests omit that
  option. The rolling ten-receipt monitor remains enabled.

### Reproduction and limits

Run from the worktree root with private validation files available. The two replay
commands substitute recorded completions and use disposable SIMULATED banks.

```sh
CI=true uv run --frozen python -m scripts.benchmark.transfer_replay
CI=true uv run --frozen python -m scripts.benchmark.agenda_replay
CI=true uv run --frozen python -m scripts.benchmark.rate_edges
CI=true uv run --frozen python -m scripts.benchmark.binding_suite
CI=true .venv/bin/python -B ../logs/eval-checks/reviewer-false-acceptance.py
```

[Transfer replay](../../scripts/benchmark/transfer_replay.py) reads the 16 validation
recordings named by the comparison summaries, including the pilot. The 96 calls
are repeated measurements of 18 distinct scripts. All 304 turns passed the agenda
checks, with 424 part snapshots, no unverified bank call and no card writes.
Luna-low whole and compact each moved from 8/10 to 10/10 on conversation R7.
Luna-default whole moved from 9/10 to 10/10. Both Ember runs stayed at 10/10.
The 40 hard and six pilot calls stayed at 46/46. The personal operations were
five last-debit reads, five account-type reads and five debit-switch checks.
The [synthetic tests](../../tests/test_transfer_guard.py) also assert selected
slots, corrected ordinals, verified label continuity, no repeated verification,
ambiguity, cancellation, intent coverage and confirmation binding.

**Deviations and caveats**

1. The guard also checks unresolved clarifications, missing clauses and unavailable
   proposals. A newly reached turn after an old closure can have no proposal.
   Two such turns resolved from caller words alone. Five privacy-suppressed
   proposals remain unavailable, one per conversation run. No replacement model
   response was generated. This is conditional replay of the controller.
2. A protected fallback outside the reviewed planner path leaves a transfer offer
   for acceptance. Explicit human requests and the existing safety routes retain
   priority. The recognizer covers the closed vocabulary. It cannot guarantee
   recognition of all natural-language paraphrases.
3. R7 only checks premature closure. Of 35 scripted transfers, 27 returned receipts,
   24 to the scripted team. Five missing receipts involved the suppressed proposals.
   Three other recordings already clarified instead of transferring. Three hard
   receipts for the same investment follow-up went to Investments & Insurance where
   the script specified General. Product-family routing takes priority here. No
   validation labels were changed.
4. The [07g agenda replay](../../bench/results-07h/agenda-fix1.json) separately
   accounted for all 265 turns in 144 calls. The 369 outcomes include 36 explicit
   failures, including a later scripted question after an acknowledged transfer.
   This is accounting coverage. It does not imply semantic success. The original
   [binding checks](../../bench/results-07g/offline.json) reproduced 0/147 false
   rejections and 72/72 corruption checks. The paired reviewer passed 8/8.
   FIX1 made zero paid requests. No inference about live cache reuse follows from
   the offline wire tests.

## 07h · Comparison protocol

The [runner](../../scripts/benchmark/compare_writers.py) uses a fresh SIMULATED
bank per cell. Select `--writers luna-low luna-default ember sol` and
`--modes whole compact`, a validation JSONL via `--cases`, a new private
directory via `--output`, and one explicitly authorized `--max-usd` ceiling.
The runner requires `--paid` outside CI. Use `--record-proposals` only for
synthetic benchmarks. OpenAI uses the demo key. Ember uses the standard Meta
key from the environment. Set `BV_KB_DSN` to the approved pgvector index.
The old isolated draft experiment lives in [compare_drafts](../../scripts/benchmark/compare_drafts.py).

Each JSONL preserves per-call turns, diagnostic attempts, actual model and provenance,
tokens, latency, USD and INR. A missing top-level reply is harmless when parts
are usable. Speech comes from checked parts only. Invalid or empty proposals get
one same-writer retry within the shared deadline. Fallback is disabled. The 30 s
benchmark deadline allows slower reasoning than the live call. R1–R8 counts are
structural. The runner does no semantic grading.

[Compact retrieval](../../kb/compact.py) combines PostgreSQL full text, pgvector
and local tariff ranking. It uses the centroid of relevant indexed embeddings
to avoid a paid query embedding. Complete sections, linked headers, conflicting
rows and exceptions travel together. The [availability check](../../bench/results-07h/compact.json)
found complete accepted evidence on 62/62 singles and every listed ID on 90/92
hard turns. All 92 had at least one ID per expected part. Sizes use o200k_base
with prior caller text only. Real histories may be larger. Reproduce with
`uv run --frozen --with tiktoken python -m scripts.benchmark.compact_coverage`.

[Generated boundary checks](../../bench/results-07h/edges.json) cover 6,419
selection cases, including 1,935 incompatible proposal corrections, plus
449 rendered rows and 11 rows withheld for publication conflicts. The 6,879
checks include unsupported combinations. The compiler and publication are
unchanged. Selection respects the FCNR minimum, and loan speech includes
published tenure qualifiers.

The [original four-turn Luna-low smoke](../../bench/results-07h/smoke.json)
on `7d11c17` predates FIX1. Both modes delivered all four turns without a
top-level reply. Both reported 0% cached reads. Whole wrote 292,230 tokens,
compact 19,715. Total usage-based cost was USD 0.039711025 against a USD 0.20
cap, including the 25% write premium. The receipt estimate was not reconciled
to a dashboard. No other writer was called in this smoke.

| Mode | p50 / p95 text ms | ₹ per turn | Projected ₹ per connected minute |
|---|---:|---:|---:|
| Whole | 2,989 / 4,282 | 0.851 | 4.00 |
| Compact | 2,229 / 4,361 | 0.065 | 1.84 |

The projection substitutes actual writer cost per writer turn, retries included,
at 2.5 requests per minute and ₹92.33/USD. The plan in the JSON lists the 105 s
call, carrier pulse rounding, billed recognition and speech, hypothetical 5% review,
10% contingency and shared infrastructure over 100,000 monthly connected minutes.
No telephony or human cost was measured. D-060 accuracy remains the first gate.
