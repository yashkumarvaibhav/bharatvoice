# AU Voice Assist | Multilingual inbound banking

**AUreka UC3 · Team GitBooster · Yash Kumar Vaibhav · IIIT Delhi**

[Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Sample audit trail](docs/reports/d6-audit-trail.md) · [Runbook](docs/DEPLOY.md) · [Requirement coverage](docs/TRACEABILITY.md)

## In 30 seconds

Call from a browser in **11 languages**. Choose English, Hindi or Hinglish, or try the [regional pilot](docs/reports/10a-languages.md) in Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil or Telugu.

- Ask about fees or compare deposits. The assistant cites organiser documents and can suggest a product for a recognised need.
- Interrupt, switch languages or [request slower speech or simpler answers](docs/reports/10b-accessibility.md).
- Verify by silent keypad to check balances, holdings, deposits, loan instalments, card dues or filtered transactions.
- Block a debit card or change its payment settings after a masked readback and separate confirmation.
- Request a named team. The assistant sends a short summary and checks for a receipt.

**Banking, identity verification and team queues are SIMULATED.** Use synthetic scenarios only. Never speak credentials or enter real banking details.

## Results

On 2026-12-20, **typed** tests on `abd14cb` used a simulated bank. The video shows `c96eaea`, which adds regional routing changes, simulated SMS verification, judge access to bank records and revised caller guidance. Speech recognition and playback are outside these scores. The [subsequent sign-in and transaction changes](docs/reports/13c-admin-history.md) have separate regression tests.

| Test | Result |
|---|---|
| Organiser tasks | **183/184 (99.5%)**. One Hindi fixed-deposit turn missed the requested rate options. |
| Sealed public banking questions | **152/160 (95%)** fully correct. English 50/51, Hindi 53/56, Hinglish 49/53. |
| Difficult calls | **17/21** passed every answerable turn. |
| Factual review | No incorrect figures found in those 160 replies. One conflicting tariff required human review. |
| Sealed text latency across 255 turns | Median 2.1 seconds, 95th percentile 4.2 seconds. |
| Earlier regional pilot | 65/80 typed knowledge answers, 32/32 banking journeys and 8/8 transfers. |

See the [evaluation and limitations](docs/EVALUATION.md) and [presentation](deck/AU-Voice-Assist.pptx) ([version notes](deck/README.md)).

## Quick start

[Open the hosted demo](https://bharatvoice.yashkumarvaibhav.in) in Chrome and allow microphone access. Use the private invitation and synthetic numbers in the submission instructions. Choose a language and enter a number on **Calling from**. A guest can ask public questions. A recognised number selects a simulated customer.

When prompted, type the six digits from the **SIMULATED SMS** card on the keypad. The microphone pauses during entry. This demonstrates the flow without proving possession of a real phone. Confirm card changes separately. They persist across calls. Ask “What are my last five transactions?” and select an account if prompted. The bank returns up to five matching entries, newest first. Open [bank records](https://bharatvoice.yashkumarvaibhav.in/admin/) in a separate tab, use the sign-in form with the credentials in the submission instructions and sign out when finished. The viewer is read-only and expires after ten minutes. See the [two recorded calls](docs/video/SCRIPT.md) and [verification design](docs/reports/13a-otp.md).

For a free local browser call on Linux, install Docker Compose v2.20.2+, uv, Python 3.12, Node 22 or 24, Chrome, curl and OpenSSL. Free ports 80 and 443. From the repository root run

```sh
uv sync --locked
npm ci --ignore-scripts --no-audit --no-fund
npm test
CAPTURE=1 scripts/demo_check.sh
```

The script starts a disposable HTTPS stack, drives a synthetic microphone through verification and card confirmation, then removes the stack. Fake speech returns a fixed request. No API keys are needed. For manual use see [interactive local setup](docs/DEPLOY.md#free-rehearsal) and open `https://bharatvoice.localhost/softphone`. Free mode cannot answer arbitrary speech.

For lint and Python tests, point `DATABASE_URL` at a disposable PostgreSQL 16 database with pgvector installed and schema creation allowed. Install eSpeak NG and PostgreSQL client tools. Database tests can skip without the URL.

```sh
export DATABASE_URL="${DATABASE_URL:?set a disposable test database URL}"
make test
uv run --frozen python -m scripts.integration
```

The [CI workflow](.github/workflows/ci.yml) lists the full checks. Live speech and KB indexing incur charges and require [operator setup](docs/DEPLOY.md).

### Speech setup

The app image includes [Piper and two pinned voices](docs/THIRD-PARTY.md). The first build needs GitHub Releases and Hugging Face access. To run **outside Docker** on Linux x86_64 or aarch64, install the same verified files once with `uv run --frozen python -m voice.install_piper`. The default location is `~/.local/share/bharatvoice/piper`. Set `PIPER_DIR` for both installation and runtime to change it. Keep the system eSpeak NG library for fallback.

In live Gnani mode, the server prepares 37 public waiting clips across 11 languages and reuses them across calls and restarts. One full render cost [1.269 ledger credits](docs/reports/12b-voices.md). Missing clips leave silence. The phone cuts waiting audio as the reply starts or the caller interrupts. Free rehearsal uses a fixed tone and makes no provider requests.

## Demo journeys

| Try in a live demo | Watch for |
|---|---|
| Compare savings and fixed deposits in English | Public evidence, terms and qualifications without verification |
| Ask for a savings balance in Hindi, then select an account in English | Silent keypad verification and masked choices |
| Report a lost debit card in Hinglish | Clarification, readback and separate confirmation before a block |
| Dispute a payment or request a team | Context and a SIMULATED queue receipt |

The [six acceptance scripts](docs/SPEC.md#demo-scripts) also cover refusal and timeout recovery. The [D6 JSON](docs/reports/d6-audit-trail.json) shows one call across three journeys.

## Repository map

- `web/`, `app/`, `voice/` contain the browser, FastAPI call service and speech adapters.
- `dialogue/`, `kb/`, `data/kb/` handle conversation, evidence and tariff lookup.
- `control/`, `bank/`, `db/` enforce [policy](docs/CONTROL-LAYER.md) and store SIMULATED state.
- `tests/`, `scripts/`, `bench/` contain checks, replay tools and measured runs. `infra/` contains AWS deployment tooling.

## Disclosures

- **Data** comes from the [organiser package](data/organiser/README.md), including synthetic banking records, CASA and term deposits, assets, investments and insurance, the 23 April 2026 rates sheet, test cases and three recordings. Additional fixtures and speech samples are synthetic.
- **Live services** include Gnani Prisma recognition and Timbre synthesis for all 11 languages, OpenAI gpt-live-transcribe and gpt-4o-mini-tts speech fallback, OpenAI GPT-6 Luna with Meta Muse Ember 1.1 fallback for structured proposals, and OpenAI text-embedding-3-small for indexing. Gnani voices public answers and waiting phrases. For protected results the server runs Piper offline in English, Hindi and Hinglish, with local eSpeak NG for other languages or failure before the first audio. No private response goes to a speech or language model provider. Microphone audio can reach speech providers before filtering. Older experiments used other providers and models.
- **Regional wording** is machine-drafted and has had no native-speaker review. Regional speech evidence is synthetic only.
- **SIMULATED integrations** include the bank, keypad verification and team queues. A receipt confirms delivery only.
- **Hosting** uses AWS Mumbai, Caddy, Docker, PostgreSQL and pgvector. The hosted phone requires a private invitation during an active window. No real bank or human contact centre is connected.

## Known limitations

The projected ₹2.33 per connected minute excludes hosting, carrier fees, taxes and retries. Multi-part questions, changing subjects and implied amounts can produce incomplete or incorrect replies. Regional replies are slower (typed p50 4.7–8.0 s). Gujarati and Punjabi recognition was weak. The Hinglish sample did not demonstrate slower playback. Piper and Gnani use different female voices. One live request for transactions in a date range led to a merchant-status question despite passing in a typed rehearsal. The [listening samples](docs/reports/12b-voices.md#local-listening-files) need human review. Review [provider exposure](docs/ARCHITECTURE.md) and [measurement limits](docs/EVALUATION.md) before a live demonstration.

## Walkthrough edit

This example reproduces an earlier edit. For the submitted video see the [two-call timeline](docs/video/SCRIPT.md).

See the [earlier recording guide](docs/video/RECORDING-GUIDE.md).
Install LibreOffice Impress, Poppler utilities, FFmpeg with libass and libx264,
and a Devanagari font such as Noto Sans Devanagari. Keep media outside Git.
Save a plan like this as `~/Videos/aureka/cuts.json`.

```json
{
  "captions": "manual.srt",
  "cuts": [
    {"slide": 1, "duration": 12, "audio": "narration.mp4", "in": 2},
    {"file": "A.mp4", "in": 4.2, "out": 24.2},
    {"file": "B.mp4", "in": 3, "out": 14},
    {"slide": 5, "duration": 2}
  ]
}
```

Run from the repo root with a fresh output name.

```sh
python3 scripts/video/edit.py ~/Videos/aureka/cuts.json ~/Videos/aureka/final.mp4
```

Times are seconds within each source. Paths resolve beside the JSON. Repeat a file
to cut around pauses. Use the first mixed audio track. Slides are numbered from 1
in the 08c deck and rendered via LibreOffice PDF and Poppler PNG. Optional slide
audio starts at `in` (default 0), padded with silence or trimmed to duration.
Write or export a UTF-8 SRT against the **finished timeline**. Short fades sit
inside each cut. The editor burns captions and applies loudnorm across the mix
(target −16 LUFS) for 1080p30 H.264/AAC MP4. Check the final playback for
readable captions, clear speech and private input before sharing.
