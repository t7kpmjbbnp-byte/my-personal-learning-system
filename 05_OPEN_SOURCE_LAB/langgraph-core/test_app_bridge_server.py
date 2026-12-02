from __future__ import annotations

import hashlib
import hmac
import json
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError
from langgraph.checkpoint.memory import InMemorySaver

from app_bridge_server import (
    DEFAULT_ORIGIN, SIGNED_FIELDS, canonical_attestation, make_server,
    verify_attestation_signature,
)
from runtime import LearnerContext
from worker_read_adapter import WorkerTopicSnapshot


KEY = "test-only-local-reviewer-key-0123456789abcdef"


class FakeWorkerClient:
    def get_topic_snapshot(self, topic_id: str):
        return WorkerTopicSnapshot(
            topic_id=topic_id, title="Chủ đề kiểm thử", map_name="CLS",
            light_level=2, forget_count=1, learned=True, status="active",
            revision=7, updated_at=None, payload_data={"private": "not returned"},
        )


def create_bundle(root: Path, bundle_id: str = "CTUMP-GIANG-001") -> None:
    source_id = "CTUMP-GIANG-001"
    version = "a" * 64
    unit = {
        "unit_id": "PAGE-001", "source_id": source_id,
        "source_version": version, "content_type": "text",
        "content": "Synthetic reviewed source text for integration testing.",
        "locator": {"kind": "page", "page": 1},
    }
    units_text = json.dumps(unit, ensure_ascii=False) + "\n"
    unit_hash = hashlib.sha256(json.dumps(
        [unit], ensure_ascii=False, sort_keys=True
    ).encode("utf-8")).hexdigest()
    sidecar = {
        "format": "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1",
        "approval_status": "PENDING_HUMAN",
        "source_id": source_id,
        "source_version_sha256": version,
        "source_units_sha256": unit_hash,
    }
    attestation = {
        "decision": "APPROVED", "source_id": source_id,
        "source_version_sha256": version, "source_units_sha256": unit_hash,
        "reviewer": "Local test reviewer", "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }
    attestation["signature_hmac_sha256"] = hmac.new(
        KEY.encode(), canonical_attestation(attestation), hashlib.sha256
    ).hexdigest()
    (root / f"{bundle_id}.sidecar.json").write_text(json.dumps(sidecar), encoding="utf-8")
    (root / f"{bundle_id}.units.jsonl").write_text(units_text, encoding="utf-8")
    (root / f"{bundle_id}.attestation.json").write_text(json.dumps(attestation), encoding="utf-8")


def call(server, method: str, path: str, payload=None, token="worker-session-test"):
    url = f"http://127.0.0.1:{server.server_port}{path}"
    body = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=body, method=method, headers={
        "Origin": DEFAULT_ORIGIN,
        "Host": f"127.0.0.1:{server.server_port}",
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    })
    try:
        response = urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())
    return response.status, json.loads(response.read())


def start_server(tmp_path):
    server = make_server(
        host="127.0.0.1", port=0, checkpointer=InMemorySaver(),
        source_bundle_dir=tmp_path, hmac_key=KEY,
        worker_client_factory=lambda token: FakeWorkerClient(),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def stop_server(server, thread):
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_learner_context_is_a_strict_progress_allowlist():
    valid = LearnerContext.model_validate({
        "topic_id": "topic-1", "title": "Topic", "map": "CLS",
        "light_level": 5, "forget_count": 3, "learned": True,
        "status": "active", "revision": 9,
    })
    assert valid.topic_id == "topic-1"
    with pytest.raises(ValidationError):
        LearnerContext.model_validate({"topic_id": "topic-1", "opaque_payload": {"answer": "secret"}})
    with pytest.raises(Exception):
        LearnerContext.model_validate({"topic_id": "topic-1", "light_level": 6})


def test_attestation_signature_is_bound_to_signed_fields():
    attestation = {field: "value" for field in SIGNED_FIELDS}
    signature = hmac.new(KEY.encode(), canonical_attestation(attestation), hashlib.sha256).hexdigest()
    attestation["signature_hmac_sha256"] = signature
    assert verify_attestation_signature(attestation, KEY)
    attestation["reviewer"] = "different reviewer"
    assert not verify_attestation_signature(attestation, KEY)


def test_app_bridge_health_and_read_only_worker_context(tmp_path):
    server, thread = start_server(tmp_path)
    try:
        status, health = call(server, "GET", "/api/health")
        assert status == 200
        assert health["runtime"] == "LangGraph"
        assert health["learner_data_writes"] is False
        status, context = call(server, "GET", "/api/learner/context?topic_id=topic-1")
        assert status == 200
        assert context["learner_context"]["light_level"] == 2
        assert "payload_data" not in context["learner_context"]
    finally:
        stop_server(server, thread)


def test_real_app_workflow_pauses_for_approval_and_never_writes_learner_data(tmp_path):
    create_bundle(tmp_path)
    server, thread = start_server(tmp_path)
    try:
        status, sources = call(server, "GET", "/api/sources", token="")
        assert status == 200
        assert [item["id"] for item in sources["sources"]] == ["CTUMP-GIANG-001"]
        status, started = call(server, "POST", "/api/learning/request", {
            "topic_id": "topic-1", "objective": "Ôn tập bằng một câu MCQ",
            "source_bundle_id": "CTUMP-GIANG-001",
        })
        assert status == 200, started
        assert started["status"] == "AWAITING_HUMAN_APPROVAL"
        assert started["persistence"] == "NOT_WRITTEN"
        status, decision = call(server, "POST", "/api/learning/decision", {
            "thread_id": started["thread_id"], "approved": True,
        })
        assert status == 200
        assert decision["status"] == "PROPOSED_NOT_WRITTEN"
        assert decision["learner_data_written"] is False
        assert decision["proposal"]["persistence"] == "NOT_WRITTEN"
    finally:
        stop_server(server, thread)


def test_unsigned_source_bundle_is_not_offered_or_accepted(tmp_path):
    create_bundle(tmp_path)
    attestation_path = tmp_path / "CTUMP-GIANG-001.attestation.json"
    attestation = json.loads(attestation_path.read_text(encoding="utf-8"))
    attestation["reviewer"] = "tampered"
    attestation_path.write_text(json.dumps(attestation), encoding="utf-8")
    server, thread = start_server(tmp_path)
    try:
        status, sources = call(server, "GET", "/api/sources", token="")
        assert status == 200
        assert sources["sources"] == []
        status, result = call(server, "POST", "/api/learning/request", {
            "topic_id": "topic-1", "objective": "Test",
            "source_bundle_id": "CTUMP-GIANG-001",
        })
        assert status == 400
        assert "signature" in result["error"].lower()
    finally:
        stop_server(server, thread)


def test_server_refuses_non_loopback_binding(tmp_path):
    with pytest.raises(ValueError, match="loopback"):
        make_server(host="0.0.0.0", port=0, checkpointer=InMemorySaver(),
                    source_bundle_dir=tmp_path, hmac_key=KEY)
