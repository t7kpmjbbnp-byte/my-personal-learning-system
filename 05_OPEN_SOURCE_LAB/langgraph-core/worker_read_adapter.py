"""Read-only adapter for canonical learner snapshots exposed by the SÁCH TRỜI Worker.

Only authenticated GET requests to /v1/states are supported. No writes.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class WorkerReadError(RuntimeError):
    """A safe, non-secret-bearing Worker read failure."""


@dataclass(frozen=True)
class WorkerTopicSnapshot:
    topic_id: str
    title: str
    map_name: str
    light_level: int
    forget_count: int
    learned: bool
    status: str
    revision: int
    updated_at: str | None
    payload_data: dict[str, Any]

    def learning_context(self) -> dict[str, Any]:
        """Return minimum progress context; never pass the full record to a model."""
        return {
            "topic_id": self.topic_id,
            "title": self.title,
            "map": self.map_name,
            "light_level": self.light_level,
            "forget_count": self.forget_count,
            "learned": self.learned,
            "status": self.status,
            "revision": self.revision,
        }


def _default_transport(url: str, headers: dict[str, str], timeout: float) -> dict[str, Any]:
    class RejectRedirects(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, response_headers, new_url):
            return None

    request = Request(url, headers=headers, method="GET")
    try:
        with build_opener(RejectRedirects).open(request, timeout=timeout) as response:
            if response.status != 200:
                raise WorkerReadError(f"Worker read failed with HTTP {response.status}")
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise WorkerReadError(f"Worker read failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError):
        raise WorkerReadError("Worker read failed; check network and endpoint configuration") from None


class WorkerReadClient:
    """Fetch canonical topic snapshots using an owner-issued signed session."""

    def __init__(
        self,
        base_url: str,
        bearer_token: str,
        *,
        transport: Callable[[str, dict[str, str], float], dict[str, Any]] | None = None,
        timeout: float = 10.0,
        max_pages: int = 100,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("Worker base URL is required")
        normalized = base_url.rstrip("/")
        if not (normalized.startswith("https://") or normalized.startswith("http://127.0.0.1")
                or normalized.startswith("http://localhost")):
            raise ValueError("Worker endpoint must use HTTPS (HTTP is allowed only for localhost)")
        if not isinstance(bearer_token, str) or not bearer_token.strip():
            raise ValueError("A signed Worker session token is required")
        if timeout <= 0 or max_pages < 1:
            raise ValueError("Invalid Worker read limits")
        self._base_url = normalized
        self._bearer_token = bearer_token.strip()
        self._transport = transport or _default_transport
        self._timeout = timeout
        self._max_pages = max_pages

    @classmethod
    def from_environment(cls) -> "WorkerReadClient":
        base_url = os.environ.get("SACH_TROI_WORKER_URL", "https://sach-troi-sync.h4grph4ms2.workers.dev")
        token = os.environ.get("SACH_TROI_WORKER_SESSION", "")
        return cls(base_url, token)

    def list_topic_snapshots(self) -> list[WorkerTopicSnapshot]:
        cursor: str | None = None
        seen_cursors: set[str] = set()
        snapshots: list[WorkerTopicSnapshot] = []
        seen_topic_ids: set[str] = set()

        for _ in range(self._max_pages):
            query = urlencode({"cursor": cursor}) if cursor else ""
            url = self._base_url + "/v1/states" + (("?" + query) if query else "")
            payload = self._transport(
                url,
                {"Authorization": "Bearer " + self._bearer_token, "Accept": "application/json"},
                self._timeout,
            )
            if not isinstance(payload, dict) or not isinstance(payload.get("states"), list):
                raise WorkerReadError("Worker returned an invalid topic-state page")
            for item in payload["states"]:
                snapshot = self._parse_snapshot(item)
                if snapshot.topic_id in seen_topic_ids:
                    raise WorkerReadError("Worker returned duplicate topic IDs")
                seen_topic_ids.add(snapshot.topic_id)
                snapshots.append(snapshot)

            has_more = payload.get("hasMore")
            next_cursor = payload.get("nextCursor")
            if not isinstance(has_more, bool):
                raise WorkerReadError("Worker pagination metadata is invalid")
            if not has_more:
                if next_cursor not in (None, ""):
                    raise WorkerReadError("Worker returned a cursor after the final page")
                return snapshots
            if not isinstance(next_cursor, str) or not next_cursor:
                raise WorkerReadError("Worker omitted the next page cursor")
            if next_cursor in seen_cursors or next_cursor == cursor:
                raise WorkerReadError("Worker repeated a pagination cursor")
            seen_cursors.add(next_cursor)
            cursor = next_cursor

        raise WorkerReadError("Worker pagination exceeded the configured page limit")

    def get_topic_snapshot(self, topic_id: str) -> WorkerTopicSnapshot:
        if not isinstance(topic_id, str) or not topic_id.strip():
            raise ValueError("topic_id is required")
        matches = [item for item in self.list_topic_snapshots() if item.topic_id == topic_id]
        if len(matches) > 1:
            raise WorkerReadError("Worker returned duplicate topic IDs")
        if not matches:
            raise WorkerReadError("Topic was not found in the Worker snapshot store")
        return matches[0]

    @staticmethod
    def _parse_snapshot(value: Any) -> WorkerTopicSnapshot:
        if not isinstance(value, dict):
            raise WorkerReadError("Worker returned a malformed topic snapshot")
        if value.get("payloadValid") is not True:
            raise WorkerReadError("Topic payload is invalid; refusing to reconstruct from summary fields")
        payload = value.get("payload")
        payload_data = payload.get("appRecord") if isinstance(payload, dict) else None
        if not isinstance(payload_data, dict):
            raise WorkerReadError("Topic snapshot is missing its complete appRecord")
        topic_id = value.get("topicId")
        light_level = value.get("lightLevel")
        forget_count = value.get("forgetCount")
        revision = value.get("revision")
        if not isinstance(topic_id, str) or not topic_id:
            raise WorkerReadError("Topic snapshot has no stable topic ID")
        if not isinstance(light_level, int) or isinstance(light_level, bool) or not 0 <= light_level <= 5:
            raise WorkerReadError("Topic snapshot has an invalid light level")
        if not isinstance(forget_count, int) or isinstance(forget_count, bool) or forget_count < 0:
            raise WorkerReadError("Topic snapshot has an invalid forget count")
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 0:
            raise WorkerReadError("Topic snapshot has an invalid revision")
        if not isinstance(value.get("learned"), bool):
            raise WorkerReadError("Topic snapshot has an invalid learned flag")
        return WorkerTopicSnapshot(
            topic_id=topic_id,
            title=str(value.get("title") or topic_id),
            map_name=str(value.get("map") or ""),
            light_level=light_level,
            forget_count=forget_count,
            learned=value["learned"],
            status=str(value.get("status") or ""),
            revision=revision,
            updated_at=value.get("updatedAt") if isinstance(value.get("updatedAt"), str) else None,
            payload_data=payload_data,
        )
