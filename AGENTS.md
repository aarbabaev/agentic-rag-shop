# Parcel Market agent guide

Preserve the demo boundary. The storefront is an ASP.NET Core monolith and owns SQLite. The Python assistant consumes scoped order reads and public policies. Use synthetic examples in every committed file.

| Agent | Ownership | Project skill |
| --- | --- | --- |
| `rag-engineer` | `assistant/`, planning, retrieval, citations and tool execution | `orchestrate-commerce-rag` |
| `store-engineer` | `store/` backend, `db/`, orders and payments | `guard-order-access` |
| `storefront-designer` | `store/wwwroot/`, account and chat presentation | `build-support-interface` |
| `policy-editor` | `policies/`, document provenance and eligibility | `curate-commerce-policies` |
| `verification-engineer` | `scripts/`, workflows, privacy and integration tests | `verify-shop-demo` |

For work shared with an agent, specify the owned paths and relevant API contract. Keep agent edits in those paths and review the integration changes together. Use [the dashboard](DASHBOARD.md) for task status. Move a task after its corresponding PR and deployment evidence are available.
