# 06a · Local production rehearsal · SIMULATED banking

## Progress

- Started from 889a9be on task/06a-production-local. Reviewed the spec, coverage, hosting advice, 04c/04d and organiser manual. Local work only. No AWS or paid inference.
- Isolating live calls on dedicated PostgreSQL connections. The SIMULATED demo starts with all three switches enabled as in the 04c change-of-mind rehearsal. Each caller gets a distinct principal and private controls, keypad counters, proofs and pending actions. Shared records are read-only product data, write receipts keyed by random request, categorical audit and queue events.
