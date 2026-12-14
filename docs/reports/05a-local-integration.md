# 05a Local integration · SIMULATED

## Progress

- Started at fbca70c. Reviewed the approved softphone and console, SPEC, traceability, Control contract and reports 02–05.
- Added a serial adapter, per-turn capabilities, explicit closure and checks for matching bank and queue receipts. Local PostgreSQL passed 60 focused tests across Control, dialogue, queue and adapter.
- First push 180078a stopped at Ruff formatting in [Actions 49269317376](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49269317376). Reformatted the queue check.
- Wired the existing file softphone through Playwright and private pipes. Ran ten local SIMULATED calls, including a callback held until hang-up. Checked the console timeline against each acknowledged call. Replaced the preview label, recaptured and checked all 182 image widths.
