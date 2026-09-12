"""Local HTTP adapter for the reasoning agent."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.config import load_agent_config
from user_agent import ReasoningAgent

HOST = "127.0.0.1"
PORT = 8000
MAX_BODY_BYTES = 2 * 1024 * 1024


def build_agent() -> ReasoningAgent:
    config = load_agent_config()
    configure_request_controller(
        max_concurrency=config.intern_max_concurrency,
        breaker_threshold=config.intern_rate_limit_breaker,
        base_delay=config.intern_rate_limit_base_delay,
    )
    client = InternChatClient(
        api_key=config.intern_api_key or None,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.api_timeout_seconds,
        max_retries=config.intern_max_retries,
    )
    return ReasoningAgent(client=client, config=config)


AGENT = build_agent()
SOLVE_LOCK = threading.Lock()


class ApiHandler(BaseHTTPRequestHandler):
    server_version = "ReasoningDesk/0.1"

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._write_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "reasoning-agent"})
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/solve":
            self._send_json(404, {"error": "Not found"})
            return
        try:
            payload = self._read_json()
            problem = str(payload.get("problem") or "").strip()
            if not problem:
                self._send_json(400, {"error": "problem must not be empty"})
                return
            metadata = payload.get("metadata")
            if not isinstance(metadata, dict):
                metadata = {}
            metadata = {**metadata, "source": metadata.get("source", "reasoning-desk")}
            with SOLVE_LOCK:
                result = AGENT.solve(problem=problem, metadata=metadata)
            self._send_json(200, result)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": type(exc).__name__, "message": str(exc)})

    def _read_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if length <= 0 or length > MAX_BODY_BYTES:
            raise ValueError("request body is empty or too large")
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
        return payload

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._write_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _write_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "http://localhost:5173")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def log_message(self, format: str, *args: object) -> None:
        print(f"[api] {self.address_string()} - {format % args}", flush=True)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), ApiHandler)
    print(f"[api] Reasoning Desk API listening at http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("[api] stopping", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
