#!/usr/bin/env python3
"""Private Dropbox -> Docling image OCR bridge. Never logs extracted exam text."""
from __future__ import annotations
import json, os, sys, tempfile, time, urllib.request, urllib.error, subprocess
from datetime import datetime, timezone
from pathlib import PurePosixPath
from docling.document_converter import DocumentConverter

API = "https://api.dropboxapi.com/2"
CONTENT = "https://content.dropboxapi.com/2"
TOKEN = os.environ["DROPBOX_ACCESS_TOKEN"]
SOURCE_FOLDER = os.environ.get("DROPBOX_SOURCE_FOLDER", "/File Ảnh Đề Nội")
DEST_FOLDER = os.environ.get("DROPBOX_DEST_FOLDER", "/SACH_TROI_OCR")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}

def request(url: str, *, data: bytes, headers: dict) -> bytes:
    # Retry transient network/API failures; never retry authorization or validation errors.
    for attempt in range(5):
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:1000]
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 4:
                raise RuntimeError(f"Dropbox API HTTP {exc.code}: {detail}") from exc
            retry_after = exc.headers.get("Retry-After")
            delay = min(60, int(retry_after)) if retry_after and retry_after.isdigit() else min(30, 2 ** attempt)
            print(f"Transient Dropbox HTTP {exc.code}; retry {attempt + 1}/4 after {delay}s")
            time.sleep(delay)
        except urllib.error.URLError as exc:
            if attempt == 4:
                raise RuntimeError(f"Dropbox network error after retries: {exc}") from exc
            delay = min(30, 2 ** attempt)
            print(f"Transient network error; retry {attempt + 1}/4 after {delay}s")
            time.sleep(delay)
    raise RuntimeError("Dropbox request exhausted retry attempts")

def api(path: str, payload: dict) -> dict:
    raw = request(API + path, data=json.dumps(payload).encode(),
                  headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    return json.loads(raw)

def list_images() -> list[dict]:
    result = api("/files/list_folder", {"path": SOURCE_FOLDER, "recursive": False, "include_deleted": False})
    entries = result.get("entries", [])
    while result.get("has_more"):
        result = api("/files/list_folder/continue", {"cursor": result["cursor"]})
        entries.extend(result.get("entries", []))
    return sorted([x for x in entries if x.get(".tag") == "file" and
                   PurePosixPath(x["name"]).suffix.lower() in IMAGE_EXTS],
                  key=lambda x: x["name"])

def download(entry: dict) -> bytes:
    arg = json.dumps({"path": entry["id"]}, separators=(",", ":"))
    return request(CONTENT + "/files/download", data=b"", headers={
        "Authorization": f"Bearer {TOKEN}", "Dropbox-API-Arg": arg})

def ensure_destination() -> None:
    try:
        api("/files/create_folder_v2", {"path": DEST_FOLDER, "autorename": False})
    except RuntimeError as exc:
        if "conflict" not in str(exc).lower():
            raise

def upload(path: str, body: bytes) -> None:
    arg = json.dumps({"path": path, "mode": "overwrite", "autorename": False,
                      "mute": True}, separators=(",", ":"))
    request(CONTENT + "/files/upload", data=body, headers={
        "Authorization": f"Bearer {TOKEN}", "Dropbox-API-Arg": arg,
        "Content-Type": "application/octet-stream"})

def main() -> int:
    entries = list_images()
    if not entries:
        raise RuntimeError(f"No supported raster images found in {SOURCE_FOLDER}")
    ensure_destination()
    converter = DocumentConverter()
    manifest = []
    pdf_pages = []
    for entry in entries:
        source = download(entry)
        suffix = PurePosixPath(entry["name"]).suffix.lower()
        with tempfile.NamedTemporaryFile(prefix="sach-troi-", suffix=suffix) as temporary:
            temporary.write(source)
            temporary.flush()
            result = converter.convert(temporary.name)
            # Independent second OCR engine; output is private and never printed to Actions logs.
            tess = subprocess.run(["tesseract", temporary.name, "stdout", "-l", "vie+eng", "--psm", "3"],
                                  capture_output=True, text=True, check=False)
            if tess.returncode != 0:
                raise RuntimeError(f"Tesseract failed for {entry['name']}: {tess.stderr[-500:]}")
            tsv = subprocess.run(["tesseract", temporary.name, "stdout", "-l", "vie+eng", "--psm", "3", "tsv"],
                                 capture_output=True, text=True, check=False)
            if tsv.returncode != 0:
                raise RuntimeError(f"Tesseract TSV failed for {entry['name']}: {tsv.stderr[-500:]}")
            from PIL import Image
            page_image = Image.open(temporary.name).convert("RGB")
            pdf_pages.append(page_image.copy())
        doc = result.document
        markdown = doc.export_to_markdown()
        structured = {
            "format": "SACH_TROI_EXAM_OCR_V1",
            "source": {"name": entry["name"], "path": entry["path_display"],
                       "id": entry["id"], "size": entry.get("size"),
                       "rev": entry.get("rev"), "content_hash": entry.get("content_hash")},
            "extracted_at_utc": datetime.now(timezone.utc).isoformat(),
            "parser": "docling", "parser_version": "2.154.0",
            "review_status": "pending-human-review",
            "clinical_validation": False, "indexed": False, "published": False,
            "page_count": len(getattr(doc, "pages", {})),
            "markdown": markdown, "structured_document": doc.export_to_dict()
        }
        stem = PurePosixPath(entry["name"]).stem
        upload(f"{DEST_FOLDER}/{stem}.md", markdown.encode("utf-8"))
        upload(f"{DEST_FOLDER}/{stem}.tesseract.txt", tess.stdout.encode("utf-8"))
        upload(f"{DEST_FOLDER}/{stem}.tesseract.tsv", tsv.stdout.encode("utf-8"))
        upload(f"{DEST_FOLDER}/{stem}.json",
               json.dumps(structured, ensure_ascii=False, indent=2).encode("utf-8"))
        manifest.append({"source_name": entry["name"], "status": "ocr_uploaded",
                         "markdown": f"{DEST_FOLDER}/{stem}.md",
                         "json": f"{DEST_FOLDER}/{stem}.json",
                         "tesseract_text": f"{DEST_FOLDER}/{stem}.tesseract.txt",
                         "tesseract_tsv": f"{DEST_FOLDER}/{stem}.tesseract.tsv",
                         "page_count": structured["page_count"]})
        print(f"OCR_OK {entry['name']} pages={structured['page_count']} (text withheld)")
    if pdf_pages:
        with tempfile.NamedTemporaryFile(prefix="sach-troi-exam-", suffix=".pdf") as pdf_file:
            pdf_pages[0].save(pdf_file.name, "PDF", save_all=True, append_images=pdf_pages[1:], resolution=180.0)
            pdf_file.seek(0)
            upload(f"{DEST_FOLDER}/De_thi_noi_co_so_2_ma_210_gop_5_trang.pdf", pdf_file.read())
    upload(f"{DEST_FOLDER}/manifest.json",
           json.dumps({"format":"SACH_TROI_OCR_MANIFEST_V1","sources":manifest},
                      ensure_ascii=False, indent=2).encode("utf-8"))
    print(f"COMPLETE: {len(manifest)} images processed by Docling + Tesseract; combined PDF and OCR text/TSV saved privately to {DEST_FOLDER}.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"INGESTION_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
