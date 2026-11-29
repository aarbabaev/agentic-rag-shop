# Parcel Market interview demo

## Prepare the demo

From the project directory, start the storefront and the local model service, then download the model.

```bash
docker compose -f compose.yaml -f compose.ai.yaml up --build --wait
docker compose -f compose.yaml -f compose.ai.yaml exec ollama ollama pull qwen2.5:3b
```

Run a quick rehearsal before the interview to check the model and warm it up.

```bash
python scripts/evaluate.py --case delivery-and-return --expect-mode ollama
```

Open [127.0.0.1:8080](http://127.0.0.1:8080/) in your browser. If you publish the storefront on a different port, keep `SHOP_PORT` set in the Compose terminal and use the matching address in your browser and in the evaluator's `--url` argument.

## Three-minute walkthrough

| Time | Action | Evidence to show |
| --- | --- | --- |
| 0:00–1:10 | Click **Delivery and return**. | The Ollama planner mode, the order citation and ETA, the policy citation, and the rule that the return window starts after delivery. The trace shows each tool's outcome and duration. |
| 1:10–2:00 | Click **Foreign order**, then **Missing order**. | Both calls have the same answer and trace and yield no order citation. Show the owner filter in [OrderStore.cs](../store/OrderStore.cs) if asked how the boundary is enforced. |
| 2:00–3:00 | Stop Ollama and click **Delivery and return** again. | The trace shows the failed Ollama attempt and the next run of the built-in planner. The answer still has the order and policy citations. |

```bash
docker compose -f compose.yaml -f compose.ai.yaml stop ollama
python scripts/evaluate.py --case delivery-and-return --expect-mode rules-fallback
docker compose -f compose.yaml -f compose.ai.yaml start ollama
```

The chat widget sends the question through the storefront to Python. Python validates the model's proposed tool calls. Order data comes from the storefront's scoped API and public policy passages come from the local index. The service composes the answer from those results. Application code resolves the original order identifier and gives the model a masked reference.

## Show the eval report

Start the default stack to run the full suite in built-in rules mode.

```bash
docker compose up --build --wait
python scripts/evaluate.py --report rag-eval.json
```

The evaluator exercises the store's API using 18 checks. It understands English and Russian questions and replies in English. The GitHub Actions summary reports the pass rate and p50/p95 durations for that run. The foreign-and-missing case compares the full public responses, and traces omit per-step timings when an exact order lookup is unavailable to the shopper.
