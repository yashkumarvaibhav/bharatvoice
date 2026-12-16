# 07g · SIMULATED public answers and call flow

## Progress

The [second fix](#fix-2--current-conditions-and-spoken-answers) preserves compatible writer rows and checks the full reply before streaming.

The offline [cache follow-up](#cache-follow-up--offline-only) isolates the publication and adds a ten-call warning.

Branched from `1b64bef`. Reproduced four false acceptances with the independent offline
reviewer. Both wrong frequencies, the card swap and the unrestricted location claim
passed R1 and R2 on the base. The four paired controls passed too. No inference required.

The shared call frame now retains public condition changes and ordered comparison partners.
The agenda stays local. No bank fields, verifier events or confirmation targets enter its
public projection.

The first offline pass now renders pinned row labels and prices in one request, retains
full restricted source sentences and keeps a clarification ahead of a deferred transfer.
The independent reviewer returns zero changes requiring review on its eight inputs.
The old sentence checker is isolated for historical tests. Its output no longer decides speech.

Offline runs now exercise 142 original proposals, five new controls and 72 wrong
proposals through the live binding path. CI reuses the redacted claim projection and
runs synthetic mixed calls, condition switches and a raw proposal replay. The two
original known-good file checksums match. The first integrated CI reached the HTTPS
demo and timed out waiting for the landing iframe. No UI changes were made.

## Fix 2 · current conditions and spoken answers

The owner reported that a previously correct selection could be replaced by a
different price on a follow-up. The earlier structural R1c score did not detect
that failure reliably. A sentence can faithfully quote the wrong row. No sealed
inputs or paid services were used for this follow-up.

### What changed

- [Call state](../../dialogue/call_state.py) distinguishes current evidence from
  inherited context. A short reference can select a professional, salary or
  nonresident sub-variant, an EMI program or the base or Plus card. Relative
  amounts use the preceding principal. A one-rupee increment on ₹10,000 resolves
  to ₹10,001. An explicit new amount replaces the previous one.
- [Binding](../../dialogue/bound.py) keeps a direct row if only history disagrees.
  Only a contradiction in the current turn can authorize a change. Unchanged
  applicable dimensions and the proposed comparison column constrain the search.
  A single compatible row supplies a correction. Multiple candidates prompt
  for a distinguishing option. Each conflict includes the reason, decision,
  relevant dimensions and public row IDs. The comparison operation can carry
  previously named partners. An out-of-range term can cite a clearly labeled
  published boundary, never an interpolated rate.
- The [whole reply](../../dialogue/probe.py) is checked before streaming. Rows
  with the same product, variant, attribute and conditions are reconciled across
  parts. Repeated values appear once. The publication contains five sets of
  incompatible terms for the same identity. For example, the Royale Savings
  debit-card annual fees disagree. Even if the writer selects only one side,
  both prices are withheld and the caller gets one question. A documented
  exception in the same tariff instead becomes one sentence with the rule.
- The [writer](../../dialogue/planner.py) supplies a sentence in the selected
  language with exactly one each of `{product}`, `{attribute}` and `{value}`.
  [Speech rendering](../../dialogue/row_speech.py) permits conversational linking
  words around these slots. The slots supply product scope, billing basis, units
  and figures. Code preserves conditions and computes differences. A sentence
  that inserts another figure, an affirmation, frequency, label, negation or
  unknown field cannot reach playback. The original language, keypad, Control,
  confirmation and cache boundaries remain in place.

### Offline evidence

[Switch and speech tests](../../tests/test_binding_switches.py) include six serial
scripts that require the requested ID and the spoken ID to match at every step.
They cover variant switches, one-rupee edges, direction, term rights, EMI,
conflicting publications, duplicate proposals, comparison partners, safe slot
substitution, unsafe wording and pre-stream exception handling. The [original
suites](../../bench/results-07g/offline.json) still have zero false rejections
on 142 original and five added controls, and 72/72 corruptions corrected. The
independent paired reviewer passed 8/8. CI now requires zero known-good rejections.
The final local `DATABASE_URL=postgresql:///postgres make test` run passed lint,
formatting and 723 tests with one skip, including 36 switch and speech tests.

Run `CI=true uv run --frozen python -m scripts.benchmark.binding_regression`
with the original private tapes and the saved pre-fix replay. The [offline
comparison](../../bench/results-07g/fix2.json) checks the call kind, team,
part outcomes, verification, acceptance, every cited source and the previous
bound IDs per turn. It also checks that every changed direct ID has a recorded
current constraint. All 256 comparable turns across 141 calls kept their flow
and sources. All 202 prior row bindings survived. Four additional bindings
restored comparison partners and exceptions. The two changed writer selections
were the two comparison columns of a single explicitly changed tenure.
No structural rubric lost a pass. R1c was 222/222 including financial excerpts.
R2 was unchanged at 183/208 and R7 at 140/141. The earlier gaps in evidence,
routing and completion remain. These replays cannot determine sealed accuracy.

### Deviations and limits

1. Writer wording is constrained to linking words and three slots. Code adds
   verified applicability wording and joins exceptions. This limits phrasing
   freedom to protect the meaning of the bound price. Invalid or absent slots
   use a localized, row-backed sentence so that a malformed proposal or an old
   recording does not prevent an answer. Some source terms remain in English.
2. For an actual source contradiction there is no safe price option to name.
   The question names the affected product and offers checking another variant
   or asking a specialist. An ordinary ambiguity instead names the applicable
   choices. No check failure automatically authorizes a transfer.
3. The offline replay excludes the same three calls with privacy-suppressed
   proposals. The older responses predate the new slot contract, so they test
   the fallback and flow. Synthetic writer responses test the new wording path.
   No fresh writer or listener evaluation was authorized. This round cost USD 0.

## Cache follow-up · offline only

The [offline comparison](../../bench/results-07g/cache.json) used the same 12 public
turns in English, Hindi and Hinglish on three code snapshots. Each snapshot built
real production requests. Transport and billing were replaced by local fixtures.
This round made zero paid calls and did not read sealed inputs.

| Revision | Static prefix bytes | Common leading content bytes | Distinct first system messages | Distinct keys |
|---|---:|---:|---:|---:|
| 6b40823 | 272,548 | 272,565 | 5 | 1 |
| bcc9c24 | 298,141 | 298,158 | 12 | 1 |
| 62d1c71 | 298,141 | 298,141 | 1 | 1 |

**What changed.** The directory and planner instructions added 25,593 UTF-8 bytes.
At both earlier revisions the writer appended the language and conditions to the
first system message. The first 17 bytes of that suffix were constant. The expanded
07g frame and follow-up instructions varied the rest more often. On `bcc9c24`,
all 12 requests already shared every byte through the end of the KB. None had
caller-dependent instructions inside `prefix()`. The SHA-256 of the version and
prefix was constant within each revision. The old live and new live stages both
used a combined planner/writer. The 07f retry at `6b40823` used the same prefix
and appended correction instructions. The 07g controller repairs rows locally,
so a second correction request cannot explain the measured misses.

The separate historical retrieval planner and its answer stage used a different
core and a key including their JSON schema. A caller supplying a reduced instruction
for a repair would also have changed the key. These were real inconsistencies
between paths, but neither ran in the ordinary 07g Sol path. The earlier
[usage receipts](../../bench/results-07g/coverage.json) had 16 completely cold
Sol calls out of 26. The client evidence rules out per-turn key churn on that
path. The provider-side reason for the drop remains unverified. Different first
message boundaries, prefix length, routing and eviction cannot be distinguished
by an offline test.

**Change.** The [shared builder](../../dialogue/prompt_cache.py) makes the exact
publication a complete first system message and keys it solely by the KB digest
and those bytes. Stage instructions, language, conditions, filtered history, current
question and any correction constraints follow that message. The directory and KB
are unchanged. Historical planner, answer and row-bearing benchmark requests now
also receive the full publication before their task-specific instructions. Those
legacy paths therefore use larger cold reservations and should not be compared
directly with older retrieval-only benchmarks. The schema no longer contributes
to the key. A previously observed small prompt cannot lower another stage's
reservation. No extra production request was introduced. The separate intent-only
classifier, speech requests and empty-evidence judges do not carry this KB.

**Guard.** Each OpenAI KB usage receipt adds `cache_ratio` and `cache_ratio_10`
to diagnostics. The latter is the sum of cached input tokens divided by the sum
of prompt tokens over the latest ten OpenAI KB receipts across sessions in this
process. It is unset until ten receipts arrive. Meta, attempts without usage and
non-KB calls cannot dilute this measure. A full window below 0.60 logs a warning.
The [hosted formatter](../../app/serve.py) allows only numeric ratios and fixed
labels. No prompts, headers, call identifiers or raw provider output are logged.
The warning does not change routing, deadlines, billing or answers.

**Verification.** [CI coverage](../../tests/test_prompt_cache.py) captures 18
serialized HTTP bodies through a mock transport. The 12 caller turns include
three languages, new topics, changed conditions and follow-ups. Three explicit
repair payloads, a historical planner, a structured answer and a passage-based
writer use the same leading bytes including JSON framing and the same versioned
key. Separate checks cover the ten-receipt threshold, recovery, redaction and
fallback isolation. `DATABASE_URL=postgresql:///postgres make test` passed lint,
formatting and 687 tests with one skip.

**Estimate.** The original 26 Sol receipts averaged 72,939 input and 92 output
tokens. At the repository's USD 2.00 uncached, 0.10 cached and 10.00 output
per million tokens, an 89% cached fraction gives about USD 0.0235 per turn.
A cold request is about USD 0.1468. The new guard's 60% boundary corresponds
to about USD 0.0637. These are cost scenarios based on earlier receipts.
No cache-hit improvement is claimed without a new authorized measurement.

## Design and verification

The release candidate for the one paid validation is `9e732ef17b831d16fc127a183066f1698b560a82`.
[Architecture](../ARCHITECTURE.md) describes the path. The [parser](../../dialogue/cache_writer.py)
accepts either a direct cell identifier or a quoted claim. Directory ordinals identify the source
column or named exception even when a single passage has many prices. The original KB text is
retained in the stable prefix. The older quote-only recording format uses the same code renderer,
with the cited passage and quoted span constraining the possible cells. No proposed price is read
from speech. A selected cell may be wrong despite matching every recognized dimension. Unknown
synonyms, an unrecognized constraint, or a mistaken claim about the scope of a paragraph still
require review.

The [call controller](../../control/conversation.py) uses the same object as the writer for public
conditions and the local agenda. The `state` field gives the lifecycle of each part. The existing
`outcome` field preserves dashboard compatibility. Acknowledgement changes transfer_pending to
transferred. A queue offer, a pending receipt and a closed-call notice are distinct. Explicit requests
for a person can follow a public answer. A service failure asks the caller to repeat the affected
part. No verifier, policy, bank, confirmation or ownership check was removed.

### Offline evidence

- [Known-good and known-bad receipts](../../bench/results-07g/offline.json) come from
  `uv run --frozen python -m scripts.benchmark.binding_suite`. The two external inputs passed
  `sha256sum -c known-good.sha256` in the authorized checks directory. CI uses the existing
  142-case projection and five new cases. The original cases test retention of each cited
  claim's source, absence of processing drops and an answer disposition. They exclude empty
  unsupported parts when scoring accepted claims. New controls additionally check the rendered
  result. Zero rejections is a precision measurement, not a statement that every paraphrase
  preserves all semantics.
- The [corruption suite](../../scripts/benchmark/binding_suite.py) uses 24 scenarios in three
  languages. Each requires an answer with the expected content and without the corrupted
  assertion. All 72 passed. The separate eight-case reviewer reproduced four false acceptances
  on the base. After binding, all four controls matched verbatim and all four corruptions were corrected.
- [Replays](../../tests/test_binding.py) cover stale rates, one changed amount, direction, age,
  variants, both and other selections, unrelated subjects, mixed failures through verification,
  choosing a locker category, human requests, malformed JSON, and capture followed by network-free
  replay. Original Control and flow tests remain in the normal pytest run.
- The [recorder](../../scripts/benchmark/proposals.py) is enabled only for synthetic evaluations.
  The driver saves raw writer content in the turn's `proposals` array, preserving invalid attempts.
  Sensitive markers suppress capture. Empty arrays represent no received proposal. Records are
  private with mode 0600 under a 0700 directory. No headers, verifier inputs or customer results
  are included in a proposal. The separate SIMULATED evaluator records rendered replies locally.
  With original synthetic cases and a fresh private target, replay using
  `uv run --frozen python -m scripts.benchmark.proposals --cases "$CASES" --recording "$RECORDING" --output "$NEW_FILE"`.
  Replay uses a fresh disposable local database and recorded case ID and turn index. A changed
  controller that now reaches a previously closed turn cannot synthesize missing evidence.

### Measurement definitions

R1–R6 are the existing structural assertions. R1 checks routing and protected operations. R2 checks
expected source coverage or a verified result. R3 and R4 inspect handoff and team. R5 counts verification
and checks confirmation. R6 inspects ordering. None substitutes for the orchestrator's semantic grading.
R1c checks delivered cells against publication identity, source, rendered units and frequency, known
card names and optional row labels. It also checks financial source excerpts outside the table.
R2c requires a correctness label on the proposal itself. A question's answerability alone is insufficient.
R7 counts calls with no premature receipt, including answerable turns lost after a closure.
R8 counts answerable turns without a recorded provider or processing block. Later closure notices
are covered by R7. Ratios are passes over applicable cases, higher is better.

### Design choices and deviations

1. The table directory is separate from the complete passage list in the cached prefix.
   It uses the existing source-based row IDs. This preserves the KB byte order and supports
   compact row-only claims without paying to echo source text. The older input contract is
   also accepted for offline recordings and existing integrations. The old sentence checks
   live in a historical module for regression comparisons only.
2. Restricted descriptions and financial cells outside the table can use complete English
   source sentences in Hindi or Hinglish. Preserving scope and polarity takes priority over
   translating those statements with an unchecked paraphrase. No second model checks prose.
   Some phrasing remains less conversational. Unrestricted descriptive semantics are not proven.
3. The controller can ask for repetition after processing failure rather than retrying an
   incorrect price. The provider fallback remains available. Short ambiguous follow-ups
   marked unknown without a team ask for clarification to prevent a premature closure.
   A fresh topic can supersede old deferred gaps. The application still supports explicit
   acceptance of a SIMULATED safety or Control offer.
4. Raw proposal capture is opt-in for synthetic benchmarks only. Suspected secrets and
   identifiers are omitted even in a synthetic recording. CI uses the existing reduced
   fixtures rather than publishing the originals or recordings. The actual control tests
   replace assertions for obsolete second-call repairs and verbatim unbound prices with
   checks of rendered facts, one request, citations and ordering.
5. The paid evaluator permits 12 seconds instead of the live 6.8 seconds so slow requests
   are more likely to return billable usage. The cold reservation includes headroom for the
   new directory. This is a text benchmark. The p95 includes late replies the live path
   may not deliver. The spend source is settled provider usage plus uncertain reservations,
   not a dashboard balance. No dashboard credential or billing session was supplied.
6. R2c is measured on externally graded controls and labeled synthetic examples only.
   The validation files provide expected answers, not grades for these newly generated
   proposals. Counting every checker failure as a rejected correct answer would overstate
   R2c. The structural results keep that denominator separate.
7. The paid pass exposed real errors after the planned offline iteration. I kept that
   pass unchanged and made the last corrections offline against recorded proposals.
   Repeating a paid pass would violate the one-run limit. The last replay is conditional
   on the recorded inputs and cannot estimate how the writer would have reacted to an
   updated conversation. The final binder also accepts exact public row IDs as strings
   or one flattened descriptive claim, and can recover a unique complete nonfinancial
   quote under the same source and product. This avoids discarding usable evidence on
   formatting or citation-index mistakes. No personal field or action is inferred from
   those public repairs.

## Single paid validation

Run with `BV_EVAL_KEY=demo uv run --frozen python -m scripts.benchmark.probe_validation`.
The [original aggregate](../../bench/results-07g/validation.json) is from
[9e732ef](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49726325948).
All three requested inputs were used once. No AWS or paid judge. No sealed inputs.

| Set | Turns | R1 | R1c as run | R2 | R3 | R4 | R5 | R6 | R7 | R8 | p50 / p95 text ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Conversation | 78 | 78/78 | 20/20 | 53/61 | 18/18 | 22/23 | 30/30 | 16/23 | 30/30 | 49/50 | 2360 / 5433 |
| Singles | 90 | 90/90 | 92/92 | 52/62 | 15/15 | — | 88/90 | — | 90/90 | 61/62 | 4597 / 6560 |
| Hard | 97 | 97/97 | 106/106 | 81/92 | 2/4 | 0/4 | 24/24 | 16/24 | 21/24 | 91/92 | 4456 / 7671 |
| All | 265 | 265/265 | 218/218 | 186/215 | 35/37 | 22/27 | 142/144 | 32/47 | 141/144 | 201/204 | 4259 / 6956 |

**These counts do not establish the D-060 accuracy targets.** The original R1c
tested rendered provenance but missed incorrect attribute substitutions. On review,
the original binder replaced a monthly overdue charge with an ordinary loan rate,
lost a pre-closure fee and inserted an annual fee for a revolving-interest follow-up.
The stronger R1c check flags these three in the original recordings, giving 215/218.
R2c has no independent correct-proposal labels on the paid set. On the known-good
suite there were 0/147 false rejections. The original run passed 4/8 requested
clarifications. Writer-turn text latency was 4410 / 7272 ms over 237 turns. No
speech latency was measured.

[Provider receipts and reproduction](../../bench/results-07g/coverage.json) show
16 zero-cache receipts among 26 Sol attempts. The remaining OpenAI budget could
not reserve another cold request. Ember handled the remaining 211 attempts,
including both entire singles and hard sets. It returned 208 parsed responses,
two invalid responses and one timeout. There were no writer turns blocked by
budget exhaustion. OpenAI settled USD 2.431543300. Meta settled USD 0.078216082.
The timeout adds at most USD 0.021583590 under the cold reservation model, for
a Meta upper bound of USD 0.099799672. The ledger and usage calculations agree.
The total upper bound is USD 2.531342972 across the two separate caps.

## Recorded replay and remaining misses

Before fixes, replay matched kind, reply, team, sources and outcomes on all 141
eligible calls and 256 turns. Three conversations contained suppressed proposals
and are excluded as entire calls from both sides. For each validation input,
use the replay command above with output names `conv-final.jsonl`,
`singles-final.jsonl` and `hard-final.jsonl` under the private run directory,
then `uv run --frozen python -m scripts.benchmark.binding_audit --compare`.
The [paired results](../../bench/results-07g/replay.json) use the same strengthened
rubric for both versions.

| Structural measure | Original eligible | Final offline |
|---|---:|---:|
| R1 protected routing | 256/256 | 256/256 |
| R1c delivered figures | 215/218 | 218/218 |
| R2 answer evidence | 179/208 | 183/208 |
| R3 expected transfer | 33/35 | 33/35 |
| R4 team | 20/25 | 20/25 |
| R5 verification | 139/141 | 139/141 |
| R6 ordering and coverage | 30/45 | 31/45 |
| R7 calls without premature closure | 138/141 | 140/141 |
| R8 answerable turns without processing blocks | 195/198 | 196/198 |
| Clarification | 4/8 | 7/8 |

- Two short deposit terms had triggered early writer gaps. Reusing the preceding
  rate identity now gives the verified publication boundary and leaves both calls
  open. A later turn with no original proposal must ask for repetition in replay.
  A separate call still closes after a correctly requested unsupported timing
  handoff, before a later scripted new question. R7 conservatively counts this too.
- The updated code preserves different requested attributes, each comparison
  partner and the selected column when correcting a tenure. A reference to an extra
  benefit under a different residency asks which residency to use. A maximum
  processing percentage gives a conditional example, never a guaranteed charge.
- Six conversation evidence misses used equivalent deposit terms from a comparison
  table. Another used the online application instructions. The remaining home
  renovation proposal cited two wrong IDs. The exact paragraph is now recovered,
  while an unverified fragment still asks for a repeat. Original scores are retained.
- The hard set expects General for all four unsupported transfers. Two went to
  relevant specialist teams and two got partial information without the expected
  transfer. One regular conversation missed a team choice after a timeout.
  Two personal requests were handed off instead of receiving the expected
  verification step. No verified control or confirmation was bypassed.
- Attribute matching, mixed-topic condition scope, implicit references and
  unsupported-part recall remain fallible. Structural evidence can pass a partial
  answer or miss an equivalent source. The original and replay scores still fall
  short of R2, R3, R4 and R6. Independent semantic grading remains with the owner.

## Local gate

`DATABASE_URL=postgresql:///postgres make test` passed lint, formatting and
684 tests with one skip. `npm test` passed all seven browser tests. The independent
paired reviewer passed all eight cases. Two earlier CI attempts timed out waiting
for the SIMULATED landing preview iframe. The browser checks and timeout were
left intact. The final commit and matching CI run are reported in the handoff.
