"""Loopback-only UI sandbox for the isolated LangGraph pilot.

This server uses synthetic source evidence and an offline Pydantic AI TestModel.
It has no adapters for Notion, Cloudflare, Dropbox, the question bank or learner
progress. Bind to 127.0.0.1 only; do not expose it to a public network.
"""
from __future__ import annotations

import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from langgraph.checkpoint.memory import InMemorySaver

from runtime import (
    LearningRequest,
    SourceEvidence,
    build_learning_graph,
    pydantic_ai_test_planner,
    resume_learning_request,
    start_learning_request,
)

HERE = Path(__file__).resolve().parent
UI_PATH = HERE / "sandbox.html"
def _verify_synthetic_demo_source(request: LearningRequest) -> bool:
    """Allow only the exact fixed synthetic evidence created by this sandbox."""
    return (
        len(request.source_evidence) == 1
        and request.source_evidence[0].source_ref == "SYNTHETIC-DEMO-SOURCE:PAGE-001"
        and request.source_evidence[0].locator == "Synthetic sandbox page 1 (not a real source)"
        and request.source_evidence[0].review_status == "APPROVED"
    )


GRAPH = build_learning_graph(
    pydantic_ai_test_planner,
    source_attestation_verifier=_verify_synthetic_demo_source,
    checkpointer=InMemorySaver(),
)
SESSIONS: dict[str, dict[str, Any]] = {}
SESSIONS_LOCK = threading.Lock()
MAX_BODY_BYTES = 16_384


class SandboxHandler(BaseHTTPRequestHandler):
    server_version = "SachTroiLangGraphSandbox/1.0"

    def _send(self, status: int, payload: Any, content_type: str = "application/json") -> None:
        if content_type == "application/json":
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        else:
            body = payload
        self.send_response(status)
        self.send_header("Content-Type", content_type + ("; charset=utf-8" if "charset=" not in content_type else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _is_local_request(self) -> bool:
        """Reject DNS-rebinding hosts and cross-origin browser requests."""
        host_header = self.headers.get("Host", "")
        try:
            host = urlsplit("//" + host_header)
            if host.username or host.password or host.hostname not in {"127.0.0.1", "localhost", "::1"}:
                return False
            if host.port != self.server.server_port:
                return False
        except ValueError:
            return False

        origin_header = self.headers.get("Origin")
        if origin_header is None:
            return True  # Local command-line clients may omit Origin.
        try:
            origin = urlsplit(origin_header)
            return (
                origin.scheme == "http"
                and origin.hostname in {"127.0.0.1", "localhost", "::1"}
                and origin.port == self.server.server_port
                and origin.netloc.lower() == host_header.lower()
                and origin.path == ""
                and not origin.query
                and not origin.fragment
            )
        except ValueError:
            return False

    def _read_json(self) -> dict[str, Any]:
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length") from exc
        if size <= 0 or size > MAX_BODY_BYTES:
            raise ValueError("Request body must be between 1 and 16384 bytes")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json")
        if self.headers.get("Transfer-Encoding"):
            raise ValueError("Transfer-Encoding is not supported")
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError("Incomplete request body")
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("JSON body must be an object")
        return value

    def do_GET(self) -> None:
        if not self._is_local_request():
            self._send(403, {"error": "Localhost requests only"})
            return
        if self.path == "/":
            self._send(200, UI_PATH.read_bytes(), "text/html")
        elif self.path == "/api/health":
            self._send(200, {
                "ok": True,
                "service": "sach-troi-langgraph-sandbox",
                "mode": "SYNTHETIC_OFFLINE",
                "learner_data_writes": False,
                "external_integrations": False,
            })
        else:
            self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self._is_local_request():
            self._send(403, {"error": "Localhost same-origin requests only"})
            return
        try:
            payload = self._read_json()
            if self.path == "/api/learning/request":
                topic_id = str(payload.get("topic_id", "")).strip()
                objective = str(payload.get("objective", "")).strip()
                if not topic_id or len(topic_id) > 100:
                    raise ValueError("topic_id is required (maximum 100 characters)")
                if not objective or len(objective) > 500:
                    raise ValueError("objective is required (maximum 500 characters)")

                task_id = "SANDBOX-" + uuid.uuid4().hex[:12].upper()
                thread_id = uuid.uuid4().hex
                request = LearningRequest(
                    task_id=task_id,
                    topic_id=topic_id,
                    objective=objective,
                    source_evidence=[
                        SourceEvidence(
                            source_ref="SYNTHETIC-DEMO-SOURCE:PAGE-001",
                            locator="Synthetic sandbox page 1 (not a real source)",
                            review_status="APPROVED",
                        )
                    ],
                )
                result = start_learning_request(GRAPH, request, thread_id=thread_id)
                if result.get("status") != "AWAITING_HUMAN_APPROVAL":
                    raise RuntimeError("Graph did not pause for human approval")
                with SESSIONS_LOCK:
                    SESSIONS[thread_id] = {
                        "task_id": task_id,
                        "status": "PENDING_APPROVAL",
                    }
                self._send(200, {
                    "task_id": task_id,
                    "thread_id": thread_id,
                    "status": result["status"],
                    "plan": result["plan"],
                    "source_evidence": [item.model_dump() for item in request.source_evidence],
                    "persistence": "NOT_WRITTEN",
                })
            elif self.path == "/api/learning/decision":
                thread_id = str(payload.get("thread_id", "")).strip()
                approved = payload.get("approved")
                if not thread_id or not isinstance(approved, bool):
                    raise ValueError("thread_id and boolean approved are required")
                with SESSIONS_LOCK:
                    session = SESSIONS.get(thread_id)
                    if not session or session["status"] != "PENDING_APPROVAL":
                        self._send(404, {"error": "No pending sandbox approval for this request"})
                        return
                    session["status"] = "DECISION_IN_PROGRESS"
                try:
                    result = resume_learning_request(GRAPH, thread_id=thread_id, approved=approved)
                except Exception:
                    # Do not strand a valid approval if the graph fails transiently.
                    with SESSIONS_LOCK:
                        if session["status"] == "DECISION_IN_PROGRESS":
                            session["status"] = "PENDING_APPROVAL"
                    raise
                status = result.get("status")
                if approved and status != "PROPOSED_NOT_WRITTEN":
                    raise RuntimeError("Approved request did not produce the expected proposal")
                if not approved and status != "REJECTED_BY_HUMAN":
                    raise RuntimeError("Rejected request did not reach the expected terminal state")
                with SESSIONS_LOCK:
                    session["status"] = status
                proposal = result.get("event_proposal") or None
                if proposal and proposal.get("persistence") != "NOT_WRITTEN":
                    raise RuntimeError("Sandbox safety invariant violated")
                self._send(200, {
                    "task_id": session["task_id"],
                    "status": status,
                    "approved": approved,
                    "proposal": proposal,
                    "learner_data_written": False,
                })
            else:
                self._send(404, {"error": "Not found"})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception:
            self.log_error("Sandbox workflow failed; internal details withheld from HTTP response")
            self._send(500, {"error": "Sandbox workflow failed; check the local server log"})

    def log_message(self, fmt: str, *args: Any) -> None:
        print("[sandbox] " + fmt % args)


def make_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Sandbox must bind to loopback only")
    return ThreadingHTTPServer((host, port), SandboxHandler)


if __name__ == "__main__":
    server = make_server()
    print("SÁCH TRỜI LangGraph sandbox: http://127.0.0.1:8765")
    print("Synthetic offline mode only. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
