# 02 · Browser voice spike

## Progress

- Started at 87cb050. Reviewed T1, M1, E2, the control contract, step 03 report and approved softphone and base styles. Reused the device, orb, controls and typography with local fonts.
- Built a SIMULATED call around a browser-independent session. The local launcher opens a file in offline Chrome. No server, telephony, LLM, bank, verification, AWS, cloud speech or new account is involved.
- Exercised six browser tests locally. [First browser CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49254251533) covered five. Added Chrome's native permission denial and retry with a synthetic device. [Original six-test CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49254903928) passed at 9e03d8a.
- Measured 30 synthetic interruptions and captured 112 screenshots. An English recognition probe missed the requested language. Live STT remains blocked.

- Fix 1 restored the approved purple header, responsive handset, active status and elapsed time, and Under the hood panel. Seven local browser tests passed, including timer advance, reconnect isolation and desktop control visibility. The original timing measurements below are from the pre-layout spike.

## Fix 1 · Layout and event privacy

The event panel uses only fixed session labels, language and microphone states with relative timestamps. It shows the last seven transitions in memory and clears on a new connection attempt. Event time starts with the attempt. The handset clock starts when the audio endpoint opens and stops on disconnect. The panel receives no keypad values, transcripts, identifiers, raw audio or banking results. No review selector or navigation to other pages is present.

At 1440×900 the approved 390×844 frame uses 80% scale. At 1280×720 it uses 74% so the bottom controls clear the viewport. Below the desktop breakpoint the panel follows the phone. The mobile handset fills the area below the bar. The screenshot script checks horizontal overflow, phone scrolling, desktop panel bounds and hit testing near the lower edge of every visible call and action button. It waits for a real timer tick before the first speaking capture.

## Results

[Raw measurements and summaries](02-replay.json) use milliseconds and nearest-rank percentiles. Each row has ten first-audio samples and ten cancellations. With ten samples p95 is the maximum.

| Greeting | n | First audio p50 | p95 | Cancellation p50 | p95 |
|---|---:|---:|---:|---:|---:|
| English | 10 | 157.2 | 261.3 | 62.3 | 76.5 |
| Hindi | 10 | 151.3 | 182.8 | 60.0 | 75.9 |
| Hinglish | 10 | 161.3 | 197.7 | 58.5 | 74.0 |

Run the [README setup](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/README.md#browser-softphone--simulated), then use the commands below from the repository root. The three evidence scripts replace their corresponding outputs.

```sh
npm test
node scripts/replay.js
python3 -m scripts.check_recognition
node scripts/screens.js
```

- Linux, headless Chrome 159.0.8154.58, Node 24.20.0, Playwright Core 1.57.0, Python 3.12.3, eSpeak NG 1.51. Each attempt uses a fresh page. The real synthesizer renders one complete fixed greeting in memory before Web Audio plays it. Incremental synthesis remains open. Only an allowlisted language ID crosses to the Node launcher.
- First audio starts at Start call dispatch, includes synthetic mic setup, process startup, rendering and decoding, and ends at the first sample above 0.001 absolute amplitude in a 256-sample analyser window polled about every 4 ms. No human permission time. The tap observes the playing source on a parallel branch of the output graph.
- After at least 350 ms and an audible window, a SIMULATED mic plays the corresponding synthetic interruption from voice/speak.py at 4× gain with clipping. Five per language add deterministic uniform noise of peak 0.025. English uses the default English caller voice against US English. Hindi and mixed speech use the Hindi voice. The local English caller voice name en-gb failed before sampling, so the replay uses en.
- Cancellation starts at caller source start dispatch, including any leading silence. The detector requires two consecutive animation frames above mean-square 0.0025. stopMs ends at the output stop call. quietMs ends at the first silent window after stop and the interrupted state. All 30 passed a further 20 silence checks spaced at least 5 ms apart. These are browser graph timings. Hardware latency, echo, background tab throttling and false triggers require separate testing.

## Boundaries and provider gaps

VoiceSession owns language in memory, call identity, cancellation and stale result rejection. A future transport provides open, capture, play, stop and close. The browser owns tracks, the analyser and audio context. Mute and keypad disable tracks and disconnect analysis. Leaving keypad restores the previous mute choice. Hang-up, device loss and pagehide stop tracks and playback. A late permission grant is stopped. The keypad is a disabled preview with no submission path. No caller audio, transcript, digits or secrets are saved.

The [English probe](02-recognition.json) used FFmpeg 6.1.1 ASR with the installed PocketSphinx en-us model on the fixed caller-en sample only. It produced a nonempty hypothesis and missed both the target and exact phrase in one attempt. Only flags are saved. No suitable offline Hindi or Hinglish recognizer was available. The browser never forwards mic input to recognition. Sound detection cannot infer words or corrections. The language buttons are authoritative.

Remaining tests include offline recognition across accents, noise, code switching and corrections, unsolicited-secret suppression, listener-rated intelligibility of all three greetings, streaming synthesis and echo-resistant interruption. E2 end-of-turn meaningful audio, backend wait, load, cost, security and journey outcomes remain unmeasured. No WER or live dialogue claim.

## Screenshots

Fix 1 replaces all 112 original captures and adds 32 desktop viewport captures, for 144 images across 16 states. Desktop shots are viewport-only. Mobile and tablet shots include the panel below the fold.

| Desktop viewport | Start | Active call | Keypad | All states |
|---|---|---|---|---|
| 1280×720 | [Idle](02-sheet.jpg) | [English](02-sheet.jpg) | [Paused](02-sheet.jpg) | [16 captures](02-sheet.jpg) |
| 1440×900 | [Idle](02-sheet.jpg) | [Hinglish](02-sheet.jpg) | [Paused](02-sheet.jpg) | [16 captures](02-sheet.jpg) |

[360](02-sheet.jpg) · [390](02-sheet.jpg) · [768](02-sheet.jpg) · [1024](02-sheet.jpg) · [1280](02-sheet.jpg) · [1440](02-sheet.jpg) · [1920](02-sheet.jpg)

Each width covers idle, connecting, preparing, English, Hindi, Hinglish, muted, interrupted, keypad, ready, device loss, denial, listen-only, ended, text fallback and audio unavailable. The browser suite and screenshots use deterministic tones, synthetic tracks and controlled errors. The replay uses synthesized speech. Screenshots show the application while consent is pending. Native browser chrome is outside the page.


Full screenshots: GitHub Actions artifact `screens-<sha>` of each CI run (kept 30 days); this report links the contact sheet (D-036).
