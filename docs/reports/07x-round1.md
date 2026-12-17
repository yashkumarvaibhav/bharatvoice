# 07x · Public answer accuracy, round 1

## Progress

Four changes from ab5f69e, in G, E, F, D order. All banking and queue activity is SIMULATED.

FIX1 scopes evidence checks to each caller clause. The selector and final binder use the same subject even if the proposal repeats a turn, shortens a question or reverses the parts. Twelve multilingual tests pair a supported answer with a separate gap or unsupported rate.

FIX1 also limits specialist wording to wholly general enquiries. The entire turn and plan determine eligibility, including already completed personal work. A missing result describes only the assistant’s available information. Internal topic labels stay in the queue summary for general questions, including after retry. Other transfers preserve the original introduction and identity receipt. Tests cover ten scope cases and five verified reads followed by handover. The wording change does not recover missing KB passages. No paid calls for FIX1.

- Resolve relative transfer amounts before separating operands. Conflicting bases ask for an amount. The IMPS boundary uses rates-7-0-6 cells 2 and 3 from the 23 April 2026 sheet.
- Check specific service names and employee benefit qualifiers against published passages. Scope mixed requests to the relevant span. This is a narrow vocabulary check and cannot establish general semantic entailment.
- Mark a reviewed public gap separately from private work. Carry that flag with the offer through receipt retries. Only a verified receipt allows acknowledgement.
- Recognise copies as statement units, retain restricted prose and resolve each summary discount independently against a unique published detail.

## Verification

[Offline checks](../../tests/test_round1.py) cover 56 amount cases, 26 matched pairs and a shortened proposal, six language and handover combinations including failure and retry, and 19 totals and conditions. Run `make test` with a disposable PostgreSQL database with pgvector. Compare the publication prefix, compact system instructions and structured instructions against ab5f69e. The publication SHA-256 remains `ef4a2adfced6d49d498e550c03a84df380cb2c3c68b943f3e9a3662d563a5b65`.

The exact-tip CI receipt and subsequent capped product smoke belong in the handoff. Keep recordings outside git. Reuse the same synthetic turns and recorded writer proposals for offline baseline comparison. This comparison isolates execution changes and does not measure private-set accuracy.

## Smoke and replay

One 15-call Luna product smoke on eb35723 after CI 50066980583, five synthetic calls per language. Combined cap $0.05. No live Meta fallback. Private inputs and recordings are in the orchestration workspace under `logs/07x-round1/`. Offline product replay reproduced all 15 original replies before correction. The same recordings exposed two residual defects. A count after a relative amount was mistaken for money, and a model-created subquestion detached an employee qualifier. Both corrections were folded into their respective commits and checked by offline replay, without a second paid run.

The comparison uses caller outcomes. An unnecessary clarification and a misleading general rate both count as unresolved. Explicitly describing a published benefit as missing counts as worse than a generic transfer. The Hindi basic savings passbook query did not retrieve the relevant passage. One courier question hit a recovery timeout. These remain open.
