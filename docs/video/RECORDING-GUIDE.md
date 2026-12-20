# Record AU Voice Assist on Zorin

This earlier recording plan remains for reference. See the [submitted walkthrough timeline](SCRIPT.md) for the two live calls.

Keep this page on your phone. Record the calls first and [narration](SCRIPT.md)
last. All customers are synthetic. Banking, verification and queues are **SIMULATED**.

## Before opening the mic

1. Plug in headphones. Turn on Do Not Disturb. Close other audio apps. Use a clean Chrome window with only the demo. Hide bookmarks and personal details.
2. Create `~/Videos/aureka/` in Files. Keep everything there, outside Git.
3. The live softphone assigns **the first synthetic customer** to each new call. There is no customer picker. Use that same customer for A–D.
4. For B, C and D have the **first entry’s eight digits** ready privately from the active deployment’s verifier file, `/state/.demo-codes.json`, field `[0].code`. Keep leading zeroes. [Seed logic](../../control/verifier.py) generates them randomly. A different seed will fail. Use the [private handoff](../DEPLOY.md#data-and-cost-boundaries) from the operator. If missing, stop before B. Never guess, say, film or paste them into chat.
5. Enter **your access code** with OBS stopped before each new call. Choose the language below. Click **Start call** and allow Chrome microphone access. Wait for the greeting to finish before speaking. Start recording once the private field has cleared.

## OBS on GNOME Wayland

1. Create a scene. In **Sources → + → Window Capture (PipeWire)** choose the Chrome window in the GNOME picker and share it. If offered **Screen Capture (PipeWire)** instead, select **Window** in the picker. Confirm only Chrome appears. Keep it open and unminimised.
2. Under **Settings → Video**, set both canvas and scaled output to **1920×1080**, common FPS **30**. Right-click the source → **Transform → Fit to Screen**. Check that the prompt, keypad and bottom controls fit.
3. Under **Settings → Audio**, choose the headphones’ output for **Desktop Audio** and your microphone for **Mic/Aux**. Use 48 kHz. Leave monitoring off. In Advanced Audio Properties tick track 1 for both. Avoid duplicate capture sources.
4. Under **Settings → Output**, use Simple mode, High Quality, H.264, **Matroska (.mkv)**. Browse to the folder above. Set Start Recording and Stop Recording hotkeys under **Settings → Hotkeys**. Check they work while Chrome has focus. Otherwise use the OBS buttons.
5. Keep the mouse visible for confirmation. **Stop recording before any private input.** OBS still records your mic when the phone pauses its own.

## First take · 30-second test

Before calling, play a local non-private sound in Chrome. Record ten seconds
of that, ten seconds of yourself saying “Testing AU Voice Assist”, then both
together while moving the pointer. Stop. Play back the MKV on headphones.

- Check picture, cursor, readable text and both voices or sounds. Neither meter should hit red. Fix a blank picture by reselecting Chrome in the portal.
- If one side is silent, reselect its device and check track 1. If there’s echo, check headphones and duplicate audio sources. Repeat until clean. Close the test tab.

## Every private keypad step

Keep the verification request on film. **Stop OBS** and check its recording
indicator is off. Click the eight digits silently on the softphone. Move to
**✓**. Once only dots are visible and no key is highlighted, restart OBS,
then click **✓**. This captures the whole reply. Keep both files as
`B-before` and `B-after`, for example. The confirmation button in C stays on film.

## A · English · first customer · no keypad

> What is the minimum tenure for a fixed deposit?

Expect a minimum of **7 days**. The rehearsed answer went up to **10 years**.
Hold on **CASA+TD KB.docx · Key Features**. Retake if the source is missing,
the minimum is wrong or the assistant asks for verification.

## B · हिंदी · first customer · private keypad

> मेरे बचत खाते में कितना पैसा है?

Wait for Hindi verification. Follow the private keypad step. Wait for choices
**0001** and **0002**. Stay in this call. Say exactly

> The first one. Can we switch to English?

Expect English, **0001**, **₹9,46,213**. Retake if it skips verification,
loses the choice, changes account or continues in Hindi.

## C · English · first customer · private keypad then Confirm

> Please temporarily block my debit card.

Follow the private keypad step. Listen for **3257**, a **temporary** block
and a warning that payments and ATM withdrawals will stop. If anything differs,
choose **2 · Cancel** and start over.

Only after that readback click **1 · Confirm** once on camera. Wait for
**Bank confirmed** and a temporary block on **3257**. Retake from a fresh
call if success comes early, the result is pending or the final status is missing.
Never splice a successful result onto a different request.

## D · English · first customer · private keypad

> How much is my next loan EMI?

Say E-M-I as letters. Follow the private keypad step. Expect **₹9,164** on
**9 September 2027**. Retake if either is missing, it quotes a different
amount or date, or it tries to initiate a payment.

## Save each take

1. Leave a quiet beat after the answer. End the call and stop OBS before preparing the next one. Retake clipped or misheard turns. Wording can vary. Compare meaning with the [typed rehearsal](../reports/08e-rehearsal.md).
2. With the call closed and a neutral Chrome tab visible, mute Desktop Audio in OBS. Record the quoted [script](SCRIPT.md) paragraphs as `narration.mkv`. Leave a short pause between them. Restore Desktop Audio for retakes.
3. Use **File → Remux Recordings** in OBS. Add the MKVs, choose matching MP4 names in `~/Videos/aureka/` and click **Remux**. Keep the originals. [OBS recording and remux guide](https://obsproject.com/kb/standard-recording-output-guide).
4. Play each MP4. Check both sides, no private entry or notifications, and clear audio through the last word. Keep the best takes labelled A–D and narration for the later edit. Leave the slides and captions for that edit.
