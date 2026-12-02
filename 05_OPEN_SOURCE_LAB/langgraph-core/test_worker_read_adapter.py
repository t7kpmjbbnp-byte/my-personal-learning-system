import pytest

from worker_read_adapter import WorkerReadClient, WorkerReadError


def snapshot(topic_id="cls-tieu-hoa", **overrides):
    value = {
        "topicId": topic_id, "title": "CLS Tiêu hóa", "map": "Nội cơ sở",
        "lightLevel": 2, "forgetCount": 1, "learned": True,
        "status": "Đang học", "revision": 7, "updatedAt": "2026-12-02T04:00:00Z",
        "payload": {"appRecord": {"level": 2, "studied": True, "customFutureField": {"keep": True}}},
        "payloadValid": True,
    }
    value.update(overrides)
    return value


def test_reads_all_pages_and_keeps_full_record_without_writing():
    calls = []
    def transport(url, headers, timeout):
        calls.append((url, headers, timeout))
        if len(calls) == 1:
            return {"states": [snapshot()], "hasMore": True, "nextCursor": "page-2"}
        return {"states": [snapshot("x-quang-bung", title="X-quang bụng")],
                "hasMore": False, "nextCursor": None}
    client = WorkerReadClient("https://worker.example", "signed-session", transport=transport)
    rows = client.list_topic_snapshots()
    assert [row.topic_id for row in rows] == ["cls-tieu-hoa", "x-quang-bung"]
    assert rows[0].payload_data["customFutureField"] == {"keep": True}
    assert "cursor=page-2" in calls[1][0]
    assert all(call[1]["Authorization"] == "Bearer signed-session" for call in calls)
    assert len(calls) == 2


def test_learning_context_contains_only_minimum_progress_fields():
    client = WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [snapshot()], "hasMore": False, "nextCursor": None},
    )
    context = client.get_topic_snapshot("cls-tieu-hoa").learning_context()
    assert context == {
        "topic_id": "cls-tieu-hoa", "title": "CLS Tiêu hóa", "map": "Nội cơ sở",
        "light_level": 2, "forget_count": 1, "learned": True,
        "status": "Đang học", "revision": 7,
    }
    assert "payload_data" not in context


@pytest.mark.parametrize("bad", [
    snapshot(payloadValid=False), snapshot(payload=None),
    snapshot(lightLevel=6), snapshot(forgetCount=-1), snapshot(revision=-1),
    snapshot(learned="yes"),
])
def test_fails_closed_on_invalid_or_incomplete_snapshots(bad):
    client = WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [bad], "hasMore": False, "nextCursor": None},
    )
    with pytest.raises(WorkerReadError):
        client.list_topic_snapshots()


def test_duplicate_topic_ids_across_pages_are_rejected():
    calls = 0
    def transport(*_):
        nonlocal calls
        calls += 1
        if calls == 1:
            return {"states": [snapshot()], "hasMore": True, "nextCursor": "page-2"}
        return {"states": [snapshot()], "hasMore": False, "nextCursor": None}
    client = WorkerReadClient("https://worker.example", "token", transport=transport)
    with pytest.raises(WorkerReadError, match="duplicate topic IDs"):
        client.list_topic_snapshots()


def test_repeated_cursor_is_rejected():
    client = WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [], "hasMore": True, "nextCursor": "same"},
    )
    with pytest.raises(WorkerReadError, match="repeated"):
        client.list_topic_snapshots()


def test_missing_cursor_and_page_limit_are_rejected():
    client = WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [], "hasMore": True, "nextCursor": None},
    )
    with pytest.raises(WorkerReadError, match="cursor"):
        client.list_topic_snapshots()
    limited = WorkerReadClient(
        "https://worker.example", "token", max_pages=1,
        transport=lambda *_: {"states": [], "hasMore": True, "nextCursor": "next"},
    )
    with pytest.raises(WorkerReadError, match="page limit"):
        limited.list_topic_snapshots()


def test_requires_https_and_signed_session():
    with pytest.raises(ValueError, match="HTTPS"):
        WorkerReadClient("http://example.com", "token")
    with pytest.raises(ValueError, match="session token"):
        WorkerReadClient("https://worker.example", "")


def test_missing_topic_is_not_silently_created():
    client = WorkerReadClient(
        "https://worker.example", "token",
        transport=lambda *_: {"states": [], "hasMore": False, "nextCursor": None},
    )
    with pytest.raises(WorkerReadError, match="not found"):
        client.get_topic_snapshot("missing-topic")
