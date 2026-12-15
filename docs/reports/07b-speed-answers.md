# 07b · Speech and product answers · SIMULATED banking

## Progress

- **D-054 follow-up from 9fd5f3a.** The orchestrator reported 0/30 supported with evidence, 34/36 transfers, 6/6 correct abstentions and zero wrong facts on independent questions. No access to the held-out file. New work uses a separate USD 1 ledger and local synthetic calls only. No AWS actions.
- The scorer now accepts omitted key facts for unsupported rows. The OpenAI path defaults to Nova for amounts. Set `LOCAL_MONEY_VOICE=1` before startup for local monetary reads.

- Committed [60 development prompts](../../bench/eval-07b/grounded.jsonl) at 1a46066 before implementing generation. [Old offline path](../../bench/results-07b/fix/baseline.json) scored 1/54. Free fakes exercised the public/private boundary and injected invalid claims. [First paid pilot](../../bench/results-07b/fix/pilot.json) scored 36/54 with three fact mismatches, two evidence mismatches and 5/6 abstentions. It exposed a minimum-age question answered with a card fee and a generic offer accepted for an unrelated perk. One other mismatch was the scorer treating 15 lakh and 1,500,000 differently. These rows are retained as measured.

- Tightened the requested product, feature, language and column checks. [Second pilot](../../bench/results-07b/fix/guarded.json) reached 33/54 and 4/6 abstentions. Added Indian money equivalence in scoring, expanded ordinary Hindi and Hinglish wording and narrowed matches for unsupported perks. The [first full scorer run](../../bench/results-07b/fix/development-initial.json) reached 42/54 with 6/6 abstentions, one alternate citation and zero scored wrong facts.
- The [checker probes](../../scripts/benchmark/check_claims.py) rejected [18/18 deliberately incorrect drafts](../../bench/results-07b/fix/checker.json). These are injected errors. Live rejections include unfamiliar phrasing and are reported separately.
- **Why control/local.py changed.** The WebSocket view dropped passage IDs while projecting citations. File, section, page and date cannot distinguish individual rows in the same table. The adapter now includes only one additional public field, `id`, so the [product voice test](../../scripts/benchmark/product_voice.py) can verify the exact supporting passage. No passage body, customer data, proof or action binding was added. Control remains the sole path to SIMULATED bank actions. The writer has no bank tools or access to identity, verification or confirmation. [Adapter regression](../../tests/test_grounded.py) blocks any attempted private dispatch, checks the five public metadata fields and verifies zero writes.
- Ran the [free voice replay](../../bench/results-07b/fix/product-fake.json) before paying for local speech. OpenAI mode warms a neutral Nova phrase in the selected language. The timer reports that phrase separately and waits for checked reply audio.

- The [initial nine-turn voice replay](../../bench/results-07b/fix/voice-initial.json) had six answers at 5,010 / 6,152 ms. Five cited the expected evidence. One new-tractor prompt cited the used-tractor row. No retained transcript establishes where the distinction was lost. The new rule checks the original question for vehicle type and condition before generation and again on the cited row. A rewrite cannot supply a missing condition. Added English, Hindi and Hinglish regression probes. Strong normalised multilingual matches now skip the extra rewrite call.

### Original 07b run

- Started at e46dfc7 on task/07b-speed-answers. Read the spec, traceability, evaluation, 04c, 04d, 07 and the external audit. Use new synthetic questions only. Keep the independent set with the orchestrator.
- AWS checks per the organiser manual and demo runbook. M-01–08 require the pinned aureka TeamDeveloper SSO identity and existing Mumbai stack only. M-09–14 require budget checks, existing tags, bounded use and shutdown. M-17–21 require private credentials, SSM, synthetic traffic and no recording. M-23–25 require reporting errors, retaining evidence in git and stopping after the window. No provisioning, cap changes or teardown.
- [Free baseline](../../bench/results-07b/fake-before.json) preceded the [paid baseline](../../bench/results-07b/live-before.json). One comparison was a handoff. Client first PCM there (1,544 ms) preceded the last server generation's PCM (4,251 ms). Treat that multi-clause turn as unreliable. Substituting the later value changes neither percentile.
- Tested immediate finals with 40 synthetic pauses. [Before](../../bench/results-07b/pauses-before.json) cut 10, [initial](../../bench/results-07b/pauses-initial.json) cut 6, [final](../../bench/results-07b/pauses.json) cut 3. The 1.1 s guard raced the first voiced frame after 1 s of quiet. Extended to 1.2 s and 1.4 s for unfinished phrases. The [initial fake](../../bench/results-07b/fake-initial.json) used 1.1 s. The last three cuts were at 1.2 s.
- Keep manual commits and try minimal transcription delay. Decode after 200 ms for at least seven voiced frames or 300 ms for three to six. Keep 900 ms for fragments and detected trailing conjunctions. Buffer and replay continuations inside the guard. Only current finals can reach the trusted adapter. No UI changes.
- Start bounded tail synthesis alongside the opening. Prioritise six public or fixed openings during greeting. Use the installed eSpeak NG voice for verified monetary reads to remove the remote wait and avoid sending amounts to TTS. It sounds different from Nova. No caching private results.
- [Final free replay](../../bench/results-07b/fake-after.json) gave 1,225 / 1,352 ms against 1,229 / 2,437 ms before. The 900 ms ASR fake does not model transcription quality.
- Removed the known-topic early handoff. The model can append one closed retrieval phrase to normalised caller constraints. Demand pinned bundles, lexical coverage, dates and numbers including percent markers. Quote the source tenure band. Added a companion suitability passage for FD liquidity and a dated credit card late payment answer.
- [28 synthetic examples](../../bench/eval-07b/questions.jsonl) measured [18/22 supported offline](../../bench/results-07b/products-offline.json), then [21/22 with development proposals](../../bench/results-07b/products-dev.json). The three additional answers include a previously recognised FD topic. Four turns hit the 1.6 s deadline, including the missed English NRE question. The six unsupported questions got the unknown-information reply and handoff offer in both runs. No advisor or spent v2/v3 blind questions used.
- [Minimal delay](../../bench/results-07b/live-minimal.json) gave 1,260 / 5,880 ms, a handoff on the Hindi choice and ten server generations with PCM for nine caller prompts. The slowest observation waited for both a proposal deadline and synthesis. Returned to low delay, prioritised two more existing gap prompts and allowed up to 700 ms during setup or resumption to reuse a completed same-call connection while frames queue. Never wait on a worker that can submit a previous turn.
- Checked the pinned AWS identity, tags, stopped state and delayed budget before the window. The remaining host allowance was USD 0.078958478. Select J4 and J2 to exercise the dispute and private read. Add J5 only with at least USD 0.027 remaining. No new resources or ledger resets.
- The [early low-delay run](../../bench/results-07b/live-early.json) restored both balance reads and answered the comparison, but used 18 streams for nine turns. First PCM took 1,390 / 4,422 ms. The slowest transcript alone took 4,370 ms. [Free replay](../../bench/results-07b/fake-early.json) and [pause results](../../bench/results-07b/pauses-early.json) are retained.
- Final endpoint settings keep the 200–300 ms path for uninterrupted short requests, wait 400 ms after a hesitation or at least 15 voiced frames and 600 ms after resuming a speculative commit. Fragments and detected conjunctions still use 900 ms. Guard length stays unchanged.
- The [adaptive run](../../bench/results-07b/live-adaptive.json) used 12 streams and answered both choices and the comparison. The slowest reply took 5,286 ms, with 5,240 ms to final ASR and a new connection ready only after 1,584 ms. Added a single standby socket during greeting. It stays inside the same call and receives no audio until a separately reserved decode. A ready standby skips the wait for the previous stream.

- [Internet run](../../bench/results-07b/internet.json) on branch aef52b1 passed J4, J2 and J5. First reply p50 / p95 was 1,350 / 1,803 ms over four turns versus 2,390 / 4,760 on the four matching 07 prompts. J1 and J3 were outside the available lifetime allowance. The exit trap stopped EC2. [Status](../../bench/results-07b/shutdown.json) independently confirmed stopped and the delayed AWS account actual remained USD 0.244.
- Local checks passed with PostgreSQL 16, Node 24, browser integration, live socket checks, ruff and offline evidence reconciliation. [Deployment CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49449229949) passed. The final commit adds reporting and receipts only. See [traceability](../TRACEABILITY.md).

## Product scoring

Run from the root after `uv sync --locked`. For the orchestrator's one approved synthetic text pass, substitute the file path. Omit `--paid` for a free outage replay on development inputs.

```sh
uv run --frozen python -m scripts.benchmark.products QUESTIONS.jsonl --paid
```

Each line has a unique `id`, `language` (en, hi or hinglish), `question`, boolean `supported`, `passages` (list of all required IDs, empty for unsupported) and `key_fact` (short literal, number or list of required literals, optional for unsupported). The scorer prints JSON to stdout. Only redacted text and normal dialogue state reach the model. Gold fields are checked after the reply. The mock submission path refuses all private requests and counts attempts. No database access is needed.

Each required fact token must occur after normalisation. Word order is ignored. Numbers are compared as decimal values, grouping commas are removed and an explicit percent in the key requires a percent in the answer. The effective date is excluded from key matching. Review the per-ID replies for paraphrases or role reversals. A missing key match is a scoring failure even when a human might accept the wording. See [evaluation](../EVALUATION.md) for overlapping counts.

## Speech protocol

Use the same shell setup, PostgreSQL 16 binaries and libespeak-ng. Run `uv run --frozen python -m scripts.benchmark.speed after` for the free seven-call loopback replay and `uv run --frozen python -m scripts.benchmark.pauses` for the pause test. Use a scratch checkout to avoid replacing evidence. The baseline replay used ab05419 with `before`. The pause script was run against that runtime before enabling the early endpoint. The paid option uses the private demo project and refuses to overwrite an existing live output. The recorded windows are spent.

Each prompt is streamed in 100 ms frames. Time the last frame over RMS 400 to first reply PCM, excluding acknowledgements, greeting and keypad actions. Use nearest rank. This measures delivery to a socket. It excludes browser scheduling, speaker drain and human listening. The same plan generates fresh Alloy audio per phase. Silence distribution, intermediate decodes and upstream queues vary. A handoff still counts as a reply. Check outcomes separately.

The pause probe uses an immediate fake final, 300, 700 or 1,200 ms of synthetic voiced frames or 1,200 ms with a trailing conjunction, then one of ten gaps from 100 to 1,200 ms and another 600 ms of speech. Count a cut if the trusted adapter does not receive exactly one complete turn. Restarting an interrupted decode with the intact prefix is safe. This is a test of the guard under a controlled energy mask, with no human audio or ASR quality claim.

## Results and limitations

[Local after](../../bench/results-07b/live-after.json) used the shipped standby path. Nine client prompts gave 1,424 / 1,586 ms, compared with 1,326 / 4,598 ms before. Median latency rose by 98 ms. The two monetary reads changed from 3,149 and 4,598 ms to 1,438 and 1,348 ms. Both retained the requested language and the hostile turn produced the override refusal with zero writes. The comparison elicited a clarification. No human rated the voice change.

**The per-prompt result can hide a split turn.** The client takes the first reply per synthetic clip. Some clips contain more than one clause. If the caller resumes after a reply, a later generation can be missed. All ten final server generations measured from their own speech endpoints to first PCM sent gave 1,419 / 3,310 ms. The slowest took 1,727 ms to final transcription and then waited on a proposal. This misses the tail target. The nine baseline server generations gave 1,301 / 4,596 ms. Keep both views. No recordings or transcripts were retained to infer more. These small samples cannot establish a population p95.

## Operation and cost

The [branch operator](../../infra/speed.py) reserves the full remaining hosted amount in the [step ledger](../../bench/results-07b/usage.json) before startup. The existing host also enforces its own lifetime ceiling. The operator fetches only the requested task ref into the existing sparse checkout and compares it with local HEAD, rebuilds the image, restarts the service and checks the container image and four source hashes before synthetic WSS. The measured runtime is aef52b1b37b2f713ea61c04915b74688b8fe5286. Later evidence commits do not change that runtime. The demo helper performs the startup and shutdown, with `down` and `status` in the shell exit trap.

Use `uv run --frozen python -m scripts.benchmark.report_07b` to recompute the [aggregates](../../bench/results-07b/summary.json) without network access. The [ledger](../../dialogue/budget.py) enforces USD 1.00 in integer nanodollars at `~/.local/state/bharatvoice/07b.sqlite3`. Every local replay measures a delta, including synthetic callers, prefetch and superseded recognitions. The hosted delta replaces the temporary reservation. The development project handled synthetic text evaluation. The private demo project handled speech and its live dialogue. Reservations use [GPT-Live-Transcribe](https://developers.openai.com/api/docs/models/gpt-live-transcribe) at USD 0.017 per minute with 31 seconds per stream, [TTS-1](https://developers.openai.com/api/docs/models/tts-1) at USD 15 per million characters and [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) at USD 0.75 and 4.50 per million input and output tokens. These are conservative estimates, excluding AWS and tax. No reset of any ledger.

| OpenAI charge group | Reserved USD |
|---|---:|
| Local recognition, 67 streams | 0.588483378 |
| Local synthesis including caller, 420 requests | 0.241605000 |
| Local live dialogue, 4 requests | 0.002082750 |
| Development product fallback, 10 requests | 0.005264250 |
| Mumbai increase, including caller audio | 0.072866670 |
| **Total** | **0.910302048** |

The demo volume rose from USD 0.421041522 to 0.493908192. Only USD 0.006091808 remains on the existing host, below the reservation for one recognition stream. The original run left USD 0.089697952 in its ledger before the orchestrator’s evaluation. D-054 uses its own allowance.
