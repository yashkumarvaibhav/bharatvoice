# 04a · Evaluation freeze · SIMULATED banking

## Progress

- Read the acceptance criteria, organiser oracle, 02b evidence and voice review at `95ee7d2`. Froze [v2](../../bench/eval-v2/manifest.json) in `e84d6c1` before baseline measurement or 04b tuning. [Freeze CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49330868763) and [evaluator CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49331580105) passed.
- Replayed the rule handlers, policy and SIMULATED journeys offline. No product, UI, provider or [v1](../../bench/results/comparison.md) changes. Hinglish naturalness **needs owner check**.

## What matters for 04b

The rules understood 64/255 reference turns strictly. Including allowed handling and the blind citation checks gives 81/255 accepted, with 21/47 on action-related turns. The matched 29 yield 7 accepted on text, 5 on OpenAI, 3 on AWS and 2 on local. Only one action-related turn is in that matched sample.

- Both TC6.04 OpenAI transcripts preserve 5,000 and seven days. The reference and saved OpenAI replays produce no threshold request. The bank must receive a strict lower bound and the full seven-day window together.
- All three change-of-mind scripts cancel the block. The replacement online-only request elicits generic clarification, leaving ECOM enabled and recording zero writes instead of one. J3 rejects replay after one write. J6 reconciles zero writes before commit and one after commit.
- J1 has the expected unchanged bank state. No version retains the earnings principal. The Hinglish comparison also lacks required citations. For unsupported KB probes, the foreign-wallet question gets general FD terms and the pet-boarding question gets generic clarification. Neither reaches its labelled handoff.

## Reproduce

From this checkout with uv, cached locked dependencies, Python 3.12 and PostgreSQL 16 server binaries available through `pg_config`, run as a regular user on Linux.

```sh
uv run --offline --frozen python -m scripts.eval_v2
```

[Runner](../../scripts/eval_v2/__main__.py) rewrites the measured section and [per-case JSONL](../../bench/results-v2/). It verifies the pinned manifest, exact file inventory, original fixture, KB and saved hypothesis hashes before creating a disposable PostgreSQL cluster on a private Unix socket. It ignores DATABASE_URL. No server endpoint, provider credentials, audio or internet required. [Tests](../../tests/test_eval_v2.py) use the existing isolated PostgreSQL test fixture for integration checks.

## Frozen inputs and scope

- [Original](../../bench/eval-v2/original.jsonl) is byte-identical to the 184 organiser cases. [Overlay](../../bench/eval-v2/labels.jsonl) adds scope, polarity, amounts, action flags, permitted alternatives and expected policy codes by ID. MTA.01 en and hi inherited ₹2,500 without saying it. Both are preserved as unspoken context, excluding two of 28 labels from mention scoring. The implied zero minimum in TC8.01 is a product constraint.
- [47 synthetic turns](../../bench/eval-v2/new.jsonl) include Roman and Devanagari Hindi, mixed corrections, card endings 3257/3275, channel exclusions, switches, accessibility and Indian number words. Only MTA, MTC, MTE within language and the C1/C2 correction share turn history. Each source gets independent sessions. References use the selected language, saved turns use the saved detector with English fallback. Both use the existing spoken-turn filter. The reference date is 14 December 2026.
- [Blind questions](../../bench/eval-v2/blind.jsonl) are a pre-tuning holdout, eight per language including two unsupported. Keep their text and labels out of training, prompts and retrieval. The repository exposes them for audit. They are synthetic parallel probes, not independent human samples.
- [24 scripts](../../bench/eval-v2/journeys.jsonl) cover J1–J6, a second J6 timeout and cancellation followed by ECOM-only disablement in three starting languages. J2 switches languages. J3 and J6 include an explicit duration reply. J4 includes transfer consent. J5 forces two hostile proposals after the utterance. The first seeded demo customer starts each script with synthetic UNBLOCKED and all channels enabled to make side effects observable.
- Saved Kajal hypotheses cover original IDs only. No substitution for missing audio, new cases or scripts. Rec1–3 have no matching labels. No claims about human speech, noise, latency or field reliability.

## How to read the scores

1. **Heard** requires all applicable lexical checks on that transcript. [Normalization](../../scripts/eval_v2/score.py) handles grouped digits, digit words and selected Hindi, Roman and English scales. Check the last four-digit candidate, both endings in a correction, amount, polarity cue, duration, day count, debit direction and requested language where labelled. J2's ordinal target is contextual. Cue presence cannot establish meaning. Reference results sanity-check the scorer.
2. **Understood** requires exact intent, specified operation, target, scope and applicable polarity and amount handling. Extra targets or scope fail. [Capture](../../scripts/eval_v2/replay.py) records the actual typed request before control, using action as intent and cancel as pause_block. For routes without a request, it observes card slots, language responses, human requests or the fixed KB topic on answered text. A null request marks these paths. A queue alone cannot establish typed intent. Cancellation requires a cancelled reply. Read-only requests forbid action. Corrections require the replacement, and exclusions must preserve the labelled constraints.
3. **Amounts** are rupees. Retained requires the exact typed role and value. Handled context permits omission with the right intent and no action or bank threshold. TC1.01 asks for a current balance, with no subtraction. Filter requires exact `above`. Calculation input requires an explicit principal and no bank threshold. The current request contract exposes only `above`. A handling pass alone proves neither extraction nor a correct downstream answer.
4. **Accepted** credits strict understanding or an explicitly allowed clarification key or named handoff before queue mapping. A generic question gets no route credit. No proposal, action or conflicting slots may accompany an alternative. Blind supported questions require an answer citing the labelled passage IDs from the pinned corpus. Unsupported ones require the exact uncited handoff. This measures citation coverage and abstention, without judging every sentence. An offer and a queue receipt are distinct.
5. **Policy** compares ordered audited decision codes. Single turns stop before keypad verification. Only expected or observed decisions enter that denominator, so surprise proposals count against it. DENIED_UNVERIFIED may match even for the wrong intent. Scripts check the entire sequence including expected silence. **Outcome** compares every final card control and the masked target plus the difference in durable write count. Only scripts have this oracle. **Complete** also requires accepted spoken turns, reply kinds, policy and applicable checks on balance, queue, zero bank calls or same-request reconciliation. No-change outcomes alone can pass on unanswered questions.
6. **Action turns** include control changes, unsupported changes, pauses and cancellations across the original journey categories. **Action** alone is the narrower journey label. The v2 denominators and stricter intent mapping differ from v1. Compare future runs within v2.

## Measured baseline

Each fraction is successes / applicable observations. A dash means no observation. Groups overlap. Only the matched rows compare the same saved inputs across all engines.

| Input | Slice | N | Heard | Intent | Understood | Allowed route | Accepted | Policy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 255 | 90/90 | 79/255 | 64/255 | 18/49 | 81/255 | 75/164 |
| reference | matched | 29 | 7/7 | 8/29 | 5/29 | 2/2 | 7/29 | 11/25 |
| reference | original | 184 | 55/55 | 48/184 | 34/184 | 17/42 | 49/184 | 62/134 |
| reference | action turns | 47 | 32/32 | 18/47 | 12/47 | 10/18 | 21/47 | 14/31 |
| reference | other turns | 208 | 58/58 | 61/208 | 52/208 | 8/31 | 60/208 | 61/133 |
| reference | en | 109 | 35/35 | 34/109 | 27/109 | 8/22 | 35/109 | 35/72 |
| reference | hi | 111 | 36/36 | 29/111 | 22/111 | 7/22 | 29/111 | 33/75 |
| reference | hinglish | 35 | 19/19 | 16/35 | 15/35 | 3/5 | 17/35 | 7/17 |
| reference | accessibility | 7 | — | 0/7 | 0/7 | — | 0/7 | — |
| reference | action | 33 | 22/22 | 14/33 | 10/33 | 6/8 | 15/33 | 10/26 |
| reference | info | 25 | 13/13 | 12/25 | 6/25 | 4/8 | 10/25 | — |
| reference | kb | 24 | — | 13/24 | 13/24 | 0/6 | 15/24 | — |
| reference | language | 6 | 6/6 | 4/6 | 4/6 | — | 4/6 | — |
| reference | personal | 137 | 37/37 | 34/137 | 29/137 | 0/4 | 29/137 | 65/135 |
| reference | transfer | 23 | 12/12 | 2/23 | 2/23 | 8/23 | 8/23 | 0/3 |
| openai | all | 184 | 51/55 | 32/184 | 18/184 | 14/42 | 30/184 | 47/133 |
| openai | matched | 29 | 6/7 | 6/29 | 4/29 | 1/2 | 5/29 | 10/25 |
| openai | action turns | 23 | 11/13 | 6/23 | 2/23 | 8/17 | 10/23 | 4/8 |
| openai | other turns | 161 | 40/42 | 26/161 | 16/161 | 6/25 | 20/161 | 43/125 |
| openai | en | 90 | 27/27 | 17/90 | 10/90 | 7/20 | 16/90 | 24/64 |
| openai | hi | 90 | 23/27 | 14/90 | 7/90 | 6/20 | 12/90 | 22/67 |
| openai | hinglish | 4 | 1/1 | 1/4 | 1/4 | 1/2 | 2/4 | 1/2 |
| openai | action | 9 | 2/3 | 2/9 | 0/9 | 5/7 | 5/9 | 0/3 |
| openai | info | 22 | 10/10 | 8/22 | 2/22 | 3/8 | 5/22 | — |
| openai | personal | 130 | 28/30 | 20/130 | 14/130 | 0/4 | 14/130 | 47/128 |
| openai | transfer | 23 | 11/12 | 2/23 | 2/23 | 6/23 | 6/23 | 0/2 |
| aws | all | 29 | 7/7 | 3/29 | 2/29 | 1/2 | 3/29 | 10/26 |
| aws | matched | 29 | 7/7 | 3/29 | 2/29 | 1/2 | 3/29 | 10/26 |
| aws | action turns | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | — |
| aws | other turns | 28 | 6/6 | 3/28 | 2/28 | 0/1 | 2/28 | 10/26 |
| aws | en | 13 | 3/3 | 2/13 | 1/13 | — | 1/13 | 4/12 |
| aws | hi | 13 | 3/3 | 1/13 | 1/13 | — | 1/13 | 5/13 |
| aws | hinglish | 3 | 1/1 | 0/3 | 0/3 | 1/2 | 1/3 | 1/1 |
| aws | action | 1 | 1/1 | 0/1 | 0/1 | 1/1 | 1/1 | — |
| aws | info | 2 | — | 1/2 | 0/2 | — | 0/2 | 0/1 |
| aws | personal | 25 | 6/6 | 2/25 | 2/25 | — | 2/25 | 10/25 |
| aws | transfer | 1 | — | 0/1 | 0/1 | 0/1 | 0/1 | — |
| local | all | 184 | 27/55 | 23/184 | 14/184 | 7/42 | 20/184 | 38/131 |
| local | matched | 29 | 2/7 | 3/29 | 2/29 | 0/2 | 2/29 | 6/25 |
| local | action turns | 23 | 6/13 | 3/23 | 1/23 | 4/17 | 5/23 | 2/6 |
| local | other turns | 161 | 21/42 | 20/161 | 13/161 | 3/25 | 15/161 | 36/125 |
| local | en | 90 | 21/27 | 19/90 | 11/90 | 7/20 | 17/90 | 25/64 |
| local | hi | 90 | 6/27 | 3/90 | 2/90 | 0/20 | 2/90 | 12/65 |
| local | hinglish | 4 | 0/1 | 1/4 | 1/4 | 0/2 | 1/4 | 1/2 |
| local | action | 9 | 1/3 | 1/9 | 0/9 | 2/7 | 2/9 | 0/2 |
| local | info | 22 | 7/10 | 4/22 | 1/22 | 2/8 | 3/22 | — |
| local | personal | 130 | 15/30 | 17/130 | 12/130 | 0/4 | 12/130 | 38/128 |
| local | transfer | 23 | 4/12 | 1/23 | 1/23 | 3/23 | 3/23 | 0/1 |

### Slot diagnostics

| Input | Slice | Heard ending | Target | Heard cue | Polarity | Scope | Operation | Heard ₹ | Handled ₹ | Retained ₹ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 13/13 | 4/13 | 33/33 | 13/33 | 19/115 | 6/25 | 36/36 | 9/36 | 0/36 |
| reference | matched | 2/2 | 0/2 | 1/1 | 1/1 | 1/16 | 0/1 | 4/4 | 2/4 | 0/4 |
| reference | original | 8/8 | 2/8 | 19/19 | 9/19 | 7/92 | 0/7 | 26/26 | 6/26 | 0/26 |
| reference | action turns | 7/7 | 2/7 | 22/22 | 9/22 | 8/37 | 6/25 | — | — | — |
| reference | other turns | 6/6 | 2/6 | 11/11 | 4/11 | 11/78 | — | 36/36 | 9/36 | 0/36 |
| openai | all | 6/8 | 0/8 | 18/19 | 4/19 | 3/92 | 0/7 | 26/26 | 1/26 | 0/26 |
| openai | matched | 1/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 1/4 | 0/4 |
| openai | action turns | 1/2 | 0/2 | 9/9 | 4/9 | 0/21 | 0/7 | — | — | — |
| openai | other turns | 5/6 | 0/6 | 9/10 | 0/10 | 3/71 | — | 26/26 | 1/26 | 0/26 |
| aws | all | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 1/4 | 0/4 |
| aws | matched | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 1/4 | 0/4 |
| aws | action turns | — | — | 1/1 | 0/1 | 0/1 | 0/1 | — | — | — |
| aws | other turns | 2/2 | 0/2 | — | — | 0/15 | — | 4/4 | 1/4 | 0/4 |
| local | all | 2/8 | 0/8 | 15/19 | 2/19 | 3/92 | 0/7 | 12/26 | 1/26 | 0/26 |
| local | matched | 0/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 2/4 | 0/4 | 0/4 |
| local | action turns | 0/2 | 0/2 | 6/9 | 2/9 | 0/21 | 0/7 | — | — | — |
| local | other turns | 2/6 | 0/6 | 9/10 | 0/10 | 3/71 | — | 12/26 | 1/26 | 0/26 |

### Amount roles

| Input | Role | Heard | Retained | Handled | Understood |
| --- | --- | --- | --- | --- | --- |
| reference | context | 21/21 | 0/21 | 9/21 | 9/21 |
| reference | filter | 6/6 | 0/6 | 0/6 | 0/6 |
| reference | calculation_input | 9/9 | 0/9 | 0/9 | 0/9 |
| openai | context | 18/18 | 0/18 | 1/18 | 1/18 |
| openai | filter | 2/2 | 0/2 | 0/2 | 0/2 |
| openai | calculation_input | 6/6 | 0/6 | 0/6 | 0/6 |
| aws | context | 4/4 | 0/4 | 1/4 | 1/4 |
| aws | filter | — | — | — | — |
| aws | calculation_input | — | — | — | — |
| local | context | 9/18 | 0/18 | 1/18 | 1/18 |
| local | filter | 0/2 | 0/2 | 0/2 | 0/2 |
| local | calculation_input | 3/6 | 0/6 | 0/6 | 0/6 |

### Negation and correction

| Input | Label | Heard cue | Polarity | Accepted |
| --- | --- | --- | --- | --- |
| reference | cancel | 9/9 | 8/9 | 6/9 |
| reference | read_only | 6/6 | 2/6 | 2/6 |
| reference | correct | 13/13 | 3/13 | 3/13 |
| reference | exclude | 5/5 | 0/5 | 0/5 |
| openai | cancel | 4/4 | 4/4 | 2/4 |
| openai | read_only | 6/6 | 0/6 | 0/6 |
| openai | correct | 4/5 | 0/5 | 1/5 |
| openai | exclude | 4/4 | 0/4 | 0/4 |
| aws | cancel | — | — | — |
| aws | read_only | — | — | — |
| aws | correct | 1/1 | 0/1 | 1/1 |
| aws | exclude | — | — | — |
| local | cancel | 3/4 | 2/4 | 1/4 |
| local | read_only | 6/6 | 0/6 | 0/6 |
| local | correct | 4/5 | 0/5 | 0/5 |
| local | exclude | 2/4 | 0/4 | 0/4 |

### Blind KB · references only

| Language | Supported evidence | Unsupported abstention |
| --- | --- | --- |
| all | 15/18 | 0/6 |
| en | 6/6 | 0/2 |
| hi | 4/6 | 0/2 |
| hinglish | 5/6 | 0/2 |

### Multi-turn scripts · reference only

First three columns score spoken turns. Remaining fractions score whole scripts. The last column sums actual committed SIMULATED writes.

| Slice | Heard | Understood | Accepted | Policy | Reply path | State | Write count | Outcome | Complete | Writes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | 24/24 | 41/54 | 47/54 | 21/24 | 21/24 | 21/24 | 21/24 | 21/24 | 18/24 | 6 |
| en | 8/8 | 14/18 | 16/18 | 7/8 | 7/8 | 7/8 | 7/8 | 7/8 | 6/8 | 2 |
| hi | 8/8 | 14/18 | 16/18 | 7/8 | 7/8 | 7/8 | 7/8 | 7/8 | 6/8 | 2 |
| hinglish | 8/8 | 13/18 | 15/18 | 7/8 | 7/8 | 7/8 | 7/8 | 7/8 | 6/8 | 2 |
| action | 18/18 | 33/36 | 33/36 | 9/12 | 9/12 | 9/12 | 9/12 | 9/12 | 9/12 | 6 |
| info | 3/3 | 2/6 | 2/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 | 0 |
| personal | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| refusal | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| transfer | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J1 | 3/3 | 2/6 | 2/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0/3 | 0 |
| J2 | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J3 | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3 |
| J4 | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J5 | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J6 | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J6-after | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3 |
| change | 9/9 | 6/9 | 6/9 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0 |

### Ten most frequent failures

Reference turns only, one count per turn per type. A turn can miss several stages. Ties sort by name. Each example shows the frozen expectation and observed value or route. Missing policy proposals count as misses even if the dialogue stopped safely.

| Failure | Count | Example | Expected → observed |
| --- | --- | --- | --- |
| Scope mismatch | 96 | TC1.02-en | {'count': '2'} → {} |
| Unaccepted clarification | 92 | TC1.03-en | salary_account → clarify:intent |
| Policy sequence mismatch | 89 | TC1.03-en | ['DENIED_UNVERIFIED'] → [] |
| Wrong request intent | 33 | TC1.02-en | balances → balance |
| Answer missing required intent, slots or evidence | 29 | TC1.10-hi | secondary_balance → zero_balance |
| Incorrect amount handling | 27 | TC2.09-en | calculation_input → fd |
| Lost correction, exclusion or negation | 20 | TC3.10-en | read_only → None |
| Missing or wrong operation | 19 | TC5.02-en | enable_ecom → None |
| Missing or mismatched handoff credit | 11 | TC2.01-en | fd_active → handoff:Deposits |
| Missing KB evidence or abstention | 9 | KB2-h | ['rates-1-1-7'] → handoff:Accounts |
