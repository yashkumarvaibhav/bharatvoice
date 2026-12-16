# 07g · SIMULATED public answers and call flow

## Progress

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
