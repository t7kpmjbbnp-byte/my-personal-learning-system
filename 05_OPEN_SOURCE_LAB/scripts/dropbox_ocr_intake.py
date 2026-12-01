#!/usr/bin/env python3
"""Upload local SÁCH TRỜI OCR reports to a Notion review queue.

This is intake-only: it never publishes validated knowledge or changes learner
progress. A structural pass means ready for human review, never verified.
"""
from __future__ import annotations
import hashlib, json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

NOTION_API = "https://api.notion.com/v1"
NOTION_VERSION = "2025-09-03"
DEFAULT_QUEUE_PAGE_ID = "4295a63d-7bde-81e1-adfe-c5ebb5ae8be9"
DEFAULT_RESULTS_DIR = r"C:\SACH_TROI_OCR_AUTO\results"
DEFAULT_STATE_FILE = r"C:\SACH_TROI_OCR_AUTO\work\notion_upload_state.json"
MAX_CHILD_BLOCKS = 80
CHUNK_SIZE = 1700

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def quality_gate(text: str) -> dict:
    """Structural screen only; it cannot assess factual or clinical correctness."""
    stripped = text.strip()
    replacements = text.count("\ufffd")
    ratio = replacements / max(1, len(text))
    reasons = []
    if len(stripped) < 80:
        reasons.append("Nội dung quá ngắn để tin cậy")
    if "\x00" in text:
        reasons.append("Có ký tự NUL bất thường")
    if replacements and ratio > 0.01:
        reasons.append("Tỷ lệ ký tự lỗi vượt 1%")
    if len(stripped) >= 80 and len(set(stripped)) <= 4:
        reasons.append("Nội dung có dấu hiệu lặp/ký tự rác")
    return {"status": "manual_review_required" if reasons else "ready_for_human_review",
            "reasons": reasons, "characters": len(text),
            "replacement_characters": replacements, "replacement_ratio": round(ratio, 5),
            "clinical_validation": False, "knowledge_publication": False}

def load_state(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "uploaded": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or not isinstance(data.get("uploaded"), dict):
            raise ValueError("Unsupported state schema")
        return data
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        raise RuntimeError("Upload checkpoint is unreadable; preserve it and inspect manually") from exc

def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)

def notion_request(url: str, token: str, payload: dict, attempts: int = 5) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
               "Notion-Version": NOTION_VERSION}
    for attempt in range(attempts):
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise RuntimeError(f"Notion API failed with HTTP {exc.code}") from exc
            retry = exc.headers.get("Retry-After", "")
            time.sleep(min(60, int(retry)) if retry.isdigit() else min(30, 2 ** attempt))
        except urllib.error.URLError as exc:
            if attempt == attempts - 1:
                raise RuntimeError("Notion network request failed after retries") from exc
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError("Notion API retry limit reached")

def rich_text_block(value: str) -> dict:
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": value}}]}}

def build_children(report_text: str, digest: str, report_name: str, gate: dict) -> list[dict]:
    intro = [
        "Trạng thái: " + gate["status"],
        "Mã SHA-256: " + digest,
        "Tệp báo cáo OCR cục bộ: " + report_name,
        "Thời điểm tiếp nhận UTC: " + datetime.now(timezone.utc).isoformat(),
        "Kiểm tra cấu trúc: " + ("; ".join(gate["reasons"]) if gate["reasons"] else "Không phát hiện lỗi cấu trúc cơ bản"),
        "CẢNH BÁO: OCR thô; chưa xác minh nội dung, nguồn, quyền sử dụng hoặc độ chính xác y khoa. Không xuất bản tri thức và không cập nhật tiến độ học.",
        "----- BẮT ĐẦU NỘI DUNG OCR -----",
    ]
    content = "\n".join(intro) + "\n" + report_text + "\n----- KẾT THÚC NỘI DUNG OCR -----"
    chunks = [content[i:i + CHUNK_SIZE] for i in range(0, len(content), CHUNK_SIZE)]
    if len(chunks) > MAX_CHILD_BLOCKS:
        raise RuntimeError(f"OCR report too large for one Notion page ({len(chunks)} blocks); split manually")
    return [rich_text_block(chunk) for chunk in chunks]

def upload_report(path: Path, token: str, queue_page_id: str, digest: str, gate: dict) -> str:
    report = path.read_text(encoding="utf-8", errors="replace")
    title = f"OCR — {path.stem[:150]} — {digest[:10]}"
    result = notion_request(f"{NOTION_API}/pages", token, {
        "parent": {"type": "page_id", "page_id": queue_page_id},
        "properties": {"title": {"title": [{"type": "text", "text": {"content": title}}]}},
        "children": build_children(report, digest, path.name, gate),
    })
    page_id = result.get("id")
    if not page_id:
        raise RuntimeError("Notion returned no page ID; checkpoint was not advanced")
    return page_id

def run(results_dir: Path, state_file: Path, token: str, queue_page_id: str, dry_run: bool = False) -> tuple[int, int]:
    if not results_dir.exists():
        raise RuntimeError(f"OCR results folder does not exist: {results_dir}")
    state = load_state(state_file)
    reports = sorted(results_dir.glob("*.txt"))
    uploaded = skipped = 0
    for path in reports:
        digest = sha256_file(path)
        key = f"{path.name}:{digest}"
        if key in state["uploaded"]:
            skipped += 1
            continue
        report = path.read_text(encoding="utf-8", errors="replace")
        gate = quality_gate(report)
        if dry_run:
            print(f"DRY_RUN file={path.name} sha256={digest} gate={gate['status']} chars={gate['characters']}")
            uploaded += 1
            continue
        page_id = upload_report(path, token, queue_page_id, digest, gate)
        state["uploaded"][key] = {"page_id": page_id,
            "uploaded_at_utc": datetime.now(timezone.utc).isoformat(), "gate_status": gate["status"]}
        save_state(state_file, state)
        uploaded += 1
        time.sleep(0.4)
    return uploaded, skipped

def main() -> int:
    token = os.environ.get("NOTION_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("NOTION_API_TOKEN is missing; use the Windows DPAPI credential helper")
    results = Path(os.environ.get("SACH_TROI_OCR_RESULTS", DEFAULT_RESULTS_DIR))
    state_file = Path(os.environ.get("SACH_TROI_OCR_STATE", DEFAULT_STATE_FILE))
    queue_id = os.environ.get("NOTION_OCR_QUEUE_PAGE_ID", DEFAULT_QUEUE_PAGE_ID)
    dry_run = os.environ.get("DRY_RUN", "false").strip().lower() in {"1", "true", "yes"}
    done, skipped = run(results, state_file, token, queue_id, dry_run)
    print(f"OCR_NOTION_INTAKE_OK mode={'DRY_RUN' if dry_run else 'WRITE'} reports={done} already_uploaded={skipped}")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"OCR_NOTION_INTAKE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
