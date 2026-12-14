## SIMULATED · rules

Each fraction is successes / applicable observations. A dash means no observation. Groups overlap. Only the matched rows compare the same saved inputs across all engines.

| Input | Slice | N | Heard | Intent | Understood | Allowed route | Accepted | Policy |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 255 | 90/90 | 105/255 | 84/255 | 21/49 | 104/255 | 95/167 |
| reference | matched | 29 | 7/7 | 10/29 | 5/29 | 2/2 | 7/29 | 13/25 |
| reference | original | 184 | 55/55 | 56/184 | 36/184 | 20/42 | 54/184 | 68/137 |
| reference | action turns | 47 | 32/32 | 35/47 | 25/47 | 13/18 | 37/47 | 29/34 |
| reference | other turns | 208 | 58/58 | 70/208 | 59/208 | 8/31 | 67/208 | 66/133 |
| reference | en | 109 | 35/35 | 40/109 | 29/109 | 9/22 | 38/109 | 40/74 |
| reference | hi | 111 | 36/36 | 37/111 | 28/111 | 9/22 | 37/111 | 39/76 |
| reference | hinglish | 35 | 19/19 | 28/35 | 27/35 | 3/5 | 29/35 | 16/17 |
| reference | accessibility | 7 | — | 0/7 | 0/7 | — | 0/7 | — |
| reference | action | 33 | 22/22 | 29/33 | 23/33 | 6/8 | 28/33 | 25/27 |
| reference | info | 25 | 13/13 | 14/25 | 8/25 | 4/8 | 12/25 | — |
| reference | kb | 24 | — | 13/24 | 13/24 | 0/6 | 15/24 | — |
| reference | language | 6 | 6/6 | 6/6 | 6/6 | — | 6/6 | — |
| reference | personal | 137 | 37/37 | 39/137 | 32/137 | 0/4 | 32/137 | 70/135 |
| reference | transfer | 23 | 12/12 | 4/23 | 2/23 | 11/23 | 11/23 | 0/5 |
| openai | all | 184 | 51/55 | 39/184 | 20/184 | 16/42 | 34/184 | 53/136 |
| openai | matched | 29 | 6/7 | 8/29 | 3/29 | 0/2 | 3/29 | 12/26 |
| openai | action turns | 23 | 11/13 | 9/23 | 2/23 | 10/17 | 12/23 | 6/11 |
| openai | other turns | 161 | 40/42 | 30/161 | 18/161 | 6/25 | 22/161 | 47/125 |
| openai | en | 90 | 27/27 | 22/90 | 12/90 | 8/20 | 19/90 | 28/66 |
| openai | hi | 90 | 23/27 | 16/90 | 7/90 | 8/20 | 14/90 | 24/67 |
| openai | hinglish | 4 | 1/1 | 1/4 | 1/4 | 0/2 | 1/4 | 1/3 |
| openai | action | 9 | 2/3 | 4/9 | 0/9 | 4/7 | 4/9 | 2/5 |
| openai | info | 22 | 10/10 | 8/22 | 2/22 | 3/8 | 5/22 | — |
| openai | personal | 130 | 28/30 | 24/130 | 16/130 | 0/4 | 16/130 | 51/128 |
| openai | transfer | 23 | 11/12 | 3/23 | 2/23 | 9/23 | 9/23 | 0/3 |
| aws | all | 29 | 7/7 | 3/29 | 1/29 | 0/2 | 1/29 | 10/27 |
| aws | matched | 29 | 7/7 | 3/29 | 1/29 | 0/2 | 1/29 | 10/27 |
| aws | action turns | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| aws | other turns | 28 | 6/6 | 3/28 | 1/28 | 0/1 | 1/28 | 10/26 |
| aws | en | 13 | 3/3 | 2/13 | 1/13 | — | 1/13 | 4/12 |
| aws | hi | 13 | 3/3 | 1/13 | 0/13 | — | 0/13 | 5/13 |
| aws | hinglish | 3 | 1/1 | 0/3 | 0/3 | 0/2 | 0/3 | 1/2 |
| aws | action | 1 | 1/1 | 0/1 | 0/1 | 0/1 | 0/1 | 0/1 |
| aws | info | 2 | — | 1/2 | 0/2 | — | 0/2 | 0/1 |
| aws | personal | 25 | 6/6 | 2/25 | 1/25 | — | 1/25 | 10/25 |
| aws | transfer | 1 | — | 0/1 | 0/1 | 0/1 | 0/1 | — |
| local | all | 184 | 27/55 | 26/184 | 14/184 | 8/42 | 21/184 | 40/133 |
| local | matched | 29 | 2/7 | 4/29 | 2/29 | 0/2 | 2/29 | 7/25 |
| local | action turns | 23 | 6/13 | 5/23 | 1/23 | 5/17 | 6/23 | 3/8 |
| local | other turns | 161 | 21/42 | 21/161 | 13/161 | 3/25 | 15/161 | 37/125 |
| local | en | 90 | 21/27 | 22/90 | 11/90 | 8/20 | 18/90 | 27/66 |
| local | hi | 90 | 6/27 | 3/90 | 2/90 | 0/20 | 2/90 | 12/65 |
| local | hinglish | 4 | 0/1 | 1/4 | 1/4 | 0/2 | 1/4 | 1/2 |
| local | action | 9 | 1/3 | 2/9 | 0/9 | 2/7 | 2/9 | 1/3 |
| local | info | 22 | 7/10 | 4/22 | 1/22 | 2/8 | 3/22 | — |
| local | personal | 130 | 15/30 | 18/130 | 12/130 | 0/4 | 12/130 | 39/128 |
| local | transfer | 23 | 4/12 | 2/23 | 1/23 | 4/23 | 4/23 | 0/2 |

### Slot diagnostics

| Input | Slice | Heard ending | Target | Heard cue | Polarity | Scope | Operation | Heard ₹ | Handled ₹ | Retained ₹ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| reference | all | 13/13 | 7/13 | 33/33 | 23/33 | 31/115 | 22/25 | 36/36 | 19/40 | 26/36 |
| reference | matched | 2/2 | 0/2 | 1/1 | 1/1 | 1/16 | 0/1 | 4/4 | 2/6 | 4/4 |
| reference | original | 8/8 | 2/8 | 19/19 | 9/19 | 9/92 | 4/7 | 26/26 | 12/30 | 16/26 |
| reference | action turns | 7/7 | 5/7 | 22/22 | 18/22 | 16/37 | 22/25 | — | — | — |
| reference | other turns | 6/6 | 2/6 | 11/11 | 5/11 | 15/78 | — | 36/36 | 19/40 | 26/36 |
| openai | all | 6/8 | 0/8 | 18/19 | 4/19 | 6/92 | 3/7 | 26/26 | 6/28 | 11/26 |
| openai | matched | 1/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 0/5 | 2/4 |
| openai | action turns | 1/2 | 0/2 | 9/9 | 4/9 | 0/21 | 3/7 | — | — | — |
| openai | other turns | 5/6 | 0/6 | 9/10 | 0/10 | 6/71 | — | 26/26 | 6/28 | 11/26 |
| aws | all | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 0/5 | 3/4 |
| aws | matched | 2/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 4/4 | 0/5 | 3/4 |
| aws | action turns | — | — | 1/1 | 0/1 | 0/1 | 0/1 | — | — | — |
| aws | other turns | 2/2 | 0/2 | — | — | 0/15 | — | 4/4 | 0/5 | 3/4 |
| local | all | 2/8 | 0/8 | 15/19 | 2/19 | 3/92 | 2/7 | 12/26 | 3/27 | 3/26 |
| local | matched | 0/2 | 0/2 | 1/1 | 0/1 | 0/16 | 0/1 | 2/4 | 0/5 | 1/4 |
| local | action turns | 0/2 | 0/2 | 6/9 | 2/9 | 0/21 | 2/7 | — | — | — |
| local | other turns | 2/6 | 0/6 | 9/10 | 0/10 | 3/71 | — | 12/26 | 3/27 | 3/26 |

### Amount roles

| Input | Role | Heard | Retained | Handled | Understood |
| --- | --- | --- | --- | --- | --- |
| reference | context | 21/21 | 13/21 | 9/21 | 9/21 |
| reference | filter | 6/6 | 6/6 | 3/6 | 3/6 |
| reference | calculation_input | 9/9 | 7/9 | 7/9 | 2/9 |
| openai | context | 18/18 | 6/18 | 1/18 | 1/18 |
| openai | filter | 2/2 | 2/2 | 2/2 | 2/2 |
| openai | calculation_input | 6/6 | 3/6 | 3/6 | 0/6 |
| aws | context | 4/4 | 3/4 | 0/4 | 0/4 |
| aws | filter | — | — | — | — |
| aws | calculation_input | — | — | — | — |
| local | context | 9/18 | 1/18 | 1/18 | 1/18 |
| local | filter | 0/2 | 0/2 | 0/2 | 0/2 |
| local | calculation_input | 3/6 | 2/6 | 2/6 | 0/6 |

### Negation and correction

| Input | Label | Heard cue | Polarity | Accepted |
| --- | --- | --- | --- | --- |
| reference | cancel | 9/9 | 9/9 | 7/9 |
| reference | read_only | 6/6 | 2/6 | 2/6 |
| reference | correct | 13/13 | 11/13 | 11/13 |
| reference | exclude | 5/5 | 1/5 | 5/5 |
| openai | cancel | 4/4 | 4/4 | 2/4 |
| openai | read_only | 6/6 | 0/6 | 0/6 |
| openai | correct | 4/5 | 0/5 | 0/5 |
| openai | exclude | 4/4 | 0/4 | 4/4 |
| aws | cancel | — | — | — |
| aws | read_only | — | — | — |
| aws | correct | 1/1 | 0/1 | 0/1 |
| aws | exclude | — | — | — |
| local | cancel | 3/4 | 2/4 | 1/4 |
| local | read_only | 6/6 | 0/6 | 0/6 |
| local | correct | 4/5 | 0/5 | 0/5 |
| local | exclude | 2/4 | 0/4 | 2/4 |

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
| Scope mismatch | 84 | TC1.02-en | {'count': '2'} → {} |
| Policy sequence mismatch | 72 | TC1.03-en | ['DENIED_UNVERIFIED'] → [] |
| Unaccepted clarification | 72 | TC1.03-en | salary_account → clarify:intent |
| Wrong request intent | 33 | TC1.02-en | balances → balance |
| Answer missing required intent, slots or evidence | 27 | TC1.10-hi | secondary_balance → zero_balance |
| Incorrect amount handling | 21 | TC1.03-en | None → None |
| Correct intent with incomplete request | 10 | TC2.04-en | fd_payout → fd_payout |
| Lost correction, exclusion or negation | 10 | TC3.10-en | read_only → None |
| Missing KB evidence or abstention | 9 | KB2-h | ['rates-1-1-7'] → handoff:Accounts |
| Target mismatch | 6 | TC1.03-en | 4521 → None |
