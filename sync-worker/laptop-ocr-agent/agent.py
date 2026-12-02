#!/usr/bin/env python3
"""Local, owner-operated OCR worker for the private SÁCH TRỜI intake queue.

No cloud OCR, telemetry, auto-publication, or learning-progress writes.
Requires Python 3.10+, Tesseract (Vietnamese language data), and Poppler for PDFs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

LOG = logging.getLogger("sach-troi-ocr")
MAX_SOURCE_BYTES = 25 * 1024 * 1024
MAX_REPORT_BYTES = 2 * 1024 * 1024
MAX_PAGE_TEXT = 100_000
DEFAULT_BASE_URL = "https://sach-troi-sync.h4grph4ms2.workers.dev"


class AgentError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def natural_page_number(path: Path) -> int:
    match = re.search(r"-(\d+)$", path.stem)
    if not match:
        raise AgentError(f"Cannot determine rendered PDF page number: {path.name}")
    return int(match.group(1))


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class IntakeClient:
    def __init__(self, base_url: str, token: str, timeout: int = 120):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, method: str, path: str, body: bytes | None = None,
                content_type: str | None = None) -> tuple[bytes, dict[str, str]]:
        headers = {
            "Authorization": "Bearer " + self.token,
            "Accept": "application/json",
            "Cache-Control": "no-store",
        }
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return response.read(MAX_REPORT_BYTES + 1), dict(response.headers.items())
        except urllib.error.HTTPError as exc:
            detail = exc.read(4096).decode("utf-8", errors="replace")
            raise AgentError(f"Worker returned HTTP {exc.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AgentError(f"Worker connection failed: {exc}") from None

    def request_json(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = json_bytes(payload) if payload is not None else None
        raw, _ = self.request(method, path, body, "application/json" if body is not None else None)
        if len(raw) > MAX_REPORT_BYTES:
            raise AgentError("Worker JSON response exceeded safety limit")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AgentError("Worker returned invalid JSON") from None
        if not isinstance(result, dict):
            raise AgentError("Worker returned an unexpected JSON shape")
        return result

    def claim(self) -> dict | None:
        payload = self.request_json("GET", "/v1/intake/jobs")
        job = payload.get("job")
        if job is None:
            return None
        if not isinstance(job, dict) or not payload.get("leaseId"):
            raise AgentError("Claim response is missing job or lease")
        return {"job": job, "leaseId": payload["leaseId"]}

    def download(self, job_id: str, lease_id: str, destination: Path, expected_hash: str) -> None:
        query = urllib.parse.urlencode({"leaseId": lease_id})
        raw, headers = self.request("GET", f"/v1/intake/jobs/{job_id}/source?{query}")
        if len(raw) > MAX_SOURCE_BYTES:
            raise AgentError("Downloaded source exceeds 25 MiB")
        actual_hash = hashlib.sha256(raw).hexdigest()
        header_hash = headers.get("x-source-sha256", "")
        if actual_hash != expected_hash or header_hash != expected_hash:
            raise AgentError("Downloaded source SHA-256 does not match the queued source")
        destination.write_bytes(raw)

    def heartbeat(self, job_id: str, lease_id: str) -> None:
        self.request_json("POST", f"/v1/intake/jobs/{job_id}/heartbeat", {"leaseId": lease_id})

    def submit(self, job_id: str, lease_id: str, report: dict) -> dict:
        payload = {"leaseId": lease_id, "report": report}
        encoded = json_bytes(payload)
        if len(encoded) > MAX_REPORT_BYTES:
            raise AgentError("OCR report exceeds the Worker 2 MiB limit; no result was submitted")
        return self.request_json("POST", f"/v1/intake/jobs/{job_id}/result", payload)


class LeaseHeartbeat:
    def __init__(self, client: IntakeClient, job_id: str, lease_id: str, interval: int = 60):
        self.client, self.job_id, self.lease_id = client, job_id, lease_id
        self.interval = interval
        self.stop_event = threading.Event()
        self.failure: list[Exception] = []
        self.thread = threading.Thread(target=self._run, name="intake-lease-heartbeat", daemon=True)

    def _run(self) -> None:
        while not self.stop_event.wait(self.interval):
            try:
                self.client.heartbeat(self.job_id, self.lease_id)
                LOG.debug("Lease renewed for job %s", self.job_id)
            except Exception as exc:  # stop OCR result submission if lease ownership is lost
                self.failure.append(exc)
                LOG.error("Lease renewal failed for job %s: %s", self.job_id, exc)
                self.stop_event.set()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.thread.join(timeout=5)

    def ensure_valid(self) -> None:
        if self.failure:
            raise AgentError("Lease was lost; refusing to submit OCR output") from self.failure[0]


def command_version(command: str, args: list[str]) -> str:
    executable = shutil.which(command) or (command if Path(command).is_file() else None)
    if not executable:
        raise AgentError(f"Required executable not found: {command}")
    try:
        completed = subprocess.run([executable, *args], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AgentError(f"Cannot run {command}: {exc}") from None
    output = (completed.stdout + "\n" + completed.stderr).strip()
    return output.splitlines()[0] if output else f"exit={completed.returncode}"


def tesseract_languages(tesseract: str) -> set[str]:
    executable = shutil.which(tesseract) or (tesseract if Path(tesseract).is_file() else None)
    if not executable:
        raise AgentError(f"Tesseract executable not found: {tesseract}")
    result = subprocess.run([executable, "--list-langs"], capture_output=True, text=True, timeout=20, check=False)
    languages = set(re.findall(r"^[a-zA-Z0-9_]+$", result.stdout, flags=re.MULTILINE))
    if "vie" not in languages:
        raise AgentError("Tesseract Vietnamese language data 'vie' is missing. Install vie.traineddata first.")
    return languages


def pdf_page_count(pdfinfo: str, source: Path) -> int:
    executable = shutil.which(pdfinfo) or (pdfinfo if Path(pdfinfo).is_file() else None)
    if not executable:
        raise AgentError(f"Poppler pdfinfo executable not found: {pdfinfo}")
    result = subprocess.run([executable, str(source)], capture_output=True, text=True, timeout=60, check=False)
    if result.returncode != 0:
        raise AgentError("pdfinfo could not read the uploaded PDF")
    match = re.search(r"^Pages:\s+(\d+)\s*$", result.stdout, flags=re.MULTILINE)
    if not match:
        raise AgentError("Could not determine PDF page count")
    return int(match.group(1))


def render_pages(source: Path, content_type: str, expected_pages: int, work: Path,
                 pdfinfo: str, pdftoppm: str, magick: str) -> list[Path]:
    if content_type == "application/pdf":
        actual_pages = pdf_page_count(pdfinfo, source)
        if actual_pages != expected_pages:
            raise AgentError(f"PDF page count mismatch: queued={expected_pages}, actual={actual_pages}")
        executable = shutil.which(pdftoppm) or (pdftoppm if Path(pdftoppm).is_file() else None)
        if not executable:
            raise AgentError(f"Poppler pdftoppm executable not found: {pdftoppm}")
        prefix = work / "page"
        result = subprocess.run([executable, "-r", "300", "-png", str(source), str(prefix)],
                                capture_output=True, text=True, timeout=600, check=False)
        if result.returncode != 0:
            raise AgentError("pdftoppm failed to render the PDF")
        pages = sorted(work.glob("page-*.png"), key=natural_page_number)
        if len(pages) != expected_pages:
            raise AgentError(f"Rendered page count mismatch: expected={expected_pages}, rendered={len(pages)}")
        return pages
    if expected_pages != 1:
        raise AgentError("Image uploads must have exactly one page")
    if content_type == "image/heic":
        executable = shutil.which(magick) or (magick if Path(magick).is_file() else None)
        if not executable:
            raise AgentError("HEIC conversion needs ImageMagick with HEIC support (magick)")
        output = work / "page-1.png"
        result = subprocess.run([executable, str(source), str(output)], capture_output=True, text=True, timeout=180, check=False)
        if result.returncode != 0 or not output.exists():
            raise AgentError("ImageMagick could not decode this HEIC file")
        return [output]
    return [source]


def run_tesseract(tesseract: str, image: Path, language: str, psm: int) -> str:
    executable = shutil.which(tesseract) or (tesseract if Path(tesseract).is_file() else None)
    if not executable:
        raise AgentError(f"Tesseract executable not found: {tesseract}")
    result = subprocess.run([executable, str(image), "stdout", "-l", language, "--psm", str(psm)],
                            capture_output=True, timeout=300, check=False)
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace")[-1200:]
        raise AgentError("Tesseract OCR failed: " + message)
    text = result.stdout.decode("utf-8", errors="replace").replace("\x00", "").strip()
    if len(text) > MAX_PAGE_TEXT:
        raise AgentError("OCR text for one page exceeded the 100,000-character safety limit")
    return text


def process_job(client: IntakeClient, claimed: dict, args: argparse.Namespace) -> None:
    job, lease_id = claimed["job"], claimed["leaseId"]
    job_id = job.get("id")
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", job_id, re.I):
        raise AgentError("Claimed job has an invalid ID")
    source_hash = job.get("sha256")
    if not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash):
        raise AgentError("Claimed job has an invalid source hash")
    size = job.get("sizeBytes")
    page_count = job.get("pageCount")
    content_type = job.get("contentType")
    if not isinstance(size, int) or not 1 <= size <= MAX_SOURCE_BYTES:
        raise AgentError("Claimed job has an invalid file size")
    if not isinstance(page_count, int) or not 1 <= page_count <= 50:
        raise AgentError("Claimed job has an invalid page count")
    if content_type not in {"application/pdf", "image/jpeg", "image/png", "image/heic"}:
        raise AgentError("Claimed job has an unsupported MIME type")

    with tempfile.TemporaryDirectory(prefix="sach-troi-ocr-") as temp:
        work = Path(temp)
        source = work / ("source.pdf" if content_type == "application/pdf" else
                         "source.heic" if content_type == "image/heic" else
                         "source.jpg" if content_type == "image/jpeg" else "source.png")
        client.download(job_id, lease_id, source, source_hash)
        with LeaseHeartbeat(client, job_id, lease_id, args.heartbeat_seconds) as heartbeat:
            page_images = render_pages(source, content_type, page_count, work,
                                       args.pdfinfo, args.pdftoppm, args.magick)
            pages = []
            for index, image_path in enumerate(page_images, start=1):
                heartbeat.ensure_valid()
                LOG.info("OCR job %s — trang %s/%s", job_id, index, page_count)
                text = run_tesseract(args.tesseract, image_path, args.language, args.psm)
                pages.append({"pageNumber": index, "text": text})
            heartbeat.ensure_valid()
        report = {
            "schemaVersion": 1,
            "sourceSha256": source_hash,
            "engine": "tesseract",
            "engineVersion": command_version(args.tesseract, ["--version"]),
            "languages": args.language,
            "renderDpi": 300 if content_type == "application/pdf" else None,
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "pages": pages,
        }
        result = client.submit(job_id, lease_id, report)
        LOG.info("Job %s submitted; status=%s resultSha256=%s",
                 job_id, result.get("status"), result.get("resultSha256", ""))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local OCR worker for SÁCH TRỜI private intake")
    parser.add_argument("--base-url", default=os.environ.get("SACH_TROI_WORKER_URL", DEFAULT_BASE_URL))
    parser.add_argument("--poll-seconds", type=int, default=20)
    parser.add_argument("--heartbeat-seconds", type=int, default=60)
    parser.add_argument("--once", action="store_true", help="claim at most one job and exit")
    parser.add_argument("--language", default=os.environ.get("SACH_TROI_OCR_LANG", "vie+eng"))
    parser.add_argument("--psm", type=int, default=3)
    parser.add_argument("--tesseract", default=os.environ.get("TESSERACT_CMD", "tesseract"))
    parser.add_argument("--pdfinfo", default=os.environ.get("PDFINFO_CMD", "pdfinfo"))
    parser.add_argument("--pdftoppm", default=os.environ.get("PDFTOPPM_CMD", "pdftoppm"))
    parser.add_argument("--magick", default=os.environ.get("MAGICK_CMD", "magick"))
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("SACH_TROI_OWNER_TOKEN", "").strip()
    if not token:
        LOG.error("Set SACH_TROI_OWNER_TOKEN locally; never paste it into chat or commit it.")
        return 2
    if not args.base_url.startswith("https://"):
        LOG.error("Worker URL must use HTTPS.")
        return 2
    if args.poll_seconds < 5 or not 15 <= args.heartbeat_seconds <= 180:
        LOG.error("Use poll-seconds >= 5 and heartbeat-seconds between 15 and 180.")
        return 2
    try:
        tesseract_languages(args.tesseract)
        LOG.info("Tesseract ready; Vietnamese language data is available.")
        client = IntakeClient(args.base_url, token)
        while True:
            try:
                claimed = client.claim()
                if claimed is None:
                    if args.once:
                        LOG.info("No queued job.")
                        return 0
                    time.sleep(args.poll_seconds)
                    continue
                LOG.info("Claimed private source job %s", claimed["job"].get("id"))
                process_job(client, claimed, args)
            except AgentError as exc:
                LOG.error("%s", exc)
                if args.once:
                    return 1
                time.sleep(args.poll_seconds)
            if args.once:
                return 0
    except AgentError as exc:
        LOG.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        LOG.info("Stopped by owner.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
