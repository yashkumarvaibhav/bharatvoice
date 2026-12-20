# 12-recovery · SIMULATED spoken call recovery

## Progress

- Reproduced #11 and #13 against `5d14427` with synthetic finals on the live adapter and an offline writer transport. Used the expanded issue numbering.
- Added local language selection, confidential input suppression before numeric readback and an explicit consent step for voice transfers. The initial three-language replays and the banking rerun passed. Further boundary checks follow below.
