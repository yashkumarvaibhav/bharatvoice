# 07 · Benchmark · SIMULATED banking

## Progress

- Started on main 3654e1e. Read the specification, coverage, earlier measurements, deployment audit and UC3 commitments. The original 06b J2 caller explicitly requested English. Include a no-switch control alongside that script.
- Freeze the same loopback probes before changing behaviour. Count acknowledgements separately. The public run is pinned to main and cannot demonstrate a branch improvement.
- AWS scope per M-01–08, M-09–14, M-17–21 and M-23–25 is one existing Mumbai host, aureka TeamDeveloper SSO, budget checks, synthetic WSS, private categorical export and shutdown. No provision or teardown. Initial read-only identity and status checks preceded reading the full manual digest. The host was stopped.
- Baseline harness at 9a4c518, including a forced English detector on fake transcripts. Repaired an initial fake setup error (shared ASR/TTS warm signature) before measuring. The [paid baseline](../../bench/results-07/live-before.json) and [delayed baseline](../../bench/results-07/fake-before.json) both retained Hindi on the no-switch choice.
- Reused ordered sentence playback. Start synthesis of fixed dispute and verification questions during greeting. Skip the model wait on dispute cues that take precedence over proposals. Split block questions from their label, consequence and keypad instruction. Only a validated confirmation can select that question. Guard against negated language changes including curly apostrophes. No changes under control/, bank/, db/ or web/. The [delayed rerun](../../bench/results-07/fake-after.json) and 57 selected PostgreSQL, dialogue and latency tests passed.
