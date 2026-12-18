# 07y · Public accuracy round 2

## Progress

Started from 094243f. All banking, verification and queues are SIMULATED.

### FIX3 · Ownership, waiver comparisons and hypothetical conditions

[Offline controller tests](../../tests/test_round2_fix3.py) cover English, Hindi and Hinglish. A completed deduction needs evidence linking it to the caller or a past transaction. The old Hindi pattern matched the start of future verbs. The FIX2 mixed-request fixture now explicitly identifies the caller’s transfer, and a separate control checks unowned wording. A hypothetical general tariff stays public.

For a quoted or explicitly standard debit-card fee, select the positive base and the applicable zero-fee exception from one published cell. The caller's number never supplies the charge. A simple qualified waiver request still gets the scoped answer.

The synthetic reproduction sends a checked schedule and a clarification proposal for the assumption, alone or combined with a declined lookup. In dialogue/probe.py, ask() creates the generic fallback. FIX2 compared the proposed question literally to the answer or whole turn, so the condition survived. In control/conversation.py, advance() queued the clarification and joined it to the spoken schedule. The splitter now attaches assumptions to the request. After checking citations and public coverage, the planner suppresses a generic echo of those conditions or exclusions. A genuine unresolved second request still prompts. No paid calls or private replay in FIX3.

### FIX2 · Transaction scope and public follow-ups

[Offline regressions](../../tests/test_round2_fix2.py) exercise each mechanism in English, Hindi and Hinglish, including controls for fresh amounts, regular deposits, paid tiers, changed attributes and unresolved requests.

1. Control isolates completed transactions and owned penalties before public planning. A separate general request gets a published-terms label. Unavailable transaction details use the existing protected gap and a separate supported read retains its verification and handoff sequence.
2. The deposit comparison table and product headings supply variant names, aliases and minimum-amount citations. Family tariffs cannot substantiate a named product.
3. A standalone monetary increment or decrement revises a unique carried transfer. The existing typed checker validates the result.
4. A payment enquiry can select a zero-fee exception from the same published cell as the base fee. Conflicting prices remain ineligible.
5. A comparison restores both partners for retrieval. Arithmetic requires compatible published bases and dates.
6. After checking citations and clause coverage, discard a duplicate generic clarification. Preserve specific questions and outstanding work.

No new mandatory writer call. The publication prefix, compact system message and structured instructions have identical SHA-256 hashes on 094243f, ebade02 and FIX2. Run the full suite with DATABASE_URL and BV_KB_DSN pointing to the local SIMULATED PostgreSQL test database and indexed KB. The exact-tip CI receipt and one shared-budget product smoke comparison belong in the handoff. No private recordings in git.


B carries a closed projection of product and variant names into compact search and the dynamic writer context. Ordered partners survive focusing a single member. Corrections and topic switches discard stale context. Public references cannot authorise private reads. The structured path shares name resolution only with the legacy binder. It does not parse amounts before planning.

Run tests/test_round2.py with BV_KB_DSN pointing at the indexed synthetic database for PostgreSQL ranking. Without it the same checks use lexical and tariff rankings. All proposals in these tests are local.

A separates short policy clauses from owned work, gives independent public parts priority in the shared 12,500-byte evidence pack and checks coverage per clause. The existing control agenda speaks checked answers before verification and groups unresolved work by team. Mixed tests reverse the writer order and check the rendered speech and source IDs before the keypad prompt.

C recognises inward and outward aliases and expands supported one-axis schedules. Grouping requires the same product, attribute, effective date, conditions, unit and displayed price. The named debit-card schedule keeps every waiver label. A specific variant with contradictory published prices still requires clarification.

### FIX1 · Scope of named fees and declined lookups

The [offline controller tests](../../tests/test_round2_fix1.py) exercise synthetic English, Hindi and Hinglish turns. Resolve a shared family from published tier names before matching tariffs. Retain the caller’s order and restrict price grouping to the selected rows. A stated account type qualifies the subsequent card question. General family enquiries can still return the linked schedule, while genuine publication conflicts remain subject to clarification.

A clause declining a lookup is excluded from the request list and from proposed work. A separate positive read still requires verification. The tests include proposals for a read, a gap or a clarification on the declined clause.

[FIX1 measurements](07y-fix1-latency.json) repeat the 60-turn benchmark described below. The baseline p95 was 68.32 ms and FIX1 was 68.40 ms. The p95 of individual paired differences was +25.72 ms. All three hashes match 094243f and the previous round-2 candidate. Maximum evidence size was 12,500 bytes. FIX1 uses no paid calls. Private replay is reserved for the orchestrator.

## Offline gates

The [test cases](../../tests/test_round2.py) contain ten follow-ups, six mixed openings and four option requests per language, plus twelve option requests alongside private reads and checks for topic changes, missing clauses and a genuine price conflict. The required passages are asserted within 12,500 UTF-8 bytes including the directory separator. The control and round-1 suites remain part of the full test gate.

[Timing samples](07y-latency.json) use the same 60 typed turns with PostgreSQL and a local writer stub, one warm-up per checkout. Run the candidate's absolute script path with `PYTHONPATH=. python -P /path/to/scripts/benchmark/round2_latency.py` from each checkout with BV_KB_DSN set. The nearest-rank p95 from compact proposal entry to checked output was 66.32 ms on 094243f and 65.49 ms on the candidate. The difference is within the 150 ms gate. This is a small local measurement and excludes network model latency. Hashes in order are the publication, compact system message and structured instructions. All three match. No additional mandatory writer stage.

Keep the exact-tip CI receipt and the subsequent capped product comparison in the handoff. Private recordings remain outside git.
