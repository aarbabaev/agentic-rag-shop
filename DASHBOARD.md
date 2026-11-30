# Parcel Market project dashboard

The initial release merged in [PR #1](https://github.com/aarbabaev/agentic-rag-shop/pull/1).

| Status | Work item | Owner | Acceptance evidence |
| --- | --- | --- | --- |
| **To do** | Add versioned, multilingual evaluation cases and CI metrics | Verification | Compare grounded answers, selected tools, citations and refusals across models. |
| **To do** | Add a deployment adapter for authenticated customer context | Store | Verify identity end-to-end with two authenticated test accounts. |
| **To do** | Add OpenTelemetry for planning and retrieval | RAG | Track answer latency, tool outcomes and fallback rates. |
| **To do** | Run a live local-model acceptance check | Verification | Record model name, successful plan and resulting grounded answer. |
| **In progress** | Validate the first Docker release | Verification | Container build, two runs against persistent SQLite and acceptance tests. |
| **PR pending** | Build and publish Ollama separately in Azure | Integration | Publish the model image once, reuse its digest in an app build, and verify the live RAG demo after release. |
| **PR merged** | Add the SQLite order history and customer scoping | Store | Twelve demo orders, failed payment, upcoming delivery, and isolated secondary fixtures. |
| **PR merged** | Add Agentic RAG with order and policy tools | RAG | English and Russian questions, citations, tool activity and bounded model planning. |
| **PR merged** | Write and cite the store policy corpus | Policy | Return and refund rules, shipping and payments with official reference links. |
| **PR merged** | Build account views and a support chat | Storefront | Responsive order history, status filters and explainable answers. |
| **PR merged** | Package the local demo and define agent roles | Integration | Docker Compose entry point, project agents and integration guide. |
| **Deployed** | — | — | Local deployment is tracked after successful startup with Compose. |
| **Ready in prod** | — | — | Reserved for a verified production rollout. |
