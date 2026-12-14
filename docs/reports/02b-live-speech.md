# 02b Live speech · SIMULATED banking

## Progress

- Started at cf3baea. Checked M-02 SSO TeamDeveloper, M-05 Mumbai, M-11/12/13 on-demand only, M-17 no credentials in Git and M-20 no cloud storage.
- J6 preserves the audit decision PENDING for a lost response. Only RECORDED with the matching request, suffix and expected block state allows the adapter to announce the rechecked state and offer Cards.
- [J6 CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49273452912), [provider CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49275016865) and [socket CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49275860059) passed.
- Reused the owner's durable Kajal PCM copy after the spending change. No further synthesis through Polly. All 19 group/language cells represented. Owner audio deferred to 02c.
- Chrome and the real local socket passed with fake providers and a disposable PostgreSQL schema. The local stock voice returned audio in [CPU smoke](../../bench/results/smoke-local.json). [AWS smoke](../../bench/results/smoke-aws.json) closed during input with `received 1011 (internal error); then sent 1011 (internal error)`. No provider access or quota message surfaced. One attempt only. The underlying exception was suppressed for payload privacy. Do not rely on this live AWS path for a demo.

## Usage

[Usage record](../../bench/results/usage.json). Original approval covered 184 Kajal neural syntheses (12,657 reference characters, 16,803 reserved including SSML). The subsequent 5,000 total was already exceeded when received. No more Polly calls allowed. Transcribe reserved 255 seconds before interruption including probe and unfinished streams, 255 more for missing strata, and 15 for the single live attempt. In total 8.75 reserved minutes including minimums, 8.5 sample and 0.25 smoke. The 29 completed sample files contain 142.005 seconds. Billable minimums and unreturned attempts explain the difference. Conservative estimate USD 0.478848 at USD 0.024/min and USD 16/million characters. These are assumptions, not a billing statement. No AWS resources, batch jobs, uploaded objects or cloud logs created by the app.

## Browser

[Stop dispatch samples](02b-barge.json) cover synthetic mic onset to the first scheduled Web Audio source stop, including capture buffering. No acoustic output measurement. [360](02b-screens/360/), [390](02b-screens/390/), [768](02b-screens/768/), [1024](02b-screens/1024/), [1280](02b-screens/1280/), [1440](02b-screens/1440/), [1920](02b-screens/1920/). Each shows idle, connecting, listening during playback, mute, interrupted partial caption, verification, masked input, confirmation, resumed and ended. Run `CAPTURE=1 uv run --frozen python -m scripts.live_check` with the integration prerequisites. CI runs one viewport without capture or provider dependencies.
