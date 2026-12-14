# 04 Offline dialogue and knowledge base

## Progress

- Read steps 01–03 and the SIMULATED Control contract at 96f8e37. Froze the [evaluation queries and relevance sets](../../scripts/evaluate_kb.py) and captured the original top five before changing search.
- Baseline CI 49259752592 passed. Ranker push 8fc31e0 failed CI 49259970832 on Ruff C405. Replaced the list-to-set conversion. Added eight post-freeze queries and reviewed multilingual answer templates.
- CI 49260229404 passed at 89b5f94. Added serial text dialogue and typed adapter tests. The first PostgreSQL J2 replay exposed a numeric type mismatch. After accepting whole-rupee decimal results, local PostgreSQL 16 passed 70 tests including J2 and J3.
