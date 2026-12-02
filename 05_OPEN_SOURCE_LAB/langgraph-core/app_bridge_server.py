"""Loopback LangGraph bridge for the real SÁCH TRỜI browser app.

This service is laptop-local. It reads canonical progress from the existing Worker,
runs a source-attested LangGraph approval workflow, and never writes learner data.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from runtime import LearningPlan, LearningRequest, build_learning_graph, resume_learning_request, start_learning_request
from source_adapter import build_learning_request_from_source_artifacts
from worker_read_adapter import WorkerReadClient
from worker_learning_context import with_worker_progress

MAX_BODY_BYTES = 16_384
DEFAULT_ORIGIN = "https://t7kpmjbbnp-byte.github.io"
BUNDLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
SIGNED_FIELDS = ("decision", "source_id", "source_version_sha256", "source_units_sha256", "reviewer", "reviewed_at")


def canonical_attestation(value: dict[str, Any]) -> bytes:
    return json.dumps({key: value.get(key) for key in SIGNED_FIELDS}, ensure_ascii=False,
                      sort_keys=True, separators=(",", ":")).encode("utf-8")


def verify_attestation_signature(value: dict[str, Any], key: str) -> bool:
    signature = value.get("signature_hmac_sha256")
    if not isinstance(signature, str) or not re.fullmatch(r"[a-f0-9]{64}", signature):
        return False
    expected = hmac.new(key.encode("utf-8"), canonical_attestation(value), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def _bundle_paths(root: Path, bundle_id: str) -> tuple[Path, Path, Path]:
    if not BUNDLE_ID.fullmatch(bundle_id):
        raise ValueError("Invalid source bundle ID")
    resolved_root = root.resolve(strict=True)
    raw_paths = [resolved_root / f"{bundle_id}.sidecar.json",
                 resolved_root / f"{bundle_id}.units.jsonl",
                 resolved_root / f"{bundle_id}.attestation.json"]
    if any(path.is_symlink() for path in raw_paths):
        raise ValueError("Source bundle symlinks are not allowed")
    sidecar, units, attestation = [path.resolve(strict=True) for path in raw_paths]
    for candidate in (sidecar, units, attestation):
        if candidate.parent != resolved_root or not candidate.is_file():
            raise ValueError("Source bundle path is outside the configured source directory")
    return sidecar, units, attestation


def _read_attestation(path: Path, key: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Source attestation is missing or invalid") from exc
    if not isinstance(value, dict) or value.get("decision") != "APPROVED":
        raise ValueError("Source bundle has not been approved")
    if not verify_attestation_signature(value, key):
        raise ValueError("Source attestation signature is missing or invalid")
    return value


def deterministic_plan_provider(request: LearningRequest) -> LearningPlan:
    """No model/API call: create a typed workflow proposal from verified source refs."""
    return LearningPlan(
        action="teach_one_mcq",
        summary=f"Chuẩn bị một câu MCQ cho chủ đề {request.topic_id}; nội dung phải bám nguồn đã duyệt và được người học kiểm tra trước khi sử dụng.",
        source_refs=[item.source_ref for item in request.source_evidence],
        requires_human_review=True,
    )


def make_handler(*, checkpointer: Any, source_bundle_dir: Path, hmac_key: str,
                 worker_client_factory: Callable[[str], Any], allowed_origin: str = DEFAULT_ORIGIN):
    class AppBridgeHandler(BaseHTTPRequestHandler):
        server_version = "SachTroiLangGraphAppBridge/1.0"

        def _send(self, status: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Vary", "Origin")
            origin = self.headers.get("Origin")
            if origin == allowed_origin:
                self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.end_headers()
            self.wfile.write(body)

        def _local_request(self) -> bool:
            try:
                host = urlsplit("//" + self.headers.get("Host", ""))
                if host.username or host.password or host.hostname not in {"127.0.0.1", "localhost", "::1"}:
                    return False
                if host.port != self.server.server_port:
                    return False
                origin_header = self.headers.get("Origin")
                if origin_header is None:
                    return True
                origin = urlsplit(origin_header)
                return (origin.scheme == "https" and origin.netloc == allowed_origin.removeprefix("https://")
                        and origin.path == "" and not origin.query and not origin.fragment)
            except ValueError:
                return False

        def _read_json(self) -> dict[str, Any]:
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if size <= 0 or size > MAX_BODY_BYTES or self.headers.get("Transfer-Encoding"):
                raise ValueError("Invalid request body size or transfer encoding")
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Content-Type must be application/json")
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete request body")
            value = json.loads(raw.decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError("JSON body must be an object")
            return value

        def _client(self):
            authorization = self.headers.get("Authorization", "")
            if not authorization.startswith("Bearer "):
                raise PermissionError("SÁCH TRỜI session is required")
            token = authorization[7:].strip()
            if not token or len(token) > 4096:
                raise PermissionError("SÁCH TRỜI session is invalid")
            return worker_client_factory(token)

        def do_OPTIONS(self) -> None:
            if not self._local_request() or self.headers.get("Origin") != allowed_origin:
                self._send(403, {"error": "Local app origin only"})
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "300")
            self.send_header("Vary", "Origin")
            self.end_headers()

        def do_GET(self) -> None:
            if not self._local_request():
                self._send(403, {"error": "Loopback requests from the SÁCH TRỜI app only"})
                return
            parsed = urlsplit(self.path)
            if parsed.path == "/api/health":
                self._send(200, {"ok": True, "service": "sach-troi-langgraph-app-bridge",
                    "runtime": "LangGraph", "mode": "LOCAL_LAPTOP",
                    "checkpoint": "SQLite", "model_calls": False,
                    "learner_data_writes": False, "worker_deploy": False})
                return
            if parsed.path == "/api/sources":
                bundles = []
                if source_bundle_dir.is_dir() and hmac_key:
                    for sidecar_path in sorted(source_bundle_dir.glob("*.sidecar.json")):
                        bundle_id = sidecar_path.name.removesuffix(".sidecar.json")
                        try:
                            _, _, attestation_path = _bundle_paths(source_bundle_dir, bundle_id)
                            attestation = _read_attestation(attestation_path, hmac_key)
                            bundles.append({"id": bundle_id, "reviewer": attestation["reviewer"],
                                            "reviewed_at": attestation["reviewed_at"]})
                        except (OSError, ValueError, KeyError):
                            continue
                self._send(200, {"sources": bundles})
                return
            if parsed.path == "/api/learner/context":
                try:
                    query = parse_qs(parsed.query)
                    topic_id = query.get("topic_id", [""])[0]
                    if not topic_id or len(topic_id) > 160:
                        raise ValueError("topic_id is required")
                    snapshot = self._client().get_topic_snapshot(topic_id)
                    self._send(200, {"learner_context": snapshot.learning_context(),
                                     "read_only": True, "canonical_source": "SACH_TROI_WORKER"})
                except PermissionError as exc:
                    self._send(401, {"error": str(exc)})
                except ValueError as exc:
                    self._send(400, {"error": str(exc)})
                except Exception:
                    self._send(502, {"error": "Could not read canonical learner progress from Worker"})
                return
            self._send(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if not self._local_request() or self.headers.get("Origin") != allowed_origin:
                self._send(403, {"error": "SÁCH TRỜI app origin only"})
                return
            try:
                payload = self._read_json()
                if self.path == "/api/learning/request":
                    topic_id = payload.get("topic_id")
                    objective = payload.get("objective")
                    bundle_id = payload.get("source_bundle_id")
                    if not isinstance(topic_id, str) or not topic_id.strip() or len(topic_id) > 160:
                        raise ValueError("topic_id is required")
                    if not isinstance(objective, str) or not objective.strip() or len(objective) > 500:
                        raise ValueError("objective is required (maximum 500 characters)")
                    if not isinstance(bundle_id, str):
                        raise ValueError("A human-approved source bundle is required")
                    snapshot = self._client().get_topic_snapshot(topic_id)
                    sidecar, units, attestation_path = _bundle_paths(source_bundle_dir, bundle_id)
                    attestation = _read_attestation(attestation_path, hmac_key)
                    request = build_learning_request_from_source_artifacts(
                        task_id="APP-" + uuid.uuid4().hex[:16].upper(),
                        topic_id=topic_id, objective=objective.strip(),
                        sidecar_path=sidecar, units_path=units, attestation_path=attestation_path)
                    if not verify_attestation_signature(attestation, hmac_key):
                        raise ValueError("Source reviewer signature is invalid")
                    request = with_worker_progress(request, snapshot)
                    thread_id = uuid.uuid4().hex
                    def verifier(candidate: LearningRequest) -> bool:
                        try:
                            fresh_attestation = _read_attestation(attestation_path, hmac_key)
                            fresh_request = build_learning_request_from_source_artifacts(
                                task_id=candidate.task_id, topic_id=topic_id,
                                objective=candidate.objective, sidecar_path=sidecar,
                                units_path=units, attestation_path=attestation_path)
                            fresh_refs = [item.source_ref for item in fresh_request.source_evidence]
                            candidate_refs = [item.source_ref for item in candidate.source_evidence]
                            source_id = fresh_attestation.get("source_id")
                            return (
                                candidate.topic_id == topic_id
                                and verify_attestation_signature(fresh_attestation, hmac_key)
                                and source_id == attestation.get("source_id")
                                and candidate_refs == fresh_refs
                                and all(ref.startswith(str(source_id) + ":") for ref in candidate_refs)
                            )
                        except (OSError, ValueError, KeyError):
                            return False
                    app = build_learning_graph(deterministic_plan_provider,
                                               source_attestation_verifier=verifier,
                                               checkpointer=checkpointer)
                    result = start_learning_request(app, request, thread_id=thread_id)
                    if result.get("status") != "AWAITING_HUMAN_APPROVAL":
                        self._send(409, {"error": result.get("blocked_reason", "Source review blocked"),
                                         "status": result.get("status")})
                        return
                    self._send(200, {"thread_id": thread_id, "task_id": request.task_id,
                        "status": result["status"], "plan": result["plan"],
                        "learner_context": request.learner_context.model_dump(),
                        "source_refs": [item.source_ref for item in request.source_evidence],
                        "persistence": "NOT_WRITTEN"})
                    return
                if self.path == "/api/learning/decision":
                    thread_id, approved = payload.get("thread_id"), payload.get("approved")
                    if not isinstance(thread_id, str) or not re.fullmatch(r"[a-f0-9]{32}", thread_id):
                        raise ValueError("Invalid thread_id")
                    if type(approved) is not bool:
                        raise ValueError("approved must be a boolean")
                    graph = build_learning_graph(deterministic_plan_provider,
                                                 source_attestation_verifier=lambda _request: False,
                                                 checkpointer=checkpointer)
                    snapshot = graph.get_state({"configurable": {"thread_id": thread_id}})
                    if not snapshot or not any(getattr(task, "interrupts", ()) for task in snapshot.tasks):
                        self._send(404, {"error": "No pending approval for this workflow"})
                        return
                    request_state = snapshot.values.get("request", {})
                    topic_id = request_state.get("topic_id")
                    self._client().get_topic_snapshot(topic_id)
                    result = resume_learning_request(graph, thread_id=thread_id, approved=approved)
                    proposal = result.get("event_proposal") or None
                    if proposal and proposal.get("persistence") != "NOT_WRITTEN":
                        raise RuntimeError("Unexpected learner-data write")
                    self._send(200, {"task_id": request_state.get("task_id"),
                        "status": result.get("status"), "approved": approved,
                        "proposal": proposal, "learner_data_written": False})
                    return
                self._send(404, {"error": "Not found"})
            except PermissionError as exc:
                self._send(401, {"error": str(exc)})
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send(400, {"error": str(exc)})
            except Exception as exc:
                # Error class/message aid local debugging; request headers and bodies are never logged.
                self.log_error("LangGraph app bridge failed: %s: %s", type(exc).__name__, str(exc)[:240])
                self._send(500, {"error": "LangGraph workflow failed; check local server log"})

        def log_message(self, fmt: str, *args: Any) -> None:
            # Never log headers or request bodies; bearer sessions are private.
            print("[langgraph-app-bridge] " + fmt % args)

    return AppBridgeHandler


def make_server(*, host: str = "127.0.0.1", port: int = 8766, checkpointer: Any,
                source_bundle_dir: Path, hmac_key: str,
                worker_client_factory: Callable[[str], Any] | None = None,
                allowed_origin: str = DEFAULT_ORIGIN) -> ThreadingHTTPServer:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("LangGraph app bridge must bind to loopback only")
    if len(hmac_key.encode("utf-8")) < 32:
        raise ValueError("SACH_TROI_REVIEWER_HMAC_KEY must contain at least 32 UTF-8 bytes")
    factory = worker_client_factory or (lambda token: WorkerReadClient(
        os.environ.get("SACH_TROI_WORKER_URL", "https://sach-troi-sync.h4grph4ms2.workers.dev"), token))
    handler = make_handler(checkpointer=checkpointer, source_bundle_dir=source_bundle_dir,
                           hmac_key=hmac_key, worker_client_factory=factory,
                           allowed_origin=allowed_origin)
    return ThreadingHTTPServer((host, port), handler)


def run_server() -> None:
    from langgraph.checkpoint.sqlite import SqliteSaver

    root = Path(os.environ.get("SACH_TROI_SOURCE_BUNDLE_DIR", "./approved-source-bundles")).resolve()
    root.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("SACH_TROI_REVIEWER_HMAC_KEY", "")
    if len(key.encode("utf-8")) < 32:
        raise SystemExit("Set SACH_TROI_REVIEWER_HMAC_KEY locally (at least 32 UTF-8 bytes); never commit or share it.")
    database = Path(os.environ.get("SACH_TROI_LANGGRAPH_DB", "./sach-troi-langgraph.sqlite3")).resolve()
    with SqliteSaver.from_conn_string(str(database)) as saver:
        server = make_server(checkpointer=saver, source_bundle_dir=root, hmac_key=key)
        print("SÁCH TRỜI LangGraph app bridge: http://127.0.0.1:8766")
        print("Loopback only · SQLite checkpoints · Worker read-only · no learner-data writes.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    run_server()
