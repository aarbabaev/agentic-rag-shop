# Parcel Market project dashboard

| Status | Work item | Owner | Acceptance evidence |
| --- | --- | --- | --- |
| **To do** | Add versioned, multilingual evaluation cases and CI metrics | Verification | Compare grounded answers, selected tools, citations and refusals across models. |
| **To do** | Add a deployment adapter for authenticated customer context | Store | Verify identity end-to-end with two authenticated test accounts. |
| **To do** | Add OpenTelemetry for planning and retrieval | RAG | Track answer latency, tool outcomes and fallback rates. |
| **To do** | Run a live local-model acceptance check | Verification | Record model name, successful plan and resulting grounded answer. |
| **In progress** | Validate the first Docker release | Verification | Container build, two runs against persistent SQLite and acceptance tests. |
| **PR pending** | Add the SQLite order history and customer scoping | Store | Twelve demo orders, failed payment, upcoming delivery, and isolated secondary fixtures. |
| **PR pending** | Add Agentic RAG with order and policy tools | RAG | English and Russian questions, citations, tool activity and bounded model planning. |
| **PR pending** | Write and cite the store policy corpus | Policy | Return and refund rules, shipping and payments with official reference links. |
| **PR pending** | Build account views and a support chat | Storefront | Responsive order history, status filters and explainable answers. |
| **PR pending** | Package the local demo and define agent roles | Integration | Docker Compose entry point, project agents and integration guide. |
| **PR merged** | — | — | Merged work appears here. |
| **Deployed** | — | — | Local deployment is tracked after successful startup with Compose. |
| **Ready in prod** | — | — | Reserved for a verified production rollout. |
