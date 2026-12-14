# 04c · Speech latency and routing · SIMULATED banking

## Progress

- Started on 952530a. Read 04b, its audit, the spec, traceability and AWS manual. M-02 requires TeamDeveloper via aureka SSO before inference. M-05 uses Mumbai, M-11 on demand only, M-13 one capped smoke, M-17 local demo credential only, M-20 synthetic data, M-23 record access errors. No resource creation.
- Added payload-free per-generation milestones and a delayed [socket replay](../../scripts/profile_04c.py). The client reads while sending. No external services used for profiling.

## Baseline design

The two 04b socket files record total and LLM times only. The fake replays their four LLM waits, the [02b](../../bench/results/openai.jsonl) median final lag (909 ms), an assumed 1.25 s setup overlapping speech and a stress envelope of 1.05–2.4 s additional ASR lag and 2.4 s TTS. This split is synthetic, calibrated to reproduce the aggregate. It cannot identify which upstream service dominated 04b. The real handler processes 100 ms frames and waits for nine quiet frames before committing. Only then can ASR finish, the model propose, Control decide and TTS start. The old client also waited for all trailing silence before reading the socket. Compare drain_ms with ack_ms and first_ms. The latter is the first reply PCM received at loopback, excluding acknowledgements. The browser separately measures first playback scheduling. Neither measures speaker output.

[Delayed baseline](../../bench/results-04c/delayed-before.json) over four turns gave nearest-rank p50/p95 7,259/8,070 ms versus live 7,269/8,056 ms. Run the profile module at the first 04c commit to reproduce the old path.
