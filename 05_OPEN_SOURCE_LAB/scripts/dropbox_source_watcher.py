#!/usr/bin/env python3
"""Metadata-only Dropbox watcher for SÁCH TRỜI.

Lists supported files and registers immutable Dropbox file revisions in Notion.
It never downloads file contents, runs OCR, publishes knowledge, or changes study progress.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import PurePosixPath
from datetime import datetime, timezone

DROPBOX_API = "https://api.dropboxapi.com/2"
NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2025-09-03"
DEFAULT_SOURCE_FOLDER = "/File Ảnh Đề Nội"
DEFAULT_DATA_SOURCE_ID = "4255a63d-7bde-81bb-8353-000b29d63cf3"
GITHUB_WORKFLOW = (
    "https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/"
    "actions/workflows/dropbox-metadata-intake.yml"
)
SUPPORTED_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".heic",
    ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".csv",
    ".txt", ".md", ".epub",
}


def request_json(url: str, *, token: str, payload: dict,
                 extra_headers: dict | None = None, attempts: int = 5) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    headers.update(extra_headers or {})
    for attempt in range(attempts):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            # Do not echo response bodies: provider errors can contain private paths.
            if exc.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise RuntimeError(f"API request failed with HTTP {exc.code}") from exc
            retry_after = exc.headers.get("Retry-After", "")
            delay = min(60, int(retry_after)) if retry_after.isdigit() else min(30, 2 ** attempt)
            time.sleep(delay)
        except urllib.error.URLError as exc:
            if attempt == attempts - 1:
                raise RuntimeError("API network request failed after retries") from exc
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError("API request exhausted retries")


def is_source_file(entry: dict) -> bool:
    if entry.get(".tag") != "file" or not entry.get("id") or not entry.get("rev"):
        return False
    suffix = PurePosixPath(entry.get("name", "")).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        return False
    path = str(entry.get("path_lower") or entry.get("path_display") or "").lower()
    # Never re-ingest files produced by the OCR pipeline itself.
    if any(part.startswith("sach_troi_ocr") for part in path.split("/") if part):
        return False
    return True


def list_dropbox_files(token: str, folder: str) -> list[dict]:
    result = request_json(
        f"{DROPBOX_API}/files/list_folder",
        token=token,
        payload={
            "path": folder,
            "recursive": True,
            "include_deleted": False,
            "include_non_downloadable_files": False,
        },
    )
    entries = list(result.get("entries", []))
    while result.get("has_more"):
        cursor = result.get("cursor")
        if not cursor:
            raise RuntimeError("Dropbox pagination returned has_more without a cursor")
        result = request_json(
            f"{DROPBOX_API}/files/list_folder/continue",
            token=token,
            payload={"cursor": cursor},
        )
        entries.extend(result.get("entries", []))
    files = [entry for entry in entries if is_source_file(entry)]
    return sorted(files, key=lambda item: (item.get("path_lower", ""), item.get("rev", "")))


def source_code_for(file_id: str, revision: str) -> str:
    digest = hashlib.sha256(f"{file_id}:{revision}".encode("utf-8")).hexdigest()[:20].upper()
    return f"SRC-DBX-{digest}"


def source_type_for(filename: str) -> str:
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix == ".pdf":
        return "PDF"
    if suffix in {".ppt", ".pptx"}:
        return "Bài giảng"
    if suffix == ".epub":
        return "Sách"
    return "Khác"


def notion_properties(entry: dict, source_folder: str, source_code: str,
                      discovered_at: str) -> dict:
    name = str(entry.get("name") or "Tài liệu chưa có tên")[:1900]
    path = str(entry.get("path_display") or source_folder)[:1900]
    file_id = str(entry["id"])
    revision = str(entry["rev"])
    content_hash = str(entry.get("content_hash") or "")
    size = int(entry.get("size") or 0)
    modified = str(entry.get("server_modified") or "")
    note = (
        "[TỰ ĐỘNG TIẾP NHẬN METADATA — CHƯA ĐỌC NỘI DUNG]\n"
        f"Dropbox file ID: {file_id}\n"
        f"Dropbox revision: {revision}\n"
        f"Dropbox content hash: {content_hash or 'not supplied'}\n"
        f"File size (bytes): {size}\n"
        f"Server modified (UTC): {modified or 'not supplied'}\n"
        f"Discovered (UTC): {discovered_at}\n"
        "This record represents one immutable Dropbox file revision. "
        "No file bytes were downloaded; OCR/extraction, visual verification, "
        "clinical validation, indexing and publication have not run. "
        "Usage rights remain unconfirmed. No learning progress was changed."
    )
    return {
        "Tên tài liệu": {"title": [{"text": {"content": name}}]},
        "Mã nguồn": {"rich_text": [{"text": {"content": source_code}}]},
        "Môn học": {"select": {"name": "Khác"}},
        "Loại nguồn": {"select": {"name": source_type_for(name)}},
        "Số trang đã kiểm chứng": {"number": 0},
        "Trạng thái tiếp nhận": {"select": {"name": "Chưa tiếp nhận"}},
        "Quyền sử dụng": {"select": {"name": "Chưa xác nhận"}},
        "GitHub record": {"url": GITHUB_WORKFLOW},
        "Vị trí bản gốc": {"rich_text": [{"text": {"content": f"Dropbox: {path}"}}]},
        "Ghi chú": {"rich_text": [{"text": {"content": note[:1900]}}]},
    }


def read_all_source_codes(notion_token: str, data_source_id: str) -> set[str]:
    codes: set[str] = set()
    cursor = None
    while True:
        payload = {"page_size": 100}
        if cursor:
            payload["start_cursor"] = cursor
        result = request_json(
            f"{NOTION_API}/data_sources/{data_source_id}/query",
            token=notion_token,
            payload=payload,
            extra_headers={"Notion-Version": NOTION_VERSION},
        )
        for page in result.get("results", []):
            prop = page.get("properties", {}).get("Mã nguồn", {})
            codes.add("".join(item.get("plain_text", "") for item in prop.get("rich_text", [])))
        if not result.get("has_more"):
            return codes
        cursor = result.get("next_cursor")
        if not cursor:
            raise RuntimeError("Notion pagination returned has_more without next_cursor")


def create_source_record(notion_token: str, data_source_id: str, properties: dict) -> None:
    request_json(
        f"{NOTION_API}/pages",
        token=notion_token,
        payload={
            "parent": {"type": "data_source_id", "data_source_id": data_source_id},
            "properties": properties,
        },
        extra_headers={"Notion-Version": NOTION_VERSION},
    )


def run(dry_run: bool = False) -> tuple[int, int]:
    dropbox_token = os.environ["DROPBOX_ACCESS_TOKEN"]
    notion_token = os.environ["NOTION_API_TOKEN"]
    folder = os.environ.get("DROPBOX_SOURCE_FOLDER", DEFAULT_SOURCE_FOLDER)
    data_source_id = os.environ.get("NOTION_DATA_SOURCE_ID", DEFAULT_DATA_SOURCE_ID)

    files = list_dropbox_files(dropbox_token, folder)
    existing = read_all_source_codes(notion_token, data_source_id)
    discovered_at = datetime.now(timezone.utc).isoformat()
    pending = []
    seen_this_run: set[str] = set()
    for entry in files:
        code = source_code_for(str(entry["id"]), str(entry["rev"]))
        if code in seen_this_run:
            raise RuntimeError("Duplicate Dropbox revision identity in one listing")
        seen_this_run.add(code)
        if code not in existing:
            pending.append((entry, code))

    if not dry_run:
        for entry, code in pending:
            create_source_record(
                notion_token, data_source_id,
                notion_properties(entry, folder, code, discovered_at),
            )
            # Stay below Notion's typical request-rate guidance.
            time.sleep(0.35)

    return len(files), len(pending)


def main() -> int:
    dry_run = os.environ.get("DRY_RUN", "false").strip().lower() in {"1", "true", "yes"}
    total, new_records = run(dry_run=dry_run)
    mode = "DRY_RUN" if dry_run else "WRITE"
    print(f"DROPBOX_METADATA_INTAKE_OK mode={mode} supported_files={total} new_revisions={new_records}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"DROPBOX_METADATA_INTAKE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
