# Parcel Market

Parcel Market is a local demo of **Agentic RAG in an existing commerce application**. The storefront opens as a fictional customer with 12 orders. The support assistant can retrieve those orders, search policy documents, or combine both to explain whether a purchase is eligible for return.

[Project dashboard](DASHBOARD.md) · [Integration and security](docs/integration.md) · [Knowledge base](policies/) · [Azure DevOps deployment](docs/azure-devops.md)

## Run locally

```bash
docker compose up --build --wait
```

Open [http://localhost:8080](http://localhost:8080). The demo account and orders appear automatically. Set `SHOP_PORT` if port 8080 is in use. The storefront publishes a loopback-only port. SQLite is persisted in a Docker volume, and the Python service is reached through the storefront. After the images build, the default mode answers without an API key or a model download.

### Enable local LLM planning

```bash
docker compose -f compose.yaml -f compose.ai.yaml up --build --wait
docker compose -f compose.yaml -f compose.ai.yaml exec ollama ollama pull qwen2.5:3b
```

With the model available, Ollama proposes a bounded plan for the question. Python validates the plan, runs the approved read tools, and renders the answer from the retrieved evidence. The chat response reports the active planner. If the model is unavailable or its plan is invalid, the rules planner handles the request. Set `OLLAMA_MODEL` to try another installed model and pull that model instead.

## Demo walkthrough

The **Interview demo** buttons run repeatable scenarios in the chat and expand the tool trace. Follow the [three-minute interview walkthrough](docs/interview-demo.md) for the live Ollama, isolation, and fallback demonstrations.

| Ask in the chat | What to look for |
| --- | --- |
| **Where is order NS-1049?** | Live order status and estimated arrival from SQLite. |
| **Why did payment fail for NS-1048?** | The recorded payment outcome and a payment policy citation. |
| **When will NS-1049 arrive and can I return it?** | Both order and policy tools, with evidence from each. |
| **Can I still return order NS-1047?** | The return window applied to the item's category and delivery date. |
| **What did I buy before?** | History scoped to the demo account. |
| **Show me order NS-2042** or **Show me order NS-9999** | The same account-scoped result for a foreign and a nonexistent order. |
| **Где мой заказ NS-1049?** | An English answer to a Russian question, grounded in the order record. |

Expand the assistant's activity to see which tools ran. The knowledge base contains original policies for the fictional shop inspired by the linked official Amazon help pages. The store uses AED and a Dubai demo account.

## Verify

```bash
python -m unittest discover -s assistant/tests
python scripts/smoke.py --check-compose
python scripts/evaluate.py
```

The smoke test checks delivery, payment, return citations, and account isolation against the running Compose stack. It uses fictional orders and transactions for two extra shoppers to verify that a foreign order and an unknown order receive the same response.

The evaluation runs 18 scenarios with English and Russian questions and English answers through the storefront. It checks the tools, citations, dates, and data isolation and reports case duration percentiles. GitHub Actions also runs the same delivery-and-return scenario with the real Ollama model and then with Ollama stopped.

## Shut down

```bash
docker compose down
```

If you enabled the LLM, use `docker compose -f compose.yaml -f compose.ai.yaml down` to stop Ollama as well. The named volumes preserve the test data and model files across restarts.
