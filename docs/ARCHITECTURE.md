# D4 · How AU Voice Assist handles a call

This describes the 10a branch with the public answer path frozen at `094243f` and the 11a–11c journeys. Banking, verification and queues are SIMULATED. The [browser](../web/) streams microphone audio over WSS to [FastAPI](../app/live.py). [LocalCall](../control/local.py) owns a call’s state, including its language, active question, verification proof and pending confirmation.

## Call flow

```mermaid
flowchart TD
    Phone["Browser softphone"] -->|PCM| ASR["Gnani Prisma STT · OpenAI fallback"]
    ASR --> Filter["Recognition and privacy checks"]
    Filter --> State["Call state machine and control layer"]
    Phone -->|Silent keypad| Verify["Verifier or bound confirmation"]
    Verify --> State
    State -->|Filtered request| Plan["Planner and writer · Luna with Ember fallback"]
    Evidence["Hybrid KB retrieval"] --> Plan
    Plan -->|Tariff query| Rows["Structured tariff executor"]
    Rows --> Check["Code checks evidence and scope"]
    Plan -->|Public claims| Check
    Plan -->|Typed operation| Policy["Control policy"]
    State -->|Direct operation| Policy
    Policy --> Bank["SIMULATED bank"]
    Bank -->|Verified result via control| Render["Reviewed templates and checked speech"]
    State --> Queue["SIMULATED team queue"]
    Queue -->|Receipt or pending| Render
    Check --> Render
    Render -->|Public| TTS["Gnani Timbre TTS · OpenAI fallback"]
    Render -->|Protected read| Local["Local eSpeak NG"]
    TTS --> Phone
    Local --> Phone
```

[Speech routing](../voice/routing.py) uses Gnani for English, Hindi, Hinglish, Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil and Telugu. Prisma uses automatic detection. Its language code distinguishes Marathi from Hindi. Timbre v3 speaks regional replies. An explicit switch changes the session. Speech onset interrupts playback and invalidates stale output. Unusable recognition triggers a repeat prompt before planning. Repeated failure offers human help. Speech providers can receive unsolicited audio before transcript filtering. The app keeps no audio or transcript archive.

For the eight additions, the [regional adapter](../dialogue/indic/adapter.py) recognises common requests locally. Luna translates other filtered requests to English for the existing planner, checks and control path. Fixed regional templates render recommendations and protected results locally. For other cited answers, Luna translates the checked public reply. Code compares the ordered figures and checks the citations again. Translation may still change meaning. Early English speech is suppressed. See [10a evidence and limitations](reports/10a-languages.md).

## Verification and authority

- The invitation admits a demo call. Personal reads need separate [keypad verification](../control/verifier.py). Microphone forwarding pauses during keypad entry. Three failed attempts trigger a 15-minute lockout. A signed proof is scoped to call and customer for ten minutes.
- The dialogue model receives filtered language, public context and evidence. It never receives keypad digits, proofs, bank records or balances from control. It has no bank tool or signing authority. Fixed handlers can serve direct requests without inference.
- [Policy](../control/policy.py) checks the operation, proof, ownership and allowed fields. Multiple matches prompt selection by masked label. Before a debit block or channel change, the caller hears the action and consequence. A separate single-use confirmation binds the request, call, customer, action and card for 60 seconds. A changed request invalidates it.
- On timeout, control checks the original request’s status. Only a verified result permits success wording. An unresolved outcome stays pending. Hang-up discards proof and pending state. These are application boundaries within the demo process. See the [control contract](CONTROL-LAYER.md).

## Retrieval and answers

```mermaid
flowchart TD
    Q["Filtered clauses, conditions and recent public context"] --> L["Local lexical retrieval"]
    Q --> P["PostgreSQL full text · ts_rank_cd"]
    Q --> T["Tariff candidates"]
    L --> F["Feedback from leading hits"]
    T --> F
    P --> F
    F --> V["pgvector cosine search"]
    P --> R["Reciprocal rank fusion"]
    V --> R
    R --> I["Interleave per clause"]
    L --> I
    T --> I
    I --> B["Small to big · distinct sections within 12,500 bytes"]
    B --> W["Structured plan and answer draft"]
    W -->|Typed tariff fields| X["Tariff executor"]
    Table["data/kb/rate_table.json"] --> X
    W --> C["Validate cited passages and claims"]
    X --> C
    C --> A["Answer, clarify or offer a team"]
```

1. The [indexer](../scripts/index_kb.py) stores versioned passages and 512-dimensional OpenAI embeddings in PostgreSQL. The [compact search](../kb/compact.py) checks the index against the approved KB. For each clause it uses local hits or tariff seeds plus leading full-text hits to average stored vectors. This feedback avoids a fresh embedding API call per question.
2. [Fusion](../kb/postgres.py) sums `1/(60+rank)` for each passage in the vector and full-text lists, starting at rank 1. Local lexical and tariff candidates enter separately. The packer expands small hits into related sections, skips duplicates and counts UTF-8 headings, labels and bodies against the 12.5 KB evidence budget.
3. The [planner and writer](../dialogue/probe.py) can return several typed parts in one structured response. [Luna](../dialogue/cache_writer.py) runs first. Ember can take over on failure or race a slow primary. Only the main path publishes. The [executor](../dialogue/query_executor.py) resolves supported conditions and comparisons against [tariff rows](../data/kb/rate_table.json).
4. Code checks passage IDs, quoted support, numbers, applicability and coverage. Reviewed renderers handle structured values and bank results. Public citations carry source, section or page and effective date where available. Missing scope or evidence can trigger clarification, refusal or transfer. These checks cannot guarantee semantic correctness.

## Teams and audit

[Routing](../dialogue/teams.py) recognises Accounts & Deposits, Cards, Disputes, Fraud, Loans, Payments, Investments & Insurance and General. [Handoff](../control/queue.py) carries categorical context, language and verification status. An offer, a delivery attempt and an acknowledged receipt are separate events. A failed delivery can be retried.

The private console reconstructs append-only events by call ID and event order, including authorisation decisions, bank results, KB version and queue receipts. [D6](reports/d6-audit-trail.md) demonstrates what survives redaction.

## Deployment and limits

On one EC2 host in Mumbai (`ap-south-1`), Caddy terminates HTTPS/WSS. Docker runs the app and PostgreSQL 16 with pgvector over a private Unix socket. The operator reaches the console via SSM. SecureString parameters supply runtime secrets. Encrypted storage preserves state across stops.

Default admission limits are two concurrent calls, 300 seconds and 24 counted turns per call. The [USD ledger](../dialogue/budget.py) reserves costs before requests against UTC daily and lifetime caps, both zero by default. Gnani has a separate 500-credit ceiling. Hosting charges are separate. See [deployment and restart instructions](DEPLOY.md).
