# 07b · Speech and product answers · SIMULATED banking

## Progress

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

## Product scoring

Run from the root after `uv sync --locked`. For the orchestrator's one approved synthetic text pass, substitute the file path. Omit `--paid` for a free outage replay on development inputs.

```sh
uv run --frozen python -m scripts.benchmark.products QUESTIONS.jsonl --paid
```

Each line has a unique `id`, `language` (en, hi or hinglish), `question`, boolean `supported`, `passages` (list of all required IDs, empty for unsupported) and `key_fact` (short literal, number or list of required literals, null for unsupported). The scorer prints JSON to stdout. Only redacted text and normal dialogue state reach the model. Gold fields are checked after the reply. The mock submission path refuses all private requests and counts attempts. No database access is needed.

Each required fact token must occur after normalisation. Word order is ignored. Numbers are compared as decimal values, grouping commas are removed and an explicit percent in the key requires a percent in the answer. The effective date is excluded from key matching. Review the per-ID replies for paraphrases or role reversals. A missing key match is a scoring failure even when a human might accept the wording. See [evaluation](../EVALUATION.md) for overlapping counts.

## Speech protocol

Use the same shell setup, PostgreSQL 16 binaries and libespeak-ng. Run `uv run --frozen python -m scripts.benchmark.speed after` for the free seven-call loopback replay and `uv run --frozen python -m scripts.benchmark.pauses` for the pause test. Use a scratch checkout to avoid replacing evidence. The baseline replay used ab05419 with `before`. The pause script was run against that runtime before enabling the early endpoint. The paid option uses the private demo project and refuses to overwrite an existing live output. The recorded windows are spent.

Each prompt is streamed in 100 ms frames. Time the last frame over RMS 400 to first reply PCM, excluding acknowledgements, greeting and keypad actions. Use nearest rank. This measures delivery to a socket. It excludes browser scheduling, speaker drain and human listening. The same plan generates fresh Alloy audio per phase. Silence distribution, intermediate decodes and upstream queues vary. A handoff still counts as a reply. Check outcomes separately.

The pause probe uses an immediate fake final, 300, 700 or 1,200 ms of synthetic voiced frames or 1,200 ms with a trailing conjunction, then one of ten gaps from 100 to 1,200 ms and another 600 ms of speech. Count a cut if the trusted adapter does not receive exactly one complete turn. Restarting an interrupted decode with the intact prefix is safe. This is a test of the guard under a controlled energy mask, with no human audio or ASR quality claim.
