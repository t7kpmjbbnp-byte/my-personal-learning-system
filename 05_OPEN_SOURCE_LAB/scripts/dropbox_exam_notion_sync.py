#!/usr/bin/env python3
"""Upsert a safe OCR intake record in the SÁCH TRỜI Notion source registry.

This script stores metadata only. It never uploads extracted exam text, verifies
clinical content, indexes/publishes questions, or writes study progress.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

NOTION_TOKEN = os.environ["NOTION_API_TOKEN"]
NOTION_VERSION = "2025-09-03"
DATA_SOURCE_ID = os.environ.get(
    "NOTION_DATA_SOURCE_ID", "4255a63d-7bde-81bb-8353-000b29d63cf3"
)
SOURCE_CODE = os.environ["NOTION_SOURCE_CODE"]
SOURCE_TITLE = os.environ["NOTION_SOURCE_TITLE"]
SUBJECT = os.environ.get("NOTION_SUBJECT", "Nội khoa")
SOURCE_TYPE = os.environ.get("NOTION_SOURCE_TYPE", "PDF")
INTAKE_STATUS = os.environ.get("NOTION_INTAKE_STATUS", "Đang kiểm chứng")
RIGHTS_STATUS = "Chưa xác nhận"
SOURCE_FOLDER = os.environ.get("DROPBOX_SOURCE_FOLDER", "/File Ảnh Đề Nội")
OCR_FOLDER = os.environ.get("DROPBOX_DEST_FOLDER", "/SACH_TROI_OCR")
DROPBOX_TOKEN = os.environ["DROPBOX_ACCESS_TOKEN"]
GITHUB_RECORD = os.environ.get(
    "GITHUB_RECORD",
    "https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/workflows/private-dropbox-exam-ocr.yml",
)
AUTO_NOTE_MARKER = "[TỰ ĐỘNG OCR — KHÔNG PHẢI KIỂM DUYỆT]"


def http_json(url: str, *, token: str, payload: dict | None = None,
              headers_extra: dict | None = None, method: str = "POST") -> dict:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    headers.update(headers_extra or {})
    for attempt in range(5):
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:800]
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 4:
                raise RuntimeError(f"API HTTP {exc.code}: {detail}") from exc
            retry_after = exc.headers.get("Retry-After", "")
            delay = min(60, int(retry_after)) if retry_after.isdigit() else 2 ** attempt
            print(f"Transient API HTTP {exc.code}; retry {attempt + 1}/4 after {delay}s")
            time.sleep(delay)
        except urllib.error.URLError as exc:
            if attempt == 4:
                raise RuntimeError(f"API network error after retries: {exc}") from exc
            time.sleep(2 ** attempt)
    raise RuntimeError("API request exhausted retries")


def dropbox_download(path: str) -> dict:
    arg = json.dumps({"path": path}, separators=(",", ":"))
    req = urllib.request.Request(
        "https://content.dropboxapi.com/2/files/download",
        data=b"",
        headers={
            "Authorization": f"Bearer {DROPBOX_TOKEN}",
            "Dropbox-API-Arg": arg,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as response:
        return json.loads(response.read())


def rich_text_value(prop: dict) -> str:
    return "".join(item.get("plain_text", "") for item in prop.get("rich_text", []))


def make_properties(page_count: int, image_count: int, extracted_at: str,
                    existing_note: str = "") -> dict:
    machine_note = (
        f"{AUTO_NOTE_MARKER}\n"
        f"Lần đồng bộ OCR gần nhất (UTC): {extracted_at}. "
        f"Số ảnh trong manifest: {image_count}; tổng số trang OCR: {page_count}. "
        f"Thư mục ảnh gốc: {SOURCE_FOLDER}; thư mục kết quả OCR: {OCR_FOLDER}. "
        "OCR chỉ là trích xuất sơ bộ; chưa kiểm chứng trực quan/kiến thức. "
        "Số trang đã kiểm chứng = 0; quyền sử dụng chưa xác nhận. "
        "Không index/publish, không tạo câu hỏi chính thức và không ghi tiến trình học."
    )
    manual_note = existing_note.split(AUTO_NOTE_MARKER, 1)[0].rstrip()
    combined = (manual_note + "\n\n" + machine_note).strip() if manual_note else machine_note
    # Notion rich_text text content has a 2,000-character per-item limit.
    combined = combined[:1950]
    return {
        "Tên tài liệu": {"title": [{"text": {"content": SOURCE_TITLE[:2000]}}]},
        "Mã nguồn": {"rich_text": [{"text": {"content": SOURCE_CODE[:2000]}}]},
        "Môn học": {"select": {"name": SUBJECT}},
        "Loại nguồn": {"select": {"name": SOURCE_TYPE}},
        "Số trang": {"number": page_count},
        "Số trang đã kiểm chứng": {"number": 0},
        "Trạng thái tiếp nhận": {"select": {"name": INTAKE_STATUS}},
        "Quyền sử dụng": {"select": {"name": RIGHTS_STATUS}},
        "GitHub record": {"url": GITHUB_RECORD},
        "Vị trí bản gốc": {"rich_text": [{"text": {"content": f"Dropbox: {SOURCE_FOLDER}"[:2000]}}]},
        "Ghi chú": {"rich_text": [{"text": {"content": combined}}]},
    }


def main() -> int:
    manifest = dropbox_download(f"{OCR_FOLDER}/manifest.json")
    entries = manifest.get("sources", [])
    if not entries:
        raise RuntimeError("OCR manifest is empty; refusing to create a Notion record")
    image_count = len(entries)
    page_count = sum(int(item.get("page_count") or 0) for item in entries)
    extracted_at = datetime.now(timezone.utc).isoformat()

    api_headers = {"Notion-Version": NOTION_VERSION}
    query = http_json(
        f"https://api.notion.com/v1/data_sources/{DATA_SOURCE_ID}/query",
        token=NOTION_TOKEN,
        payload={
            "filter": {
                "property": "Mã nguồn",
                "rich_text": {"equals": SOURCE_CODE},
            },
            "page_size": 10,
        },
        headers_extra=api_headers,
    )
    matches = query.get("results", [])
    if len(matches) > 1:
        raise RuntimeError(
            f"Found {len(matches)} Notion records for Mã nguồn {SOURCE_CODE}; "
            "refusing an ambiguous update"
        )

    existing_note = ""
    if matches:
        page = matches[0]
        existing_note = rich_text_value(page.get("properties", {}).get("Ghi chú", {}))
        properties = make_properties(page_count, image_count, extracted_at, existing_note)
        http_json(
            f"https://api.notion.com/v1/pages/{page['id']}",
            token=NOTION_TOKEN,
            payload={"properties": properties},
            headers_extra=api_headers,
            method="PATCH",
        )
        action = "updated"
    else:
        properties = make_properties(page_count, image_count, extracted_at)
        http_json(
            "https://api.notion.com/v1/pages",
            token=NOTION_TOKEN,
            payload={
                "parent": {"type": "data_source_id", "data_source_id": DATA_SOURCE_ID},
                "properties": properties,
            },
            headers_extra=api_headers,
        )
        action = "created"

    # Log metadata only; never print OCR text, tokens, or raw API responses.
    print(
        f"NOTION_INTAKE_OK action={action} code={SOURCE_CODE} "
        f"images={image_count} pages={page_count} "
        f"status={INTAKE_STATUS} verified_pages=0 indexed=false published=false"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"NOTION_INTAKE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
