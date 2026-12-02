#!/usr/bin/env python3
"""Upload exactly one local SÁCH TRỜI OCR report to a Notion human-review queue.

Intake only: no clinical validation, knowledge publication, or learner progress writes.
The quality gate is a conservative triage screen, never an OCR accuracy assessment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2025-09-03"
DEFAULT_QUEUE_PAGE_ID = "4295a63d-7bde-81e1-adfe-c5ebb5ae8be9"
DEFAULT_RESULTS_DIR = r"C:\SACH_TROI_OCR_AUTO\results"
DEFAULT_STATE_FILE = r"C:\SACH_TROI_OCR_AUTO\work\notion_upload_state.json"
MAX_CHILD_BLOCKS = 80
CHUNK_SIZE = 1700

BLOCKED_STATUSES = {"EMPTY", "TEST_DATA", "CORRUPT_NOISY"}
MOJIBAKE_MARKERS = ("Ã", "Â", "á»", "áº", "Ä", "Æ", "â€")
WATCHER_TEST_RE = re.compile(r"SACH\s*TROI\s+WATCHER\s+TEST", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def quality_gate(text: str) -> dict:
    """Classify obvious intake hazards without claiming OCR/medical correctness.

    READY_FOR_HUMAN_REVIEW means only that basic structural checks passed.
    It is not APPROVED and must never be treated as clinically verified.
    """
    stripped = text.strip()
    reasons: list[str] = []
    replacement_count = text.count("\ufffd")
    replacement_ratio = replacement_count / max(1, len(text))
    control_count = sum(
        1 for char in text
        if ord(char) < 32 and char not in "\n\r\t"
    )
    control_ratio = control_count / max(1, len(text))
    mojibake_hits = sum(text.count(marker) for marker in MOJIBAKE_MARKERS)
    repeated_run = bool(re.search(r"(.)\1{7,}", text))
    alnum_ratio = (
        sum(1 for char in stripped if char.isalnum()) / max(1, len(stripped))
    )

    if not stripped:
        return {
            "status": "EMPTY",
            "reasons": ["Tệp không có nội dung văn bản"],
            "characters": 0,
            "replacement_characters": replacement_count,
            "replacement_ratio": round(replacement_ratio, 5),
            "mojibake_marker_count": mojibake_hits,
            "control_character_count": control_count,
            "clinical_validation": False,
            "human_review_required": True,
        }

    if WATCHER_TEST_RE.search(stripped):
        reasons.append("Phát hiện chuỗi dữ liệu thử nghiệm SÁCH TRỜI WATCHER")
        status = "TEST_DATA"
    elif (
        replacement_ratio > 0.01
        or control_ratio > 0.01
        or (len(stripped) >= 80 and alnum_ratio < 0.30)
        or (len(stripped) >= 80 and len(set(stripped)) <= 4)
        or repeated_run
    ):
        if replacement_ratio > 0.01:
            reasons.append("Tỷ lệ ký tự thay thế U+FFFD vượt 1%")
        if control_ratio > 0.01:
            reasons.append("Có quá nhiều ký tự điều khiển bất thường")
        if len(stripped) >= 80 and alnum_ratio < 0.30:
            reasons.append("Tỷ lệ chữ/số quá thấp, có dấu hiệu OCR nhiễu")
        if len(stripped) >= 80 and len(set(stripped)) <= 4:
            reasons.append("Nội dung lặp quá ít ký tự khác nhau")
        if repeated_run:
            reasons.append("Có chuỗi ký tự lặp bất thường")
        status = "CORRUPT_NOISY"
    else:
        if len(stripped) < 300:
            reasons.append("Đoạn OCR ngắn; cần đối chiếu ảnh gốc")
        if mojibake_hits:
            reasons.append(
                "Có dấu hiệu mojibake/mã hóa sai; cần kiểm tra cách đọc UTF-8 và ảnh gốc"
            )
        status = "REVIEW" if reasons else "READY_FOR_HUMAN_REVIEW"

    return {
        "status": status,
        "reasons": reasons,
        "characters": len(stripped),
        "replacement_characters": replacement_count,
        "replacement_ratio": round(replacement_ratio, 5),
        "mojibake_marker_count": mojibake_hits,
        "control_character_count": control_count,
        "alphanumeric_ratio": round(alnum_ratio, 5),
        "clinical_validation": False,
        "human_review_required": True,
        "approval_status": "PENDING_HUMAN",
    }


def load_state(path: Path) -> dict:
    """Read v1 checkpoints safely and expose the v2 audit structure in memory."""
    if not path.exists():
        return {"version": 2, "uploaded": {}, "records": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("State root must be an object")
        version = data.get("version")
        if version == 1 and isinstance(data.get("uploaded"), dict):
            uploaded = data["uploaded"]
            records = {
                key: {
                    **value,
                    "status": "UPLOADED",
                    "approval_status": "PENDING_HUMAN",
                }
                for key, value in uploaded.items()
                if isinstance(value, dict)
            }
            return {"version": 2, "uploaded": uploaded, "records": records}
        if (
            version != 2
            or not isinstance(data.get("uploaded"), dict)
            or not isinstance(data.get("records"), dict)
        ):
            raise ValueError("Unsupported state schema")
        return data
    except (json.JSONDecodeError, OSError, ValueError, TypeError) as exc:
        raise RuntimeError(
            "Upload checkpoint is unreadable; preserve it and inspect manually"
        ) from exc


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def notion_request(
    url: str,
    token: str,
    payload: dict | None = None,
    method: str = "POST",
    attempts: int = 5,
) -> dict:
    body = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None else None
    )
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Notion-Version": NOTION_VERSION,
    }
    for attempt in range(attempts):
        request = urllib.request.Request(
            url, data=body, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise RuntimeError(
                    f"Notion API failed with HTTP {exc.code}"
                ) from exc
            retry = exc.headers.get("Retry-After", "")
            time.sleep(
                min(60, int(retry)) if retry.isdigit()
                else min(30, 2 ** attempt)
            )
        except urllib.error.URLError as exc:
            if attempt == attempts - 1:
                raise RuntimeError(
                    "Notion network request failed after retries"
                ) from exc
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError("Notion API retry limit reached")


def rich_text_block(value: str) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
            "rich_text": [{"type": "text", "text": {"content": value}}]
        },
    }


def build_content(
    report_text: str, digest: str, report_name: str, gate: dict
) -> str:
    intro = [
        "Trạng thái kiểm tra OCR: " + gate["status"],
        "Mã SHA-256: " + digest,
        "Tệp báo cáo OCR cục bộ: " + report_name,
        "Thời điểm tiếp nhận UTC: " + datetime.now(timezone.utc).isoformat(),
        "Lý do kiểm tra: " + (
            "; ".join(gate["reasons"])
            if gate["reasons"] else "Không phát hiện lỗi cấu trúc cơ bản"
        ),
        "Phê duyệt nội dung: PENDING_HUMAN",
        "CẢNH BÁO: OCR thô; chưa xác minh nội dung, nguồn, quyền sử dụng hoặc độ chính xác y khoa. Không xuất bản tri thức và không cập nhật tiến độ học.",
        "----- BẮT ĐẦU NỘI DUNG OCR -----",
    ]
    return (
        "\n".join(intro) + "\n" + report_text
        + "\n----- KẾT THÚC NỘI DUNG OCR -----"
    )


def content_chunks(content: str) -> list[str]:
    chunks = [
        content[i:i + CHUNK_SIZE]
        for i in range(0, len(content), CHUNK_SIZE)
    ]
    if len(chunks) > MAX_CHILD_BLOCKS:
        raise RuntimeError(
            f"OCR report too large for one Notion page ({len(chunks)} blocks); split manually"
        )
    return chunks


def read_page_text(page_id: str, token: str) -> list[str]:
    url = f"{NOTION_API}/blocks/{page_id}/children?page_size=100"
    result = notion_request(url, token, method="GET")
    if result.get("has_more"):
        raise RuntimeError(
            "Notion page exceeds read-back limit; verification stopped"
        )
    values = []
    for block in result.get("results", []):
        kind = block.get("type")
        rich = block.get(kind, {}).get("rich_text", []) if kind else []
        values.extend(
            item.get("plain_text", item.get("text", {}).get("content", ""))
            for item in rich
        )
    return values


def find_existing_page(
    queue_page_id: str, digest: str, token: str
) -> str | None:
    cursor = None
    while True:
        query = {"page_size": 100}
        if cursor:
            query["start_cursor"] = cursor
        url = (
            f"{NOTION_API}/blocks/{queue_page_id}/children?"
            f"{urllib.parse.urlencode(query)}"
        )
        result = notion_request(url, token, method="GET")
        for block in result.get("results", []):
            if block.get("type") != "child_page":
                continue
            title = block.get("child_page", {}).get("title", "")
            if digest in title:
                return block.get("id")
        if not result.get("has_more"):
            return None
        cursor = result.get("next_cursor")
        if not cursor:
            raise RuntimeError(
                "Notion pagination returned has_more without a cursor"
            )


def upload_report(
    path: Path, token: str, queue_page_id: str, digest: str, gate: dict
) -> str:
    report = path.read_text(encoding="utf-8", errors="replace")
    title = f"OCR — {path.stem[:100]} — SHA256 {digest}"
    chunks = content_chunks(
        build_content(report, digest, path.name, gate)
    )
    expected = chunks
    # Re-check before each create attempt to recover a lost create response.
    last_error = None
    for attempt in range(5):
        existing = find_existing_page(queue_page_id, digest, token)
        if existing:
            page_id = existing
            break
        try:
            result = notion_request(
                f"{NOTION_API}/pages",
                token,
                {
                    "parent": {"type": "page_id", "page_id": queue_page_id},
                    "properties": {
                        "title": {
                            "title": [{
                                "type": "text",
                                "text": {"content": title},
                            }]
                        }
                    },
                    "children": [rich_text_block(chunk) for chunk in chunks],
                },
                method="POST",
                attempts=1,
            )
            page_id = result.get("id")
            if not page_id:
                raise RuntimeError(
                    "Notion returned no page ID; checkpoint was not advanced"
                )
            break
        except Exception as exc:
            last_error = exc
            if attempt == 4:
                raise
            time.sleep(min(20, 2 ** attempt))
    else:
        raise RuntimeError(
            "Could not create or recover Notion page"
        ) from last_error

    actual = read_page_text(page_id, token)
    if actual != expected:
        raise RuntimeError(
            f"Notion read-back mismatch for page {page_id}; checkpoint was not advanced"
        )
    return page_id


def resolve_selected_file(results_dir: Path, selected_file: str) -> Path:
    if not selected_file or Path(selected_file).name != selected_file:
        raise RuntimeError("--file must be a filename only, not a path")
    if Path(selected_file).suffix.lower() != ".txt":
        raise RuntimeError("Only one .txt OCR report can be selected")
    if selected_file.lower().startswith("region_"):
        raise RuntimeError(
            "region_*.txt files are intermediate OCR fragments, not final reports; "
            "assemble and review the complete report before Notion intake"
        )
    root = results_dir.resolve()
    candidate = (root / selected_file).resolve()
    if candidate.parent != root or not candidate.is_file():
        raise RuntimeError(
            f"Selected OCR report does not exist directly in results: {selected_file}"
        )
    return candidate


def run(
    results_dir: Path,
    state_file: Path,
    token: str,
    queue_page_id: str,
    dry_run: bool = False,
    selected_file: str | None = None,
) -> tuple[int, int]:
    if not results_dir.exists():
        raise RuntimeError(f"OCR results folder does not exist: {results_dir}")
    if not selected_file:
        raise RuntimeError(
            "A single --file selection is mandatory; bulk intake is disabled"
        )
    path = resolve_selected_file(results_dir, selected_file)
    state = load_state(state_file)
    digest = sha256_file(path)
    key = f"{path.name}:{digest}"
    if key in state["uploaded"]:
        print(f"ALREADY_UPLOADED file={path.name} sha256={digest}")
        return 0, 1

    report = path.read_text(encoding="utf-8", errors="replace")
    gate = quality_gate(report)

    if gate["status"] in BLOCKED_STATUSES:
        print(
            f"BLOCKED file={path.name} sha256={digest} "
            f"status={gate['status']} reasons={' | '.join(gate['reasons'])}"
        )
        return 0, 1

    if dry_run:
        print(
            f"DRY_RUN file={path.name} sha256={digest} "
            f"status={gate['status']} chars={gate['characters']} "
            f"human_review_required=true"
        )
        return 1, 0

    if not token.strip():
        raise RuntimeError(
            "NOTION_API_TOKEN is missing; use the Windows DPAPI credential helper"
        )

    page_id = upload_report(path, token, queue_page_id, digest, gate)
    uploaded_at = datetime.now(timezone.utc).isoformat()
    record = {
        "status": "UPLOADED",
        "quality_status": gate["status"],
        "approval_status": "PENDING_HUMAN",
        "page_id": page_id,
        "uploaded_at_utc": uploaded_at,
        "sha256": digest,
        "source_file": path.name,
        "quality_reasons": gate["reasons"],
        "clinical_validation": False,
        "knowledge_publication": False,
    }
    state["records"][key] = record
    state["uploaded"][key] = {
        "page_id": page_id,
        "uploaded_at_utc": uploaded_at,
        "gate_status": gate["status"],
    }
    state["version"] = 2
    save_state(state_file, state)
    print(
        f"READBACK_VERIFIED file={path.name} sha256={digest} "
        f"page_id={page_id} status=UPLOADED approval=PENDING_HUMAN"
    )
    return 1, 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely intake exactly one OCR report"
    )
    parser.add_argument(
        "--file",
        required=True,
        help="Exact .txt filename inside the final OCR results folder",
    )
    args = parser.parse_args()
    dry_run = (
        os.environ.get("DRY_RUN", "false").strip().lower()
        in {"1", "true", "yes"}
    )
    token = os.environ.get("NOTION_API_TOKEN", "").strip()
    if not dry_run and not token:
        raise RuntimeError(
            "NOTION_API_TOKEN is missing; use the Windows DPAPI credential helper"
        )
    results = Path(
        os.environ.get("SACH_TROI_OCR_RESULTS", DEFAULT_RESULTS_DIR)
    )
    state_file = Path(
        os.environ.get("SACH_TROI_OCR_STATE", DEFAULT_STATE_FILE)
    )
    queue_id = os.environ.get(
        "NOTION_OCR_QUEUE_PAGE_ID", DEFAULT_QUEUE_PAGE_ID
    )
    done, skipped = run(
        results, state_file, token, queue_id, dry_run, args.file
    )
    print(
        f"OCR_NOTION_INTAKE_OK mode={'DRY_RUN' if dry_run else 'WRITE'} "
        f"reports={done} skipped_or_blocked={skipped}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(
            f"OCR_NOTION_INTAKE_FAILED: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        raise
