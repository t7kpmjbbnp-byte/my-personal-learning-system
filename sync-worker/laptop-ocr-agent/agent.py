#!/usr/bin/env python3
"""Local Windows worker that reuses SÁCH TRỜI Source Engine for private OCR jobs.

No hosted OCR, telemetry, Notion writes, publication, or learner-progress writes.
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
import sys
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
REPO_ROOT = Path(__file__).resolve().parents[2]


class AgentError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AgentError(f"Cannot read Source Engine output {path.name}: {exc}") from None
    if not isinstance(value, dict):
        raise AgentError(f"Source Engine output {path.name} is not a JSON object")
    return value


def read_units(path: Path) -> list[dict]:
    units = []
    try:
        with path.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    raise AgentError(f"Invalid Source Engine JSONL at line {line_number}") from None
                if not isinstance(item, dict):
                    raise AgentError(f"Source Engine unit at line {line_number} is not an object")
                units.append(item)
    except OSError as exc:
        raise AgentError(f"Cannot read Source Engine units: {exc}") from None
    return units


def build_page_report(manifest: dict, units: list[dict], expected_pages: int,
                      source_hash: str) -> tuple[list[dict], dict]:
    if manifest.get("ingestion_status") == "failed":
        raise AgentError("Source Engine marked extraction as failed")
    coverage = manifest.get("coverage")
    if not isinstance(coverage, dict) or coverage.get("expected_units") != expected_pages:
        raise AgentError("Source Engine page count does not match the intake job")
    asset = manifest.get("original_asset")
    if not isinstance(asset, dict) or not isinstance(asset.get("sha256"), str):
        raise AgentError("Source Engine manifest is missing source fingerprint")

    page_text: dict[int, list[str]] = {number: [] for number in range(1, expected_pages + 1)}
    non_text: dict[int, list[str]] = {number: [] for number in range(1, expected_pages + 1)}
    seen_ids: set[str] = set()
    for unit in units:
        unit_id = unit.get("unit_id")
        if not isinstance(unit_id, str) or not unit_id or unit_id in seen_ids:
            raise AgentError("Source Engine produced a missing or duplicate unit_id")
        seen_ids.add(unit_id)
        if unit.get("source_id") != manifest.get("source_id"):
            raise AgentError(f"Source Engine unit {unit_id} belongs to a different source")
        if unit.get("source_version") != asset.get("sha256"):
            raise AgentError(f"Source Engine unit {unit_id} source-version hash mismatch")
        locator = unit.get("locator")
        if not isinstance(locator, dict):
            raise AgentError(f"Source Engine unit {unit_id} has no locator")
        page = locator.get("page")
        if page is None and locator.get("kind") == "image_region":
            page = 1
        if not isinstance(page, int) or not 1 <= page <= expected_pages:
            raise AgentError(f"Source Engine unit {unit_id} has an invalid page locator")
        if unit.get("content_type") == "text":
            text = unit.get("content")
            if not isinstance(text, str):
                raise AgentError(f"Source Engine text unit {unit_id} is not text")
            if text.strip():
                page_text[page].append(f"[{unit_id}]\n{text.strip()}")
        else:
            non_text[page].append(f"{unit_id}:{unit.get('content_type', 'unknown')}")

    pages = []
    for page_number in range(1, expected_pages + 1):
        text = "\n\n".join(page_text[page_number]).strip()
        if len(text) > MAX_PAGE_TEXT:
            raise AgentError(f"Page {page_number} exceeded the Worker text limit")
        if non_text[page_number]:
            marker = "[NEEDS VISUAL REVIEW: " + ", ".join(non_text[page_number]) + "]"
            text = (text + "\n\n" + marker).strip()
        pages.append({"pageNumber": page_number, "text": text})

    extraction_runs = manifest.get("extraction_runs")
    engine_summary = {
        "name": "SACH_TROI_SOURCE_ENGINE",
        "manifestSourceId": manifest.get("source_id"),
        "manifestSourceSha256": asset["sha256"],
        "transportSourceSha256": source_hash,
        "extractionStatus": manifest.get("ingestion_status"),
        "coverage": coverage,
        "metadata": manifest.get("metadata", {}),
        "extractionRuns": extraction_runs if isinstance(extraction_runs, list) else [],
        "nonTextUnitsByPage": {str(k): v for k, v in non_text.items() if v},
        "warning": "OCR/extraction is unverified; figures and tables require comparison with the original.",
    }
    return pages, engine_summary


class IntakeClient:
    def __init__(self, base_url: str, token: str, timeout: int = 120):
        self.base_url, self.token, self.timeout = base_url.rstrip("/"), token, timeout

    def request(self, method: str, path: str, body: bytes | None = None,
                content_type: str | None = None, max_bytes: int = MAX_REPORT_BYTES) -> tuple[bytes, dict[str, str]]:
        headers = {"Authorization": "Bearer " + self.token, "Accept": "application/json",
                   "Cache-Control": "no-store"}
        if content_type:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read(max_bytes + 1), {key.lower(): value for key, value in response.headers.items()}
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
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AgentError("Worker returned invalid JSON") from None
        if not isinstance(value, dict):
            raise AgentError("Worker returned an unexpected JSON shape")
        return value

    def claim(self) -> dict | None:
        response = self.request_json("GET", "/v1/intake/jobs")
        job = response.get("job")
        if job is None:
            return None
        if not isinstance(job, dict) or not response.get("leaseId"):
            raise AgentError("Claim response is missing job or lease")
        return {"job": job, "leaseId": response["leaseId"]}

    def download(self, job_id: str, lease_id: str, destination: Path, expected_hash: str) -> None:
        query = urllib.parse.urlencode({"leaseId": lease_id})
        raw, headers = self.request("GET", f"/v1/intake/jobs/{job_id}/source?{query}", max_bytes=MAX_SOURCE_BYTES)
        if len(raw) > MAX_SOURCE_BYTES:
            raise AgentError("Downloaded source exceeds 25 MiB")
        actual_hash = sha256_bytes(raw)
        if actual_hash != expected_hash or headers.get("x-source-sha256") != expected_hash:
            raise AgentError("Downloaded source SHA-256 mismatch")
        destination.write_bytes(raw)

    def heartbeat(self, job_id: str, lease_id: str) -> None:
        self.request_json("POST", f"/v1/intake/jobs/{job_id}/heartbeat", {"leaseId": lease_id})

    def submit(self, job_id: str, lease_id: str, report: dict) -> dict:
        payload = {"leaseId": lease_id, "report": report}
        if len(json_bytes(payload)) > MAX_REPORT_BYTES:
            raise AgentError("OCR report exceeds Worker 2 MiB limit; refusing truncation")
        return self.request_json("POST", f"/v1/intake/jobs/{job_id}/result", payload)


class LeaseHeartbeat:
    def __init__(self, client: IntakeClient, job_id: str, lease_id: str, interval: int):
        self.client, self.job_id, self.lease_id, self.interval = client, job_id, lease_id, interval
        self.stop_event = threading.Event()
        self.failure: list[Exception] = []
        self.thread = threading.Thread(target=self._run, name="intake-heartbeat", daemon=True)

    def _run(self):
        while not self.stop_event.wait(self.interval):
            try:
                self.client.heartbeat(self.job_id, self.lease_id)
            except Exception as exc:
                self.failure.append(exc)
                LOG.error("Lease renewal failed for job %s: %s", self.job_id, exc)
                self.stop_event.set()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop_event.set()
        self.thread.join(timeout=5)

    def ensure_valid(self):
        if self.failure:
            raise AgentError("Lease lost; refusing to submit OCR output") from self.failure[0]


def find_executable(command: str) -> str:
    executable = shutil.which(command) or (command if Path(command).is_file() else None)
    if not executable:
        raise AgentError(f"Required executable not found: {command}")
    return str(Path(executable).resolve())


def prepare_environment(tesseract: str) -> dict[str, str]:
    env = os.environ.copy()
    executable = find_executable(tesseract)
    env["PATH"] = str(Path(executable).parent) + os.pathsep + env.get("PATH", "")
    return env


def check_tesseract(tesseract: str, env: dict[str, str]) -> str:
    executable = find_executable(tesseract)
    result = subprocess.run([executable, "--list-langs"], capture_output=True, text=True,
                            timeout=20, check=False, env=env)
    if result.returncode != 0 or not re.search(r"^vie$", result.stdout, re.MULTILINE):
        raise AgentError("Tesseract Vietnamese language data 'vie' is missing or unavailable")
    version = subprocess.run([executable, "--version"], capture_output=True, text=True,
                             timeout=20, check=False, env=env)
    return (version.stdout or version.stderr).splitlines()[0]


def convert_heic(source: Path, output: Path, magick: str) -> None:
    executable = find_executable(magick)
    result = subprocess.run([executable, str(source), str(output)], capture_output=True,
                            text=True, timeout=180, check=False)
    if result.returncode != 0 or not output.is_file():
        raise AgentError("ImageMagick could not decode this HEIC image")


def run_source_engine(source: Path, out: Path, language: str, dpi: int,
                      env: dict[str, str]) -> tuple[dict, list[dict]]:
    repo_reader = REPO_ROOT / "04_SOURCE_ENGINE" / "reader.py"
    if not repo_reader.is_file():
        raise AgentError("The repository's 04_SOURCE_ENGINE/reader.py is missing")
    command = [sys.executable, str(repo_reader), str(source), "--out", str(out),
               "--lang", language, "--dpi", str(dpi)]
    result = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True,
                             timeout=900, check=False, env=env)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-2500:]
        raise AgentError("Source Engine failed; job remains unsubmitted: " + detail)
    manifest = read_json(out / "source-manifest.json")
    units_path = out / "source-units.jsonl"
    units = []
    try:
        with units_path.open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                if line.strip():
                    unit = json.loads(line)
                    if not isinstance(unit, dict):
                        raise AgentError(f"Invalid Source Engine unit at line {line_number}")
                    units.append(unit)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AgentError(f"Cannot parse Source Engine units: {exc}") from None
    return manifest, units


def run_review_bridge(out: Path) -> dict:
    bridge = REPO_ROOT / "05_OPEN_SOURCE_LAB" / "scripts" / "source_engine_review_bridge.py"
    if not bridge.is_file():
        raise AgentError("The repository's OCR Review Bridge is missing")
    report_path = out / "source-engine-review.txt"
    command = [
        sys.executable, str(bridge),
        "--manifest", str(out / "source-manifest.json"),
        "--units", str(out / "source-units.jsonl"),
        "--out", str(report_path),
    ]
    result = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True,
                            timeout=120, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-2000:]
        raise AgentError("OCR Review Bridge rejected the extraction: " + detail)
    return read_json(report_path.with_suffix(".review.json"))


def persist_source_engine_artifacts(root: Path, job_id: str, source: Path,
                                    engine_source: Path, engine_out: Path,
                                    manifest: dict, report: dict) -> Path:
    """Keep a private, create-only local handoff for explicit LangGraph import."""
    if not re.fullmatch(r"[0-9a-f-]{36}", job_id, re.I):
        raise AgentError("Cannot persist artifacts for an invalid intake job ID")
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or not root.is_dir():
        raise AgentError("Artifact directory must be a real local directory, not a symlink")
    root = root.resolve(strict=True)
    destination = root / job_id
    try:
        destination.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError:
        raise AgentError(f"Refusing to overwrite existing retained artifacts for job {job_id}") from None

    try:
        if source.is_symlink() or not source.is_file() or engine_source.is_symlink() or not engine_source.is_file():
            raise AgentError("Original upload or Source Engine input is missing or unsafe")
        original_name = "uploaded-original" + source.suffix.lower()
        engine_name = "source-engine-input" + engine_source.suffix.lower()
        shutil.copyfile(source, destination / original_name)
        if source.resolve() == engine_source.resolve():
            engine_name = original_name
        else:
            shutil.copyfile(engine_source, destination / engine_name)
        transport_hash = report.get("sourceSha256")
        manifest_asset = manifest.get("original_asset")
        engine_hash = manifest_asset.get("sha256") if isinstance(manifest_asset, dict) else None
        if hashlib.sha256((destination / original_name).read_bytes()).hexdigest() != transport_hash:
            raise AgentError("Retained original upload SHA-256 mismatch")
        if hashlib.sha256((destination / engine_name).read_bytes()).hexdigest() != engine_hash:
            raise AgentError("Retained Source Engine input SHA-256 mismatch")

        for name in (
            "source-manifest.json",
            "source-units.jsonl",
            "source-engine-review.txt",
            "source-engine-review.review.json",
        ):
            artifact = engine_out / name
            if artifact.is_symlink() or not artifact.is_file():
                raise AgentError(f"Required Source Engine artifact is missing or unsafe: {name}")
            shutil.copyfile(artifact, destination / name)

        (destination / "worker-result.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
        )
        source_id = manifest.get("source_id")
        if not isinstance(source_id, str) or not source_id.startswith("SRC-"):
            raise AgentError("Source Engine manifest has no valid source_id for LangGraph handoff")
        index = {
            "format": "SACH_TROI_LANGGRAPH_LOCAL_HANDOFF_V1",
            "intake_job_id": job_id,
            "source_id": source_id,
            "approval_status": "PENDING_HUMAN",
            "clinical_validation": False,
            "knowledge_publication": False,
            "learner_progress_write": False,
            "original_upload": original_name,
            "source_engine_input": engine_name,
            "manifest": "source-manifest.json",
            "units": "source-units.jsonl",
            "review_report": "source-engine-review.txt",
            "review_summary": "source-engine-review.review.json",
            "worker_result": "worker-result.json",
            "langgraph_bundle_id": "INTAKE-" + job_id,
            "next_step": "Run package_source_bundle.py against this manifest, units and source_engine_input; inspect every evidence unit before human approval and local signing.",
        }
        (destination / "langgraph-import.json").write_text(
            json.dumps(index, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
        )
        return destination
    except Exception:
        # Remove only the newly created, incomplete job folder; never touch an older handoff.
        shutil.rmtree(destination, ignore_errors=True)
        raise


def process_job(client: IntakeClient, claimed: dict, args: argparse.Namespace,
                tesseract_env: dict[str, str], engine_version: str) -> None:
    job, lease_id = claimed["job"], claimed["leaseId"]
    job_id, source_hash = job.get("id"), job.get("sha256")
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", job_id, re.I):
        raise AgentError("Claimed job has an invalid ID")
    if not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash):
        raise AgentError("Claimed job has an invalid SHA-256")
    if not isinstance(job.get("sizeBytes"), int) or not 1 <= job["sizeBytes"] <= MAX_SOURCE_BYTES:
        raise AgentError("Claimed job has an invalid file size")
    page_count, content_type = job.get("pageCount"), job.get("contentType")
    if not isinstance(page_count, int) or not 1 <= page_count <= 50:
        raise AgentError("Claimed job has an invalid page count")
    if content_type not in {"application/pdf", "image/jpeg", "image/png", "image/heic"}:
        raise AgentError("Claimed job has an unsupported MIME type")

    with tempfile.TemporaryDirectory(prefix="sach-troi-ocr-") as temp:
        work = Path(temp)
        source = work / {"application/pdf": "source.pdf", "image/jpeg": "source.jpg",
                         "image/png": "source.png", "image/heic": "source.heic"}[content_type]
        client.download(job_id, lease_id, source, source_hash)
        engine_source = source
        preprocessing = None
        if content_type == "image/heic":
            engine_source = work / "source-converted.png"
            convert_heic(source, engine_source, args.magick)
            preprocessing = "HEIC converted locally to PNG by ImageMagick; original SHA-256 retained separately"
        engine_out = work / "source-engine"
        with LeaseHeartbeat(client, job_id, lease_id, args.heartbeat_seconds) as heartbeat:
            manifest, units = run_source_engine(engine_source, engine_out, args.language, args.dpi, tesseract_env)
            heartbeat.ensure_valid()
            bridge_summary = run_review_bridge(engine_out)
            pages, engine_metadata = build_page_report(manifest, units, page_count, source_hash)
            engine_metadata["reviewBridge"] = bridge_summary
            heartbeat.ensure_valid()
            report = {
                "schemaVersion": 1,
                "sourceSha256": source_hash,
                "engine": "sach-troi-source-engine",
                "engineVersion": engine_version,
                "languages": args.language,
                "renderDpi": args.dpi if content_type == "application/pdf" else None,
                "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "sourceEngine": engine_metadata,
                "preprocessing": preprocessing,
                "pages": pages,
            }
            result = client.submit(job_id, lease_id, report)
        LOG.info("Job %s submitted; status=%s resultSha256=%s",
                 job_id, result.get("status"), result.get("resultSha256", ""))
        if args.artifact_dir:
            retained = persist_source_engine_artifacts(
                Path(args.artifact_dir), job_id, source, engine_source,
                engine_out, manifest, report
            )
            LOG.info("Private Source Engine handoff retained at %s; approval remains PENDING_HUMAN", retained)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local Source Engine worker for SÁCH TRỜI private intake")
    parser.add_argument("--base-url", default=os.environ.get("SACH_TROI_WORKER_URL", DEFAULT_BASE_URL))
    parser.add_argument("--poll-seconds", type=int, default=20)
    parser.add_argument("--heartbeat-seconds", type=int, default=60)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--artifact-dir", default=os.environ.get("SACH_TROI_SOURCE_ARTIFACT_DIR"), help="Optional private local directory to retain successful OCR outputs for explicit LangGraph import; omitted means temporary files are removed as before.")
    parser.add_argument("--language", default=os.environ.get("SACH_TROI_OCR_LANG", "vie+eng"))
    parser.add_argument("--dpi", type=int, default=220)
    parser.add_argument("--tesseract", default=os.environ.get("TESSERACT_CMD", "tesseract"))
    parser.add_argument("--magick", default=os.environ.get("MAGICK_CMD", "magick"))
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level),
                        format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("SACH_TROI_AGENT_TOKEN", "").strip()
    if not token:
        LOG.error("Set SACH_TROI_AGENT_TOKEN locally using the one-time iPhone pairing flow; never paste it into chat or commit it.")
        return 2
    if not args.base_url.startswith("https://"):
        LOG.error("Worker URL must use HTTPS.")
        return 2
    if args.poll_seconds < 5 or not 15 <= args.heartbeat_seconds <= 180:
        LOG.error("Use poll-seconds >= 5 and heartbeat-seconds between 15 and 180.")
        return 2
    if not 150 <= args.dpi <= 400:
        LOG.error("Use a render DPI between 150 and 400.")
        return 2
    try:
        env = prepare_environment(args.tesseract)
        engine_version = check_tesseract(args.tesseract, env)
        LOG.info("Local Source Engine ready; %s; Vietnamese OCR enabled.", engine_version)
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
                process_job(client, claimed, args, env, engine_version)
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
