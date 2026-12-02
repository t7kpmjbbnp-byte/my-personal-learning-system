import json
import threading
import urllib.error
import urllib.request

from sandbox_server import make_server


def _post(url, payload, extra_headers=None):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **(extra_headers or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def test_http_sandbox_approval_creates_only_not_written_proposal():
    server = make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(base + "/api/health", timeout=5) as response:
            health = json.loads(response.read().decode("utf-8"))
        assert health["mode"] == "SYNTHETIC_OFFLINE"
        assert health["learner_data_writes"] is False
        assert health["external_integrations"] is False

        status, started = _post(base + "/api/learning/request", {
            "topic_id": "SANDBOX-HTTP-001",
            "objective": "Test one source-grounded MCQ.",
        })
        assert status == 200
        assert started["status"] == "AWAITING_HUMAN_APPROVAL"
        assert started["persistence"] == "NOT_WRITTEN"
        assert started["plan"]["initial_tutor_turn"]["questions_this_turn"] == 1

        status, approved = _post(base + "/api/learning/decision", {
            "thread_id": started["thread_id"],
            "approved": True,
        })
        assert status == 200
        assert approved["status"] == "PROPOSED_NOT_WRITTEN"
        assert approved["learner_data_written"] is False
        assert approved["proposal"]["persistence"] == "NOT_WRITTEN"

        status, duplicate = _post(base + "/api/learning/decision", {
            "thread_id": started["thread_id"],
            "approved": True,
        })
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_http_sandbox_rejection_produces_no_event_proposal():
    server = make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status, started = _post(base + "/api/learning/request", {
            "topic_id": "SANDBOX-HTTP-REJECT",
            "objective": "Test rejection path.",
        })
        assert status == 200
        status, rejected = _post(base + "/api/learning/decision", {
            "thread_id": started["thread_id"],
            "approved": False,
        })
        assert status == 200
        assert rejected["status"] == "REJECTED_BY_HUMAN"
        assert rejected["proposal"] is None
        assert rejected["learner_data_written"] is False
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_server_refuses_non_loopback_bind():
    import pytest
    with pytest.raises(ValueError, match="loopback"):
        make_server(host="0.0.0.0", port=8765)



def test_http_sandbox_rejects_cross_origin_and_nonlocal_host():
    server = make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status, cross_origin = _post(
            base + "/api/learning/request",
            {"topic_id": "SANDBOX-ORIGIN", "objective": "Must reject foreign origin."},
            {"Origin": "https://evil.example"},
        )
        assert status == 403
        assert "same-origin" in cross_origin["error"].lower()

        status, foreign_host = _post(
            base + "/api/learning/request",
            {"topic_id": "SANDBOX-HOST", "objective": "Must reject foreign host."},
            {"Host": "evil.example"},
        )
        assert status == 403
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_http_sandbox_can_retry_after_transient_resume_error(monkeypatch):
    import sandbox_server

    original_resume = sandbox_server.resume_learning_request
    calls = {"count": 0}

    def fail_once(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("synthetic transient failure")
        return original_resume(*args, **kwargs)

    monkeypatch.setattr(sandbox_server, "resume_learning_request", fail_once)
    server = make_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        status, started = _post(base + "/api/learning/request", {
            "topic_id": "SANDBOX-RETRY",
            "objective": "Verify safe retry after transient failure.",
        })
        assert status == 200

        payload = {"thread_id": started["thread_id"], "approved": True}
        status, first = _post(base + "/api/learning/decision", payload)
        assert status == 500
        assert "detail" not in first

        status, second = _post(base + "/api/learning/decision", payload)
        assert status == 200
        assert second["status"] == "PROPOSED_NOT_WRITTEN"
        assert second["learner_data_written"] is False
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
