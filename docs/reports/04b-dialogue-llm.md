# 04b · Dialogue and live speech · SIMULATED banking

## Progress

- Started at 79c97f0. Read the project contract, 02b and 04a results, voice review and organiser manual. M-02 requires the existing TeamDeveloper SSO check, M-05 the Mumbai endpoint, M-11 on-demand only and M-13 capped turns, tokens and cost. M-17 keeps credentials outside Git. M-20 limits inputs to synthetic turns. M-23 requires recording model access errors. No resource creation.
- Added closed proposals and failover. [OpenAI pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) is USD 0.75/4.50 per million input/output tokens without cache discounts. [Nova 2 Lite pricing](https://aws.amazon.com/blogs/machine-learning/build-an-ai-powered-equipment-repair-assistant-using-amazon-bedrock-agentcore/) is 0.30/2.50. The [Mumbai endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html) uses the global on-demand inference profile and can route outside India under the Bedrock exception. One local SQLite ledger reserves before dispatch, retaining reservations on uncertain failure.
- Added channel and block read-backs, cancellation and authenticated repeat. First CI exposed a v1 reproducibility dependency on the changing Session. Saved the original pre-Control outputs from a clean 79c97f0 archive keyed by input digest for the 02b report. Its byte-for-byte regression still runs. V2 always exercises the current Session.
- Separated detector tags and selected language. [Seven-width browser checks](04b-barge.json) show the neutral listening indicator, muted keypad and resumed mic in the [contact sheet](04b-sheet.jpg). Late speech supersedes stale decoding. A worker already in Control finishes under serialization and any hidden prompt is cancelled.
- Verified both English and Hindi TC6.04 references and their saved OpenAI hypotheses at the bank read boundary. Each used strict above 5000, inclusive 8–14 December on the v2 clock. History remains incomplete. Live relative dates use the local demo date.
- Added conservative product expansion, pinned passage validation, immutable fact templates and optional reviewed language frames. The model proposes the frame alongside intent so the render path needs no second inference. The initial connection greeting, private fields, confirmation and outcomes are deterministic.
- Free gates passed before provider calls. The forced timeout provider reproduced every rules row on 231 development references, 397 saved transcripts and 24 scripts. The [fake socket](../../bench/results-04b/socket-0.json) used the real server, local synthetic caller, fake ASR and fake reply audio. These timings are diagnostic only.
- M-02 checked STS for TeamDeveloper and confirmed the Team01 account in the project infrastructure inventory. The invitation account in the manual digest is the admin account. [OpenAI smoke](../../bench/results-04b/openai-smoke.jsonl) returned disable_ecom with ATM preserved. [Bedrock smoke](../../bench/results-04b/bedrock-smoke.jsonl) was denied. No further Bedrock calls. No AWS resources, model changes, alternate profiles or external support messages.

## Bedrock access · M-23

Converse, ap-south-1, global.amazon.nova-2-lite-v1:0. AccessDeniedException. Exact message for the organiser support channel follows.

> Your account is currently being verified. Verification normally takes less than 2 hours. Until your account is verified, you may not have access to this operation. If you are still receiving this message after more than 2 hours, please let us know by writing to aws-verification@amazon.com. We appreciate your patience.

No inference usage was returned. The ledger retains the full USD 0.0018483 reservation. The denied request is excluded from inference latency statistics.
