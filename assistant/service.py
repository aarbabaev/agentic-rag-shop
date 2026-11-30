"""Private HTTP entry point for the Python assistant."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path

from agent import Agent
from planner import OllamaPlanner
from retrieval import OrderSource, PolicyIndex


MAX_BODY = 128 * 1024
MAX_MESSAGE = 1_600
MAX_HISTORY = 8


def validate_chat(payload):
    if not isinstance(payload, dict) or payload.keys() - {"message", "history"}:
        raise ValueError("Expected only message and optional history.")
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip() or len(message) > MAX_MESSAGE:
        raise ValueError("Message must contain 1 to 1,600 characters.")
    history = payload.get("history", [])
    if not isinstance(history, list) or len(history) > MAX_HISTORY:
        raise ValueError("History can contain up to eight turns.")
    for turn in history:
        if not isinstance(turn, dict) or turn.keys() != {"role", "content"}:
            raise ValueError("History turns must contain role and content.")
        if turn["role"] not in ("user", "assistant") or not isinstance(turn["content"], str) or len(turn["content"]) > MAX_MESSAGE:
            raise ValueError("Invalid history turn.")
    return message.strip(), history


class ChatHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "policySections": len(self.server.agent.policies.passages)})
        else:
            self.send_json(404, {"error": "Not found."})

    def do_POST(self):
        if self.path != "/chat":
            self.send_json(404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("The request body must be between 1 byte and 128 KiB.")
            message, history = validate_chat(json.loads(self.rfile.read(length)))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Invalid JSON."})
            return
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
            return
        try:
            response = self.server.agent.answer(message, history)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            self.log_error("Assistant request failed: %s", type(error).__name__)
            self.send_json(500, {"error": "The assistant could not answer this request."})
            return
        self.send_json(200, response)

    def send_json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    root = Path(__file__).resolve().parent
    policy_dir = root / "policies"
    if not policy_dir.is_dir():
        policy_dir = root.parent / "policies"
    policies = PolicyIndex(os.getenv("POLICY_DIR", str(policy_dir)))
    if not policies.passages:
        raise RuntimeError("No policy sections were loaded.")
    store = OrderSource(os.getenv("STORE_URL", "http://store:8080"))
    ollama_model = os.getenv("OLLAMA_MODEL")
    ollama_url = os.getenv("OLLAMA_URL")
    planner = None
    if ollama_url and ollama_model:
        timeout = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "45"))
        planner = OllamaPlanner(ollama_url, ollama_model, timeout=timeout)
    with ThreadingHTTPServer((os.getenv("HOST", "0.0.0.0"), int(os.getenv("PORT", "8000"))), ChatHandler) as server:
        server.agent = Agent(store, policies, planner)
        server.serve_forever()


if __name__ == "__main__":
    main()
