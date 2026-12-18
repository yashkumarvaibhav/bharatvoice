# 08a · Submission documentation

## Progress

- Reviewed the hosted call, compact retrieval, policy, SIMULATED queue and spending paths at `094243f`. No runtime changes or AWS operations.
- D3 and D7 are in the [README](../../README.md). D4 includes two [diagrams](../ARCHITECTURE.md) rendered with Mermaid CLI 12.2.0. Older reports retain their original measurements and link to historical setup where necessary.
- D5 separates [text scoring](../EVALUATION.md), component speech tests and projected cost. Eight fields await the orchestrator’s final run. The interruption summary below records aggregate results only.
- D6 uses a local synthetic call with a fresh bank database and an existing public KB index. See [events and spend](d6-audit-trail.md).

## Product interruption results

Aggregate product-path harness output at `fbeaff2`, Gnani across all languages, SIMULATED banking. The run measured 21 cuts across 18 scenarios. Playback stop delay was 100.5 ms minimum, 100.8 ms median and 107.4 ms maximum. No action executed in 18/18 scenarios. The final response was spoken in 3/3 rapid double interruptions. Three replies hit the writer cap. This aggregate is separate from the smaller [public speech checks](02d-gnani-speech.md).
