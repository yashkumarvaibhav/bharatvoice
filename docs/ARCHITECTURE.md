# D4 · How AU Voice Assist handles a call

The application adds [bank record sessions and counted history reads](reports/13c-admin-history.md) to the recorded build `c96eaea`. The recorded build includes [simulated SMS](reports/13a-otp.md), [read-only judge access](reports/13b-wording-admin.md), [12a language selection](reports/12a-hinglish.md), [12b speech changes](reports/12b-voices.md) and [12d SIMULATED caller and bank controls](reports/12d-caller.md). Banking, verification and queues are SIMULATED. The [browser](../web/) streams microphone audio over WSS to [FastAPI](../app/live.py). [LocalCall](../control/local.py) owns a call’s state, including its language, active question, verification proof and pending confirmation.

## Call flow

```mermaid
flowchart TD
    Phone["Browser softphone"] -->|PCM| ASR["Gnani Prisma STT · OpenAI fallback"]
    ASR --> Filter["Recognition, privacy and language selection"]
    Filter --> State["Call state, preferences and regional adapter"]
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
    Bank -->|Verified result via control| Render["Local templates or checked public translation"]
    State --> Queue["SIMULATED team queue"]
    Queue -->|Receipt or pending| Render
    Check --> Render
    Render -->|Public| TTS["Gnani Timbre TTS · OpenAI fallback"]
    Render -->|Protected read| Local["Offline Piper · local eSpeak NG fallback"]
    Wait["Fixed public waiting phrases"] --> Clips["Cached Gnani clips"]
    Clips --> Phone
    TTS --> Phone
    Local --> Phone
```

## Language selection and speech

The [language registry](../app/languages.py) defines 11 call modes. English, Hindi and Hinglish use the original dialogue path. On the first nonempty turn, the service can select a regional language from the script and recognition result. Marathi shares Devanagari with Hindi, so automatic selection requires both an `mr` tag and Marathi words. An explicit request can switch languages later in the call.

[Speech routing](../voice/routing.py) uses Gnani for English, Hindi, Hinglish, Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil and Telugu. Prisma uses automatic detection. Timbre v3 speaks regional replies. Speech onset interrupts playback and invalidates stale output. Unusable recognition triggers a repeat prompt before planning. Repeated failure offers human help. Speech providers can receive unsolicited audio before transcript filtering. The app keeps no call audio or transcript archive.

**Waiting phrases.** At startup, one background task prepares the [reviewed phrases](../voice/waiting.py) with up to three concurrent Gnani requests. English, Hindi and the regional modes use Shruthi on Timbre v3.0. Hinglish uses Poorvi on v2.5. The cache key includes model, voice, language, provider locale, exact text and PCM format. Only complete public clips enter memory and the persistent waiting directory. A missing clip means silence, including during warmup. A failed cue never goes to OpenAI or eSpeak NG.

**Playback.** The [stream](../app/live.py) cancels waiting timers and blocks subsequent cues on the first reply audio, including streamed claims. Only a new speech turn enables waiting again. The [browser](../web/live.js) stops and disconnects playing and queued sources, resets its playback clock and drops late cues. It keeps already checked claims playing when the final view follows. Barge-in flushes audio locally without waiting for a round trip.

**Protected speech.** Control flags private reads, masked choices, confirmations, action results and mixed replies containing protected results. They bypass remote synthesis, public audio caches, speculative openings and sentence prefetch. The [local synthesiser](../voice/private.py) passes text on stdin to a fresh offline Piper process per read. While the verification prompt plays, a call can start one local child with empty stdin. Only a matching language and speed may consume that process once. It expires after 15 seconds and is discarded on cancellation or disconnect. It streams mono PCM16 from 22,050 Hz to 16,000 Hz and kills unfinished work on cancellation. English uses LJ Speech. Hindi and Hinglish use Priyamvada with local Devanagari pronunciations for Roman template words and month names. Masked endings are spoken digit by digit. Monetary quantities stay whole. The system eSpeak NG library handles the other eight languages and failures before Piper emits audio. A partial amount is never repeated by a fallback voice. No protected speech is written to disk by the app.

For the eight additions, the [regional adapter](../dialogue/indic/adapter.py) recognises common requests locally. Luna translates other filtered requests to English for the existing planner, checks and control path. The [regional catalogue](../dialogue/indic/catalogue.py) supplies fixed wording for recommendations. Local templates render protected results without sending bank data to a translator. For other cited answers, Luna translates the checked public reply. Code compares the ordered figures and checks the citations again. Translation may still change meaning. Early English speech is suppressed. See [10a evidence and limitations](reports/10a-languages.md).

### Accessibility on request

[Call preferences](../dialogue/accessibility.py) let callers request slower speech and simpler answers independently in all 11 languages. Each setting lasts until reset or hang-up. The audit records the flags without caller text. Slow mode adjusts synthesis speed, including a Piper length scale of 1.25 for protected speech, and skips normal-speed clips, cached audio and speculative openings. Simple mode guides the public writer, its backup and regional translation. Fixed templates, evidence requirements and confirmation rules stay unchanged. After the [10b mismatch](reports/10b-accessibility.md), public Gnani Hinglish uses [Sonic](../voice/tempo.py) at 0.85 on normal PCM when available. Without Sonic the previous provider setting remains. A [speech hint](reports/12-speech.md) spells the Hinglish word “mahine” as “महीने” for synthesis only.

## Verification and authority

The simulated SMS challenge expires after five minutes and binds to a call and a customer. The same browser displays and accepts the challenge. This demonstrates verification without proving possession of a phone.

- Before microphone permission the browser sends a single ten-digit synthetic caller frame. The server validates ASCII digits and compares a transient lookup digest against the SIMULATED bank. Only a unique match binds a customer to the socket. There is no caller lookup endpoint. Unknown and ambiguous callers get public answers and support offers.
- The invitation admits a demo call. Personal reads need separate [keypad verification](../control/verifier.py). Microphone forwarding pauses during keypad entry. Three failed attempts trigger a 15-minute lockout. A signed proof is scoped to call and customer for ten minutes.
- The dialogue model receives filtered language, public context and evidence. It never receives keypad digits, proofs, bank records or balances from control. It has no bank tool or signing authority. Fixed handlers can serve direct requests without inference.
- [Policy](../control/policy.py) checks the operation, proof, ownership and allowed fields. Multiple matches prompt selection by masked label. Before a debit block or channel change, the caller hears the action and consequence. A separate single-use confirmation binds the request, call, customer, action and card for 60 seconds. A changed request invalidates it. A concurrent change advances the control revision, invalidating earlier confirmations for that card. The state change and receipt commit together.
- On timeout, control checks the original request’s status. Only a verified result permits success wording. An unresolved outcome stays pending. Hang-up discards proof and pending state. These are application boundaries within the demo process. The separately authenticated [operator service](../app/admin.py) reads masked repeatable-read snapshots. It has no phone, console or mutation routes. Only receipts explicitly marked durable appear in committed history. See the [control contract](CONTROL-LAYER.md).

## Personal journeys

[Personal requests](reports/11a-journeys.md) use typed operations through control. After verification the caller can select an owned account by its masked ending, change language or correct a filter. A pause revokes a pending card confirmation.

- **Savings and relationships.** The assistant reports recorded balances and holdings. Deposit totals exclude loan liabilities.
- **Fixed deposits and loans.** Recorded principal, dates and scheduled instalments are distinct from actual proceeds or payoff quotes. Published closure charges stay public.
- **Cards.** Outstanding credit and billed dues are distinct. Debit blocks and changes to ATM, online or point-of-sale access require confirmation. A lost credit card goes to the SIMULATED Cards queue for urgent help.
- **Transactions.** The bank filters owned records by date, direction, category and amount. A match cannot prove receipt, settlement or complete history. Disputes can go to the SIMULATED Disputes queue with consent.

## Retrieval and answers

For a request to choose a product, the [recommendation catalogue](../dialogue/recommendations.py) can select one supported option before general generation. It checks the pinned publication, citations and spoken figures and includes the conditions for that choice. It cannot rank every option or guarantee the lowest cost. Named product facts and unmatched needs follow the general path below. Scoped FD rate requests retain the tariff lookup. [Selection tests](reports/07z-organiser-cases.md#11c-fix-1) distinguish routing from answer quality.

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
