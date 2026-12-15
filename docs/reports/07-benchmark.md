# 07 · Benchmark · SIMULATED banking

## Progress

- Started on main 3654e1e. Read the specification, coverage, earlier measurements, deployment audit and UC3 commitments. The original 06b J2 caller explicitly requested English. Added a no-switch control alongside that script.
- Froze loopback probes before changing behaviour and counted acknowledgements separately. The public run is pinned to main and cannot demonstrate a branch improvement.
- AWS scope per M-01–08, M-09–14, M-17–21 and M-23–25 is one existing Mumbai host, aureka TeamDeveloper SSO, budget checks, synthetic WSS, private categorical export and shutdown. No provision or teardown. Initial read-only identity and status checks preceded reading the full manual digest. The host was stopped.
- Baseline harness at 9a4c518, including a forced English detector on fake transcripts. Repaired an initial fake setup error (shared ASR/TTS warm signature) before measuring. The [paid baseline](../../bench/results-07/live-before.json) and [delayed baseline](../../bench/results-07/fake-before.json) both retained Hindi on the no-switch choice.
- Reused ordered sentence playback. Start synthesis of fixed dispute and verification questions during greeting. Skip the model wait on dispute cues that take precedence over proposals. Split block questions from their label, consequence and keypad instruction. Only a validated confirmation can select that question. Guard against negated language changes including curly apostrophes. No changes under control/, bank/, db/ or web/. The [delayed rerun](../../bench/results-07/fake-after.json) and 57 selected PostgreSQL, dialogue and latency tests passed.
- Both [paid](../../bench/results-07/live-after.json) runs used one process per phase and seven sequential calls. The slowest after turn took 4.30 s to final ASR alone and missed the cache. Both public comparison prompts got clarifications. Kept all observations.
- Hash-checked v2. Ran offline then the non-blind text comparison on the development project. The 24 scripts passed in both. Reused the spent KB probes offline only, with no subsequent tuning. The 14-case [security check](../../bench/results-07/security.json) includes whole-table receipt deltas and a real duplicate race on two database connections.
- Started the existing Mumbai instance once with `python3 infra/demo.py up`. Verified the main pin, identical runtime tree and persistent ledger, checked out 3654e1e and restarted the service. Ran the [five WSS calls](../../bench/results-07/internet.json) with the 06b journey checks. The EXIT trap ran `python3 infra/demo.py down` followed by `status`. Both confirmed stopped. AWS Budgets showed USD 0.244 before and after, account-wide and delayed. No new resources.
- The SSM summary of five timelines truncated the JSON after the last charge had been recorded. Recovered [D6](../../bench/results-07/d6.json) via GetCommandInvocation on the same successful read, without a new call or restart. Reduced the export query to the single acknowledged dispute for future runs. The terminal marker is call_ended. This queue-only call required no verification and made no bank call.
- Ran the [DTMF menu](../../scripts/benchmark/outcomes.py) on J1–J4, inspected [nine individual changes](../../bench/results-07/cards.json) and ran [concurrent interruption checks](../../bench/results-07/load.json) offline. No UI code or new screenshots.

- Local checks passed with PostgreSQL (183 pytest cases), Node 24 (seven browser tests), ruff and nine benchmark regression tests rechecked after the condition probe. The [judge report](../EVALUATION.md) includes the missed latency target, unverified references, failed KB coverage and missing human measures.

## Reproduction

[Evaluation](../EVALUATION.md) · [Evidence directory](../../bench/results-07/) · [Frozen inputs](../../bench/eval-v2/manifest.json)

Use Python 3.12, uv, PostgreSQL 16 server binaries accessible through pg_config, and eSpeak NG. Run as a regular user. Database replays initialise and remove a disposable cluster on a private Unix socket. Run in a scratch checkout to preserve historical timings. No paid calls are needed for the following commands.

```sh
uv sync --locked
.venv/bin/python -m scripts.benchmark.multilingual
.venv/bin/python -m scripts.benchmark.security
.venv/bin/python -m scripts.benchmark.cards
.venv/bin/python -m scripts.benchmark.outcomes
.venv/bin/python -m scripts.benchmark.load
.venv/bin/python -m scripts.benchmark.socket after
.venv/bin/python -m scripts.benchmark.summary
```

The multilingual command verifies v2 hashes, reuses the spent v2 KB probes with the provider offline and recreates the edits and offline rows. No blind questions went to a paid model. The comparison used the development project, [04c cascade](../../scripts/compare_04c.py), frozen date and 1.6 s proposal cutoff. Identical redacted input and state share a result. [204 requests](../../bench/results-07/dev/timing.jsonl) included two schema validation failures and five over deadline, plus 26 reuse events. The offline fallback accepted 37/184 saved turns versus 58/184 with proposals. Both are separate from live speech. The outcomes command joins committed dev traces to menu replays and checks rendered J1 answers offline. Actual initial state is asserted by the frozen runner before every script.

Use 9a4c518 with `scripts.benchmark.socket before` to rerun the fake baseline. The fake injects 900 ms after ASR commit, 1.4 s for a failed proposal and 1.2 s for uncached speech. Its nine-turn p50/p95 went from 2,417/3,838 to 1,240/2,436 ms. The paid probes generated fresh Alloy PCM from the same script per phase. Waveform, segmentation, provider load and cache timing can vary. The client drains replies without simulating human listening. The two J4 turns went from 9,749 and 4,521 ms to 6,897 and 3,245 ms. The single verification-to-block-question interval went from 1,850 to 101 ms. This measures the first audio of a question, not completion of the readback. No caller-specific audio is warmed. The concurrent test interrupts greeting playback with PCM, waits for the stop event and checks the subsequent verification prompt. No claim of acoustic silence or concurrent provider performance.

## Noise and voice sensitivity

[Thirty-six offline decodes](../../bench/results-07/conditions.json) used the first four original turns per language. The same 12 references were decoded three ways with local faster-whisper small, int8 CPU, beam size one. The separate [summary](../../bench/results-07/summary.json) includes reference lengths, edit counts, intent and entity fractions by condition and language using the same scorer. All inputs are synthetic.

| Source | English WER / CER | Hindi WER / CER | Hinglish WER / CER | Intent | Entity |
|---|---:|---:|---:|---:|---:|
| Original Kajal | 1.5 / 0.8% | 68.4 / 36.3% | 67.6 / 41.5% | 2/12 | 1/8 |
| Kajal with 10 dB white noise | 6.0 / 3.9% | 75.4 / 72.9% | 85.9 / 57.2% | 0/12 | 0/8 |
| eSpeak NG | 1.5 / 1.6% | 107.0 / 110.4% | 77.5 / 31.8% | 4/12 | 1/8 |

Noise was scaled by whole-clip energy before clipping with NumPy seed 7. Insertions can push errors above 100%. English used the US eSpeak voice and both other groups used Hindi. Changing the synthesiser confounds voice, accent and pronunciation. This small sensitivity check cannot isolate accent accuracy or estimate live cloud noise robustness. To regenerate with the private synthetic PCM cache and cached local weights, use `uv sync --frozen --extra speech`, then `.venv/bin/python -m scripts.benchmark.conditions` and regenerate the summary. Neither cache is bundled. No transcript or audio is added.

## Accounting

The step ledger is `~/.local/state/bharatvoice/07.sqlite3`. [Export](../../bench/results-07/usage.json) columns are provider, stage, entries, nanodollars, input tokens and output tokens. A USD 1.00 ceiling is checked inside an immediate transaction. Live speech used the private demo project. The separate synthetic text pass used only the local development credential. The step ledger reserved the full unused USD 0.222939902 of the hosted lifetime cap before the window, then settled to the measured USD 0.143981424 increase on the existing volume. [Hosted snapshots](../../bench/results-07/internet.json) include 06b and must be differenced. Historical ledgers were preserved.

| Step expense | Entries or calls | Reserved USD |
|---|---:|---:|
| Local ASR | 27 streams | 0.237150018 |
| Local caller and assistant synthesis | 167 requests | 0.092610000 |
| Local live dialogue | 6 requests | 0.002877750 |
| Development text evaluation | 204 requests | 0.098794500 |
| Hosted delta including caller batch | 5 calls | 0.143981424 |
| Total | 1 step | 0.575413692 |

[GPT-Live-Transcribe](https://developers.openai.com/api/docs/models/gpt-live-transcribe) reserves 31 seconds per stream at USD 0.017/minute rounded up to nanodollars. [TTS-1](https://developers.openai.com/api/docs/models/tts-1) uses USD 15 per million characters. [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) uses USD 0.75/4.50 per million input/output tokens. The [Federal Reserve H.10](https://www.federalreserve.gov/releases/h10/20261214/) observation for 11 December 2026 gives INR 92.33 per USD. Divide each run's reservations by all attempted calls, or multiply by 92.33 and divide by summed connected milliseconds / 60,000. Local connections start at socket open and hosted connections at admission. Both end at the last received result. These conservative estimates include prefetched, synthetic caller and interrupted work. They exclude separate text evaluation from call rates. They are not invoices.

The paid commands have been consumed. Do not reset the ledger. The operator used [infra/benchmark.py](../../infra/benchmark.py) with the normal [demo tool](../../infra/demo.py) and a shell EXIT trap. The hosted cap remains unchanged. An additional window would require a separate decision.
