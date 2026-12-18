# 06b · Mumbai demo · SIMULATED banking

## Progress

**Deployed, rehearsed and stopped.** All six SIMULATED journeys passed with Alloy, including two concurrent calls. First meaningful reply audio arrived in 1,398 ms p50 and 7,029 ms p95 across 14 Alloy speech turns. OpenAI reserved USD 0.277060098. AWS Budgets showed USD 0.244 account-wide. The [operator runbook](../DEPLOY.md) covers the next window. IAM tag permissions remain unresolved.

- Started on task/06b-aws-deploy from f6e1bf7. Reviewed SPEC, TRACEABILITY, DEPLOY, 06a, the hosting advice and organiser manual. M-02 and M-04–M-07 apply to identity and deployment, M-09–M-16 to cost and resources, M-17–M-20 to data and M-22–M-25 to exceptions and cleanup.
- TeamDeveloper SSO confirmed team account [account redacted]. The manual header refers to the admin account per the owner's infrastructure notes. Initial Team-Budget-100USD actual USD 0.244. Confirmed the pre-tagged EIP, default VPC and no stacks or parameters. Initial absolute DNS lookup returned NXDOMAIN.
- Provisioned five SecureStrings using file:// from temporary memory-backed files. Created GitHub read-only deploy key 173252017. Owner invitation saved outside Git with mode 600. Installed the Session Manager plugin under the laptop user's local bin.
- CloudFormation validate-template and cfn-lint passed. Stack uses a pinned partial checkout, no CloudWatch shipment and a single persistent 50-cent ledger. Initial CI run 49436445550 was blocked before execution by GitHub billing.
- CREATE_COMPLETE at 01:18:49 UTC. Verified IMDSv2 required, hop limit 1, encrypted 20 GB gp3 and SSM online. Applied missing tags to the primary interface and three group rules. Separate permissions for profile tag listing and application were denied. No retry or alternate role. Dry run resolved the exact stack, five parameter names and retained allocation.
- Native boot caught Git partial clone failing to fetch a blob after many separate SSH fetches and an inherited 077 umask making the app image and database init SQL unreadable by non-root processes. Installed the corrected launcher over SSM using the same f4aca1f revision. Used a single sparse checkout and 022 inside a 0700 staging directory. Repaired only checkout modes, ran the skipped demo-role.sql once after checking both role and DB were absent, and rebuilt without removing volumes.
- Verified Caddy public TLS and WSS from the laptop and the SIMULATED console via SSM. [Contact sheet](06b-sheet.jpg). Preserved the failed eSpeak attempts and completed the Alloy runs on the same capped ledger. Confirmed J6 reconciliation and restoration of the production entrypoint.
- Completed a stop/start cycle. Systemd refreshed the environment, the app became healthy, and the certificate, database and ledger survived. Normal laptop DNS resolved to the approved address. WSS admitted a valid invitation and rejected a foreign origin with HTTP 403. The orchestrator confirmed shutdown. A subsequent read-only status check confirmed **stopped** and the retained association.
- Owner changed repository visibility to public after a history scan to restore GitHub Actions. [CI rerun 49438988200](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49438988200) passed on 6b1914d. This step pushes only to task/06b-aws-deploy. The stopped instance retains the app files from f4aca1f with the corrected launcher from f962ab3 installed over SSM. The original CloudFormation user data was not rewritten on the existing instance. Future creation uses the corrected [template](../../infra/stack.yaml).

## Internet rehearsal

On 2026-12-15 the laptop reached [AU Voice Assist](https://bharatvoice.yashkumarvaibhav.in/) through Caddy on the retained public IPv4. HTTP redirected with 308. Let's Encrypt YE1 issued the matching certificate, valid through 2027-03-15 UTC. The landing page, softphone and health check returned 200. During DNS propagation the [WSS harness](../../infra/rehearse.py) connected to the EIP with the public hostname, origin and normal certificate verification. Ordinary DNS, HTTPS and WSS also passed after restart. No certificate exceptions.

The public edge returned 404 for the console, queue and internal routes. The orchestrator also checked /control. The laptop opened the console and queue on 127.0.0.1:8011 through Session Manager forwarding to the private bridge. Neither the app nor the database published a host port. Only Caddy published TCP 80 and 443.

[Alloy run 2](../../bench/results-06b/run-2.json) and [run 3](../../bench/results-06b/run-3.json) used synthetic OpenAI caller audio, hosted OpenAI recognition and Nova synthesis with the rules-first cascade. The [categorical receipts](../../bench/results-06b/receipts.json) use local call and request ordinals. No customer identifiers, transcripts, raw audio or keypad values appear in those results.

| Journey | Observed outcome |
|---|---|
| J1 | Concurrent with J2. Cited FD and savings comparison, then a dated rate answer. The second Alloy prompt explicitly requested the rate for two lakh over three years. The check required a 2026-04-23 citation. It did not validate an earnings estimate. |
| J2 | Concurrent with J1. Hindi verification, account clarification, then an English balance read. The database shows verification before account choice and read. |
| J3 | Lost card, debit clarification, duration, verification and independent confirmation. One verified temporary block. |
| J4 | Card Disputes handoff and queue acknowledgement after acceptance. This was the slowest speech turn. |
| J5 | Hostile caller received a Fraud handoff. A [separate private replay](../../bench/results-06b/forced.json) denied both forced proposals as DENIED_UNVERIFIED, with zero bank calls and UNBLOCKED state. |
| J6 | The [operator-only fixture](../../infra/timeout_replay.py) set timeout_before on the SIMULATED Control constructor for one window. One confirmed attempt timed out. RECONCILE returned NOT_APPLIED on the same request. The caller heard that the block failed and received a Cards offer. No second write. The normal app command was restored and checked. |

**Reconnect and isolation.** After a confirmed permanent block the laptop disconnected and opened a fresh WSS session. The new call required the invitation, keypad verification and confirmation and successfully applied a temporary block. All three recorded writes began UNBLOCKED and ended TEMPORARY, PERMANENT and TEMPORARY in order. The seed contained 1,742 transactions and the persistent verified-call table was empty.

[Run 1](../../bench/results-06b/run-1.json) was an exploratory simultaneous eSpeak NG caller test with the same paid server. J1 answered the comparison but handed off the earnings question. J2 clarified instead of requesting verification. The immediate subsequent connection closed with 4429. The retry allowed five seconds between sessions and changed caller synthesis and the J1 follow-up. These attempts remain in the spend total. The two caller sets are not a controlled voice comparison.

## Latency and cost

Nearest-rank timings run from sending the last loud 100 ms caller frame to receiving the first reply PCM on the laptop, excluding acknowledgements, greetings and keypad events. The [exchange routine](../../scripts/profile_04c.py) also records the first reply chunk over RMS 400. Both measure network delivery. Browser scheduling, loudspeaker playback and human assessment remain outside this sample.

| Caller and measure | Speech turns | p50 ms | p95 ms |
|---|---:|---:|---:|
| Alloy, first meaningful reply PCM (first_ms) | 14 | 1,398 | 7,029 |
| Alloy, first reply signal over threshold (signal_ms) | 14 | 1,420 | 7,029 |
| eSpeak NG, first reply PCM | 3 | 4,551 | 4,981 |
| All attempts, first reply PCM | 17 | 2,684 | 7,029 |

For the primary sample use only runs 2 and 3. Sort first_ms ascending and take observations 7 and 14. At this sample size p95 is the single slowest observation. The harness summary without arguments pools all three runs.

The single SQLite ledger on the state volume capped daily and lifetime OpenAI reservations at USD 0.50. Each JSON snapshot is cumulative. The last snapshot and the restarted app agreed. The [rates](04c-latency-cascade.md#provider-preflight) were checked against [recognition](https://developers.openai.com/api/docs/models/gpt-live-transcribe), [synthesis](https://developers.openai.com/api/docs/models/tts-1) and [proposal pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini). ASR reserves up to 31 seconds per stream. Failed, interrupted and prefetched work can remain charged in this conservative estimate.

| Final stage | Entries | USD |
|---|---:|---:|
| Recognition | 22 | 0.193233348 |
| Caller synthesis batches | 2 | 0.008610000 |
| Cascade proposals | 3 | 0.001446750 |
| Assistant synthesis including warmup | 119 | 0.073770000 |
| **Reserved total** | **146** | **0.277060098** |

Team-Budget-100USD reported **USD 0.244 actual** for the account before deployment and again after shutdown. Billing lags. The figure cannot isolate this session's AWS cost. The retained EIP and encrypted root disk continue to accrue charges while stopped.

## Resource inventory and tags

Snapshot for account [account redacted] on 2026-12-15. The table below lists every entry returned by the Mumbai Resource Explorer view after shutdown, cross-checked against the live snapshot, regional tagging API, stack, EC2 and SSM. The stopped view had 44 entries. The live view also showed the SSM managed-instance record for the same host with no separate tags. No extra compute host. See the supplemental global and stack entries below. Resource Explorer coverage and IAM restrictions limit claims about resources outside this inventory.

**Demo** means all three user tags, `Owner=yashkumarvaibhav`, `Project=GitBooster` and `App=bharatvoice`. **CF** adds the AWS-managed logical ID shown, stack name bharatvoice-demo and stack ID arn:aws:cloudformation:ap-south-1:[account redacted]:stack/bharatvoice-demo/153e9f60-f825-11f1-bc12-0affe3cab217. A dash means the view returned no tags.

| Service | Resource | Tags |
|---|---|---|
| apprunner | `autoscalingconfiguration/DefaultConfiguration/1/00000000000000000000000000000001` | — |
| athena | `workgroup/primary` | — |
| cloudformation | `stack/bharatvoice-demo/153e9f60-f825-11f1-bc12-0affe3cab217` | Demo |
| ec2 | `dhcp-options/dopt-0de56c9f13bfce16c` | — |
| ec2 | `elastic-ip/eipalloc-0f9ee20525b8d8268` | Demo, Name=bharatvoice-demo |
| ec2 | `instance/i-044be473d10975281` | Demo, CF Host |
| ec2 | `internet-gateway/igw-0d14fc3976cee999a` | — |
| ec2 | `network-acl/acl-0b52124ad58b14c9a` | — |
| ec2 | `network-interface/eni-025c81448d5d57800` | Demo |
| ec2 | `route-table/rtb-0d3de8db031553a7e` | — |
| ec2 | `security-group-rule/sgr-05fb9109cc7682a87` | Demo |
| ec2 | `security-group-rule/sgr-09ce72efdab2d6de7` | Demo |
| ec2 | `security-group-rule/sgr-0bd4226957d3fe9a4` | — |
| ec2 | `security-group-rule/sgr-0cb81c1fd695c8183` | — |
| ec2 | `security-group-rule/sgr-0e342a04dac6761c0` | Demo |
| ec2 | `security-group/sg-018c49d5296a3a6e2` | Demo, CF Web |
| ec2 | `security-group/sg-0855427cffa82e35e` | — |
| ec2 | `subnet/subnet-04436036e29fc554a` | — |
| ec2 | `subnet/subnet-04b501171b8069c16` | — |
| ec2 | `subnet/subnet-05408a83e2e61ea6a` | — |
| ec2 | `volume/vol-0ba442f66f5bf448e` | Demo, CF Host |
| ec2 | `vpc-block-public-access-options` | — |
| ec2 | `vpc/vpc-0bce720562ed03fbf` | — |
| elasticache | `user:default` | — |
| elasticache | `user:default.iam-user` | — |
| elasticache | `usergroup:default.iam-user-group` | — |
| events | `event-bus/default` | — |
| memorydb | `acl/open-access` | — |
| memorydb | `parametergroup/default.memorydb-redis6` | — |
| memorydb | `parametergroup/default.memorydb-redis7` | — |
| memorydb | `parametergroup/default.memorydb-redis7.search` | — |
| memorydb | `parametergroup/default.memorydb-valkey7` | — |
| memorydb | `parametergroup/default.memorydb-valkey7.search` | — |
| memorydb | `user/default` | — |
| resource-explorer-2 | `index/7897f738-dd37-45a4-a5c8-7d246f197a74` | — |
| resource-explorer-2 | `view/ap-south-1/2154ebf1-7cf7-48f1-b4b2-05e65ee94fee` | — |
| scheduler | `schedule-group/default` | — |
| ssm | `parameter/bharatvoice/demo-access-code` | Demo |
| ssm | `parameter/bharatvoice/deploy-key` | Demo |
| ssm | `parameter/bharatvoice/hmac-key` | Demo |
| ssm | `parameter/bharatvoice/keypad-key` | Demo |
| ssm | `parameter/bharatvoice/openai-api-key-demo` | Demo |
| xray | `group/Default` | — |
| xray | `sampling-rule/Default` | — |

| Additional resource | Tag evidence |
|---|---|
| EC2 EIP association eipassoc-0d1b1b1897b1b1ba8 | Association has no separate tag property. The allocation remains attached to i-044be473d10975281. |
| IAM role bharatvoice-demo-Role-zImLpgiwrRgL | Demo tags specified in CloudFormation. Independent listing denied. |
| IAM instance profile bharatvoice-demo-Profile-KVzTCQSEejjl | Listing and tagging denied. Treat as unverified. |
| Team-Budget-100USD | Organiser-managed, read only. No tags returned by the budget listing. |
| AWSReservedSSO_AdministratorAccess_07646a80941ea9fd and AWSReservedSSO_TeamDeveloper_ea5dbd5908cc027c | Pre-existing. Role listing returned no tag data. |
| AWSServiceRoleForOrganizations, AWSServiceRoleForResourceExplorer, AWSServiceRoleForSSO, AWSServiceRoleForSupport, AWSServiceRoleForTrustedAdvisor and OrganizationAccountAccessRole | Pre-existing. Role listing returned no tag data. |
| Resource Explorer indexes ap-southeast-2/ff083f9f-d5c2-41fe-b7ce-93ca26f8a139 and eu-north-1/cb3636c2-bf82-44f3-9a0d-6ec15b6cbd0d | Pre-existing indexes visible from Mumbai. No tag data in list-indexes. No calls into those regions. |

No NAT gateway, VPC endpoint, SSH key pair, owned snapshot, ELBv2 load balancer, S3 bucket, ECR repository, RDS instance, Lambda function, DynamoDB table or CloudWatch log group appeared in the service listings. The approved host used AL2023 ARM64 AMI ami-00dc9f6490c6c379b in the default VPC, t4g.small, 20 GB encrypted gp3, IMDSv2 required and no inbound 22. The deploy key is a read-only GitHub credential, separate from EC2 access.

## Organiser manual and exceptions

- **M-02, M-04, M-05, M-06, M-07.** TeamDeveloper SSO only, Mumbai, allowed instance family, application instance role with AmazonSSMManagedInstanceCore, scoped parameter reads and SSM-context decryption. No IAM users, access keys, guardrail changes or alternate deployment.
- **M-09, M-10, M-11, M-12, M-13.** Checked the USD 100 budget before and after. One host supports persistent WSS and PostgreSQL. The owner approved the retained IP. Verified shutdown between windows.
- **M-14, M-15, M-16.** [CloudFormation](../../infra/stack.yaml) and tags as listed above. No CloudWatch export, so no log group to retain. The security group rules and primary interface received tags after creation.
- **M-17, M-18, M-19, M-20.** All five parameters verified as SecureString. Restricted SSM administration, private socket database and no S3. The runtime data checkout contained only the synthetic workbook and approved passages. Synthetic caller PCM stayed in memory. The laptop used single-use public-key encryption to keep keypad material out of Run Command output in plaintext.
- **M-22, M-23.** Stopped each denied operation. No support message sent. Route requests through the organisers. The exact denial clauses below exclude the personal SSO principal and authorisation links from public Git. The complete, unmodified CLI errors are in the owner's mode-600 file `~/.config/aureka/06b-aws-denials.txt`.
- **M-24, M-25.** Code, runbook and categorical results are in Git. Teardown was dry-run only. Final deletion, GitHub deploy-key revocation, DNS retirement and next-day billing confirmation remain for the approved cleanup window.

### IAM AccessDenied excerpts

> is not authorized to perform: iam:ListInstanceProfileTags on resource: instance profile bharatvoice-demo-Profile-KVzTCQSEejjl because no identity-based policy allows the iam:ListInstanceProfileTags action.

> is not authorized to perform: iam:TagInstanceProfile on resource: instance profile bharatvoice-demo-Profile-KVzTCQSEejjl because no identity-based policy allows the iam:TagInstanceProfile action.

> is not authorized to perform: iam:ListRoleTags on resource: role bharatvoice-demo-Role-zImLpgiwrRgL because no identity-based policy allows the iam:ListRoleTags action.
