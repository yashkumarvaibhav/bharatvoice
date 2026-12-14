# Speech comparison · SIMULATED banking

Cells give file count, WER %, CER % and language accuracy %, in that order. A dash means no observation. Compare engines on the same files in the matched table. All synthetic speech is optimistic.

See [summary](summary.json) for edit counts, denominators, p50/p95 timing samples and cost per minute. See [run notes](../../docs/reports/02b-live-speech.md) for masking and scoring rules.

## Matched Kajal sample

| Group or language | Transcribe | CPU small | GPU large-v3 |
|---|---|---|---|
| all | 29 · 28.6 · 35.1 · 82.8 | — | — |
| en | 13 · 3.9 · 5.4 · 92.3 | — | — |
| hi | 13 · 30.9 · 43.8 · 92.3 | — | — |
| hinglish | 3 · 100.0 · 100.0 · 0.0 | — | — |
| TC1 | 12 · 14.0 · 20.5 · 100.0 | — | — |
| TC2 | 2 · 13.0 · 13.4 · 100.0 | — | — |
| TC3 | 3 · 77.8 · 71.0 · 33.3 | — | — |
| TC4 | 2 · 13.0 · 22.9 · 100.0 | — | — |
| TC5 | 3 · 61.4 · 69.2 · 33.3 | — | — |
| TC6 | 3 · 51.1 · 57.6 · 66.7 | — | — |
| TC7 | 2 · 10.7 · 19.8 · 100.0 | — | — |
| TC8 | 2 · 15.0 · 23.1 · 100.0 | — | — |
| TC1/en | 6 · 1.1 · 1.6 · 100.0 | — | — |
| TC1/hi | 6 · 28.7 · 41.4 · 100.0 | — | — |
| TC2/en | 1 · 9.1 · 2.5 · 100.0 | — | — |
| TC2/hi | 1 · 16.7 · 23.8 · 100.0 | — | — |
| TC3/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC3/hi | 1 · 100.0 · 70.0 · 0.0 | — | — |
| TC3/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC4/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC4/hi | 1 · 30.0 · 46.3 · 100.0 | — | — |
| TC5/en | 1 · 30.8 · 41.2 · 0.0 | — | — |
| TC5/hi | 1 · 42.9 · 62.7 · 100.0 | — | — |
| TC5/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC6/en | 1 · 8.3 · 8.6 · 100.0 | — | — |
| TC6/hi | 1 · 20.0 · 42.9 · 100.0 | — | — |
| TC6/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC7/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC7/hi | 1 · 21.4 · 38.2 · 100.0 | — | — |
| TC8/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC8/hi | 1 · 27.3 · 44.0 · 100.0 | — | — |

## All available Kajal files by engine

| Group or language | Transcribe | CPU small | GPU large-v3 |
|---|---|---|---|
| all | 29 · 28.6 · 35.1 · 82.8 | — | — |
| en | 13 · 3.9 · 5.4 · 92.3 | — | — |
| hi | 13 · 30.9 · 43.8 · 92.3 | — | — |
| hinglish | 3 · 100.0 · 100.0 · 0.0 | — | — |
| TC1 | 12 · 14.0 · 20.5 · 100.0 | — | — |
| TC2 | 2 · 13.0 · 13.4 · 100.0 | — | — |
| TC3 | 3 · 77.8 · 71.0 · 33.3 | — | — |
| TC4 | 2 · 13.0 · 22.9 · 100.0 | — | — |
| TC5 | 3 · 61.4 · 69.2 · 33.3 | — | — |
| TC6 | 3 · 51.1 · 57.6 · 66.7 | — | — |
| TC7 | 2 · 10.7 · 19.8 · 100.0 | — | — |
| TC8 | 2 · 15.0 · 23.1 · 100.0 | — | — |
| TC1/en | 6 · 1.1 · 1.6 · 100.0 | — | — |
| TC1/hi | 6 · 28.7 · 41.4 · 100.0 | — | — |
| TC2/en | 1 · 9.1 · 2.5 · 100.0 | — | — |
| TC2/hi | 1 · 16.7 · 23.8 · 100.0 | — | — |
| TC3/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC3/hi | 1 · 100.0 · 70.0 · 0.0 | — | — |
| TC3/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC4/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC4/hi | 1 · 30.0 · 46.3 · 100.0 | — | — |
| TC5/en | 1 · 30.8 · 41.2 · 0.0 | — | — |
| TC5/hi | 1 · 42.9 · 62.7 · 100.0 | — | — |
| TC5/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC6/en | 1 · 8.3 · 8.6 · 100.0 | — | — |
| TC6/hi | 1 · 20.0 · 42.9 · 100.0 | — | — |
| TC6/hinglish | 1 · 100.0 · 100.0 · 0.0 | — | — |
| TC7/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC7/hi | 1 · 21.4 · 38.2 · 100.0 | — | — |
| TC8/en | 1 · 0.0 · 0.0 · 100.0 | — | — |
| TC8/hi | 1 · 27.3 · 44.0 · 100.0 | — | — |

## Organiser recordings · unverified references

| Group or language | Transcribe | CPU small | GPU large-v3 |
|---|---|---|---|
| all | — | 3 · 47.7 · 40.6 · 33.3 | — |
| en | — | 1 · 21.8 · 19.1 · 100.0 | — |
| hinglish | — | 2 · 62.7 · 53.6 · 0.0 | — |
| Rec1 | — | 1 · 96.9 · 87.2 · 0.0 | — |
| Rec2 | — | 1 · 21.8 · 19.1 · 100.0 | — |
| Rec3 | — | 1 · 42.6 · 34.0 · 0.0 | — |
| Rec1/hinglish | — | 1 · 96.9 · 87.2 · 0.0 | — |
| Rec2/en | — | 1 · 21.8 · 19.1 · 100.0 | — |
| Rec3/hinglish | — | 1 · 42.6 · 34.0 · 0.0 | — |
