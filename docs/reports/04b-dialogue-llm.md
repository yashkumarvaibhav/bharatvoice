# 04b · Dialogue and live speech · SIMULATED banking

## Progress

- Started at 79c97f0. Read the project contract, 02b and 04a results, voice review and organiser manual. M-02 requires the existing TeamDeveloper SSO check, M-05 the Mumbai endpoint, M-11 on-demand only and M-13 capped turns, tokens and cost. M-17 keeps credentials outside Git. M-20 limits inputs to synthetic turns. M-23 requires recording model access errors. No resource creation.
- Added closed proposals and failover. [OpenAI pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) is USD 0.75/4.50 per million input/output tokens without cache discounts. [Nova 2 Lite pricing](https://aws.amazon.com/blogs/machine-learning/build-an-ai-powered-equipment-repair-assistant-using-amazon-bedrock-agentcore/) is 0.30/2.50. The [Mumbai endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html) uses the global on-demand inference profile and can route outside India under the Bedrock exception. One local SQLite ledger reserves before dispatch, retaining reservations on uncertain failure.
