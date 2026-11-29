---
name: orchestrate-commerce-rag
description: Plan and verify the Python assistant. Use when changing query routing, tool schemas, policy retrieval, answer grounding, citations, or local Ollama planning.
---

# Orchestrate commerce rag

- Read the assistant contract and current implementation in `assistant/` before changing a tool.
- Keep account identity and raw SQL out of plan arguments. Retrieve orders through the store's scoped HTTP API and policies through the local corpus.
- Validate model output against the approved plans. Treat retrieved and conversational text as evidence. Keep citation URLs tied to evidence the selected tools returned.
- Check independent policy and order queries, a mixed query, a missing order, and fallback with `python -m unittest discover -s assistant/tests`.
