# 13a · SIMULATED SMS on the secure keypad

## Progress

Implemented on `task/13a-otp` from `f6e9919`. The control and socket changes are in `373dff7`, the existing keypad adapter compatibility fix is in `2783273`, and the softphone and Chrome checks are in `62c3e46`.

## What the caller sees

When an identified caller reaches verification, the softphone pauses the microphone and shows a SIMULATED SMS above the keypad. It shows the last four digits of the registered mobile and explains why the code is visible. Enter the six digits and tap ✓. The existing eight-digit operator code also works. Card changes still require a separate confirmation. A guest cannot receive a code.

[View the 390 and 1440 px contact sheet](13a-sheet.jpg). The [Chrome driver](../../scripts/otp_check.js) tests both the issued code and the operator code. For screenshots only, it substitutes illustrative digits so the captures never retain an issued credential. Local PNGs are `docs/reports/13a-390.png` and `docs/reports/13a-1440.png`. CI includes the same views under `13a-screens/{390,1440}/keypad.png` in its screenshots artifact.

The first CI mobile capture showed missing Devanagari glyphs in the prompt. Both 13a screenshots now show the same English call, with a fit check at each size. The seven-width browser run continues to exercise English, Hindi and Hinglish.

## Verification and privacy

- [Control](../../control/local.py) checks the current cursor, verification phase and identified customer. The [bank projection](../../bank/caller.py) returns only the registered suffix for an unlocked customer.
- The [verifier](../../control/verifier.py) draws six digits with `secrets` and retains a salted scrypt digest in call memory. It checks both IDs and a five-minute monotonic deadline. Replacement, successful verification by either method, lockout, cancellation and call teardown invalidate the challenge. An ordinary failed attempt keeps the same code. Both methods share the existing three-failure, 15-minute customer lockout.
- The [socket](../../app/live.py) delivers one separate `simulated_otp` frame per issue, including after streamed replies. The audit contains `otp_issued` with no details. The regional dialogue adapter receives only the verification outcome. The [phone](../../web/local.js) clears the code and suffix on success, cancellation, expiry or call end.
- This is a SIMULATED demonstration. Showing the code in the same browser does not prove possession of a mobile phone. No SMS service, paid provider, AWS resource or deployment was used.

## Checks

The [OTP tests](../../tests/test_otp.py) cover leading zeros, input shape, binding, replacement, expiry, replay, lockout, guest and stale requests, both socket paths, audit contents and speech isolation. Tests use synthetic data and disposable PostgreSQL 16 schemas.

| Local command | Result |
| --- | --- |
| `make test` | Ruff lint and format passed. All 2,324 Python tests passed with two dependency deprecation warnings. |
| `npm test` | All eight Chrome voice checks passed. |
| `uv run --frozen python -m scripts.integration` | All 11 SIMULATED journeys passed with the original private keypad codes and reference traces. |
| `CAPTURE=1 uv run --frozen python -m scripts.live_check` | Passed at 360, 390, 768, 1024, 1280, 1440 and 1920 px. Includes masked entry, microphone pause and separate confirmation. |
| `CAPTURE=1 scripts/demo_check.sh` | The local HTTPS/WSS rehearsal passed at the same seven widths. The 390 px run also checked cancellation, re-entry and ending the call during verification. |

An additional local check opened four simultaneous SIMULATED sockets using fake speech. Two belonged to the same customer, one to another customer and one to a guest. All three attempts with a different socket’s code failed. The three identified callers then reached separate confirmation with their own codes. The guest received no code and there were no card writes.

The initial suite exposed a test double that accepts a single keypad argument. Calls without a live challenge now use that original interface. The first Chrome run also caught vertical overflow in the desktop phone frame. The verification layout now uses tighter spacing. The HTTPS reconnect check resets the synthetic microphone tone before the next call.

[GitHub Actions run 50649550948](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50649550948) passed on the implementation commit and uploaded the screenshot artifact.

13a DONE 62c3e46b1bcb00d5ea97aa115dfe45c8cc72f91b CI 50649550948
