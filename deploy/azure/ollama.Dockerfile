FROM ollama/ollama:0.13.5

ARG OLLAMA_MODEL=qwen2.5:0.5b
ENV OLLAMA_MODELS=/opt/ollama-models

RUN set -eu; \
    export OLLAMA_HOST=127.0.0.1:11434; \
    ollama serve & \
    server_pid=$!; \
    trap 'kill "$server_pid" 2>/dev/null || true' EXIT; \
    ready=0; \
    for attempt in $(seq 1 30); do \
      if ollama list >/dev/null 2>&1; then ready=1; break; fi; \
      sleep 1; \
    done; \
    if [ "$ready" -ne 1 ]; then echo 'Ollama did not start' >&2; exit 1; fi; \
    ollama pull "$OLLAMA_MODEL"
