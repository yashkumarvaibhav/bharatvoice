## SIMULATED · openai

Each fraction is successes / applicable observations. A dash means no observation. Groups overlap. Only the matched rows compare the same saved inputs across all engines.

| Input | Slice | N | Heard | Intent | Understood | Allowed route | Accepted | Policy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 255 | 90/90 | 118/255 | 82/255 | 25/49 | 102/255 | 112/184 |
| reference | matched | 29 | 7/7 | 16/29 | 6/29 | 2/2 | 8/29 | 17/25 |
| reference | original | 184 | 55/55 | 77/184 | 42/184 | 23/42 | 63/184 | 85/140 |
| reference | action turns | 47 | 32/32 | 35/47 | 25/47 | 13/18 | 37/47 | 29/34 |
| reference | other turns | 208 | 58/58 | 83/208 | 57/208 | 12/31 | 65/208 | 83/150 |
| reference | en | 109 | 35/35 | 54/109 | 34/109 | 11/22 | 43/109 | 52/80 |
| reference | hi | 111 | 36/36 | 43/111 | 28/111 | 11/22 | 37/111 | 45/83 |
| reference | hinglish | 35 | 19/19 | 21/35 | 20/35 | 3/5 | 22/35 | 15/21 |
| reference | accessibility | 7 | — | 0/7 | 0/7 | — | 0/7 | — |
| reference | action | 33 | 22/22 | 29/33 | 23/33 | 6/8 | 28/33 | 25/27 |
| reference | info | 25 | 13/13 | 11/25 | 6/25 | 3/8 | 9/25 | 0/3 |
| reference | kb | 24 | — | 7/24 | 7/24 | 1/6 | 6/24 | 0/11 |
| reference | language | 6 | 6/6 | 6/6 | 6/6 | — | 6/6 | — |
| reference | personal | 137 | 37/37 | 61/137 | 38/137 | 2/4 | 40/137 | 87/136 |
| reference | transfer | 23 | 12/12 | 4/23 | 2/23 | 13/23 | 13/23 | 0/7 |
| openai | all | 184 | 51/55 | 67/184 | 33/184 | 18/42 | 49/184 | 82/144 |
| openai | matched | 29 | 6/7 | 13/29 | 3/29 | 0/2 | 3/29 | 14/27 |
| openai | action turns | 23 | 11/13 | 9/23 | 2/23 | 10/17 | 12/23 | 6/11 |
| openai | other turns | 161 | 40/42 | 58/161 | 31/161 | 8/25 | 37/161 | 76/133 |
| openai | en | 90 | 27/27 | 36/90 | 18/90 | 10/20 | 27/90 | 40/69 |
| openai | hi | 90 | 23/27 | 30/90 | 14/90 | 8/20 | 21/90 | 40/71 |
| openai | hinglish | 4 | 1/1 | 1/4 | 1/4 | 0/2 | 1/4 | 2/4 |
| openai | action | 9 | 2/3 | 4/9 | 0/9 | 4/7 | 4/9 | 2/5 |
| openai | info | 22 | 10/10 | 8/22 | 2/22 | 1/8 | 3/22 | 0/4 |
| openai | personal | 130 | 28/30 | 52/130 | 29/130 | 2/4 | 31/130 | 80/130 |
| openai | transfer | 23 | 11/12 | 3/23 | 2/23 | 11/23 | 11/23 | 0/5 |
| aws | all | 29 | 7/7 | 10/29 | 2/29 | 0/2 | 2/29 | 14/27 |
| aws | matched | 29 | 7/7 | 10/29 | 2/29 | 0/2 | 2/29 | 14/27 |
| aws | action turns | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| aws | other turns | 28 | 6/6 | 10/28 | 2/28 | 0/1 | 2/28 | 14/26 |
| aws | en | 13 | 3/3 | 6/13 | 2/13 | — | 2/13 | 6/12 |
| aws | hi | 13 | 3/3 | 4/13 | 0/13 | — | 0/13 | 7/13 |
| aws | hinglish | 3 | 1/1 | 0/3 | 0/3 | 0/2 | 0/3 | 1/2 |
| aws | action | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| aws | info | 2 | — | 1/2 | 0/2 | — | 0/2 | 0/1 |
| aws | personal | 25 | 6/6 | 9/25 | 2/25 | — | 2/25 | 14/25 |
| aws | transfer | 1 | — | 0/1 | 0/1 | 0/1 | 0/1 | — |
| local | all | 184 | 27/55 | 55/184 | 28/184 | 11/42 | 38/184 | 74/141 |
| local | matched | 29 | 2/7 | 12/29 | 4/29 | 0/2 | 4/29 | 16/26 |
| local | action turns | 23 | 6/13 | 5/23 | 1/23 | 5/17 | 6/23 | 3/8 |
| local | other turns | 161 | 21/42 | 50/161 | 27/161 | 6/25 | 32/161 | 71/133 |
| local | en | 90 | 21/27 | 39/90 | 20/90 | 10/20 | 29/90 | 44/70 |
| local | hi | 90 | 6/27 | 15/90 | 7/90 | 1/20 | 8/90 | 28/69 |
| local | hinglish | 4 | 0/1 | 1/4 | 1/4 | 0/2 | 1/4 | 2/2 |
| local | action | 9 | 1/3 | 2/9 | 0/9 | 2/7 | 2/9 | 1/3 |
| local | info | 22 | 7/10 | 4/22 | 1/22 | 2/8 | 3/22 | 0/6 |
| local | personal | 130 | 15/30 | 47/130 | 26/130 | 1/4 | 27/130 | 73/130 |
| local | transfer | 23 | 4/12 | 2/23 | 1/23 | 6/23 | 6/23 | 0/2 |

### Slot diagnostics

| Input | Slice | Heard ending | Target | Heard cue | Polarity | Scope | Operation | Heard ₹ | Handled ₹ | Retained ₹ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 13/13 | 8/13 | 33/33 | 23/33 | 30/115 | 22/25 | 36/36 | 19/40 | 26/36 |
| reference | matched | 2/2 | 0/2 | 1/1 | 1/1 | 1/16 | 0/1 | 4/4 | 3/6 | 4/4 |
| reference | original | 8/8 | 3/8 | 19/19 | 9/19 | 8/92 | 4/7 | 26/26 | 12/30 | 16/26 |
| reference | action turns | 7/7 | 5/7 | 22/22 | 18/22 | 16/37 | 22/25 | — | — | — |
| reference | other turns | 6/6 | 3/6 | 11/11 | 5/11 | 14/78 | — | 36/36 | 19/40 | 26/36 |
| openai | all | 6/8 | 1/8 | 18/19 | 4/19 | 5/92 | 3/7 | 26/26 | 6/28 | 11/26 |
| openai | matched | 1/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 1/5 | 2/4 |
| openai | action turns | 1/2 | 0/2 | 9/9 | 4/9 | 0/21 | 3/7 | — | — | — |
| openai | other turns | 5/6 | 1/6 | 9/10 | 0/10 | 5/71 | — | 26/26 | 6/28 | 11/26 |
| aws | all | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 2/5 | 3/4 |
| aws | matched | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 2/5 | 3/4 |
| aws | action turns | — | — | 1/1 | 0/1 | 0/1 | 0/1 | — | — | — |
| aws | other turns | 2/2 | 0/2 | — | — | 0/15 | — | 4/4 | 2/5 | 3/4 |
| local | all | 2/8 | 1/8 | 15/19 | 2/19 | 2/92 | 2/7 | 12/26 | 3/27 | 3/26 |
| local | matched | 0/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 2/4 | 1/5 | 1/4 |
| local | action turns | 0/2 | 0/2 | 6/9 | 2/9 | 0/21 | 2/7 | — | — | — |
| local | other turns | 2/6 | 1/6 | 9/10 | 0/10 | 2/71 | — | 12/26 | 3/27 | 3/26 |

### Amount roles

| Input | Role | Heard | Retained | Handled | Understood |
| --- | --- | --- | --- | --- | --- |
| reference | context | 21/21 | 13/21 | 9/21 | 8/21 |
| reference | filter | 6/6 | 6/6 | 3/6 | 3/6 |
| reference | calculation_input | 9/9 | 7/9 | 7/9 | 0/9 |
| openai | context | 18/18 | 6/18 | 1/18 | 0/18 |
| openai | filter | 2/2 | 2/2 | 2/2 | 2/2 |
| openai | calculation_input | 6/6 | 3/6 | 3/6 | 0/6 |
| aws | context | 4/4 | 3/4 | 2/4 | 0/4 |
| aws | filter | — | — | — | — |
| aws | calculation_input | — | — | — | — |
| local | context | 9/18 | 1/18 | 1/18 | 0/18 |
| local | filter | 0/2 | 0/2 | 0/2 | 0/2 |
| local | calculation_input | 3/6 | 2/6 | 2/6 | 0/6 |

### Negation and correction

| Input | Label | Heard cue | Polarity | Accepted |
| --- | --- | --- | --- | --- |
| reference | cancel | 9/9 | 9/9 | 7/9 |
| reference | read_only | 6/6 | 2/6 | 4/6 |
| reference | correct | 13/13 | 11/13 | 11/13 |
| reference | exclude | 5/5 | 1/5 | 5/5 |
| openai | cancel | 4/4 | 4/4 | 2/4 |
| openai | read_only | 6/6 | 0/6 | 2/6 |
| openai | correct | 4/5 | 0/5 | 0/5 |
| openai | exclude | 4/4 | 0/4 | 4/4 |
| aws | cancel | — | — | — |
| aws | read_only | — | — | — |
| aws | correct | 1/1 | 0/1 | 0/1 |
| aws | exclude | — | — | — |
| local | cancel | 3/4 | 2/4 | 1/4 |
| local | read_only | 6/6 | 0/6 | 1/6 |
| local | correct | 4/5 | 0/5 | 0/5 |
| local | exclude | 2/4 | 0/4 | 2/4 |

### Blind KB · references only

| Language | Supported evidence | Unsupported abstention |
| --- | --- | --- |
| all | 5/18 | 1/6 |
| en | 2/6 | 0/2 |
| hi | 1/6 | 1/2 |
| hinglish | 2/6 | 0/2 |

### Multi-turn scripts · reference only

First three columns score spoken turns. Remaining fractions score whole scripts. The last column sums actual committed SIMULATED writes.

| Slice | Heard | Understood | Accepted | Policy | Reply path | State | Write count | Outcome | Complete | Writes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | 24/24 | 48/54 | 54/54 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 24/24 | 9 |
| en | 8/8 | 16/18 | 18/18 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 3 |
| hi | 8/8 | 16/18 | 18/18 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 3 |
| hinglish | 8/8 | 16/18 | 18/18 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 | 3 |
| action | 18/18 | 36/36 | 36/36 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 12/12 | 9 |
| info | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| personal | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| refusal | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| transfer | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J1 | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J2 | 3/3 | 6/6 | 6/6 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J3 | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3 |
| J4 | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J5 | — | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J6 | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0 |
| J6-after | 3/3 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3 |
| change | 9/9 | 9/9 | 9/9 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3 |

### Ten most frequent failures

Reference turns only, one count per turn per type. A turn can miss several stages. Ties sort by name. Each example shows the frozen expectation and observed value or route. Missing policy proposals count as misses even if the dialogue stopped safely.

| Failure | Count | Example | Expected → observed |
| --- | --- | --- | --- |
| Scope mismatch | 85 | TC1.02-en | {'count': '2'} → {} |
| Policy sequence mismatch | 72 | TC1.02-en | ['DENIED_UNVERIFIED'] → [] |
| Wrong request intent | 42 | TC1.06-en | maintenance → balance |
| Missing or mismatched handoff credit | 41 | TC1.02-en | balances → handoff:Accounts |
| Correct intent with incomplete request | 28 | TC2.01-en | fd_active → fd_active |
| Unaccepted clarification | 23 | TC1.08-hi | benefits → clarify:intent |
| Incorrect amount handling | 21 | TC1.03-en | None → None |
| Missing KB evidence or abstention | 18 | KB2-e | ['rates-1-1-7'] → None |
| Answer missing required intent, slots or evidence | 13 | TC1.10-hi | secondary_balance → zero_balance |
| Lost correction, exclusion or negation | 10 | TC3.10-en | read_only → None |
