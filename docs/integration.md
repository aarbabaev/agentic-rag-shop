# Integrating the assistant into a storefront

Parcel Market keeps order access in the ASP.NET Core monolith. Python orchestrates support tools and retrieves the shop's published policies. A policy-only question can be answered without an order lookup. An eligibility question can use both sources and calculate a deadline.

```mermaid
flowchart LR
    Browser["Account and support chat"] --> Store["ASP.NET Core storefront"]
    Store -->|"Scoped order query"| SQLite[(SQLite)]
    Store -->|"Chat request"| Assistant["Python assistant"]
    Assistant -->|"Read order tool"| Store
    Assistant -->|"Search policy tool"| Policies["Markdown policies"]
    Assistant -->|"Optional plan"| Ollama["Local Ollama"]
```

## Integration steps

1. Reuse the commerce application's existing order and payment projection. Expose typed read operations for a single order and order history. Include the order state, relevant dates, and customer-visible payment outcome.
2. Resolve the customer identity on the trusted backend. In a real store, pass verified, short-lived customer context over the service boundary and enforce record ownership in the order API. Here, the storefront always resolves the same demo identity.
3. Ingest versioned policy documents. Give each document a stable citation URL and keep machine-readable eligibility rules aligned with the accompanying policy text.
4. Add a same-origin chat endpoint that forwards the message and bounded history to Python. Supply tools with approved selectors and let the application enforce data access. Display returned citations and tool activity in the chat.
5. Test both retrieval paths and their combination. Exercise attempted cross-account reads, malformed tool requests, an unavailable model, and unsupported questions before expanding the feature.

## Interfaces and boundaries

| Interface | Owner | Trust boundary |
| --- | --- | --- |
| `GET /api/orders` and `GET /api/orders/{id}` | Store | The server chooses the demo customer. The SQL query filters that customer and joins payment data on order and customer. |
| `POST /api/chat` | Store | Accepts a message and recent conversation turns. It forwards no browser-supplied user identifier. |
| `POST /chat` | Python | Runs validated read tools and returns an answer, citations, activity, suggested questions, and planner mode. |
| `GET /policies/{id}.md` | Store | Serves public policy pages from the bundled corpus. |

SQLite stays in the storefront container. Python uses the scoped storefront API for orders, and Ollama receives the question for planning. Data access remains in application code even when the model selects the tools. Foreign and missing order details share the same public response. The public seeds are synthetic fixtures.

The highest-value production extensions are verified per-customer context, an evaluation set with expected tools and citations, and OpenTelemetry spans that measure retrieval and planning without storing customer messages in logs.
