"""Package local Source Engine output as a PENDING_HUMAN LangGraph bundle.

This command never approves content or signs reviewer attestations. It verifies the
original source hash, validates provenance, and writes sidecar + units + an unsigned
attestation template without overwriting existing files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

BUNDLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


def read_manifest(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read Source Engine manifest: {exc}") from None
    if not isinstance(value, dict):
        raise ValueError("Source Engine manifest must be a JSON object")
    return value


def read_units(path: Path) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        with path.open("r", encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    unit = json.loads(line)
                except json.JSONDecodeError:
                    raise ValueError(f"Invalid units JSONL at line {line_no}") from None
                if not isinstance(unit, dict):
                    raise ValueError(f"Unit at line {line_no} must be an object")
                unit_id = unit.get("unit_id")
                if not isinstance(unit_id, str) or not unit_id.strip() or unit_id in seen:
                    raise ValueError(f"Missing or duplicate unit_id at line {line_no}")
                seen.add(unit_id)
                units.append(unit)
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read Source Engine units: {exc}") from None
    return units


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_source(manifest: dict[str, Any], units: list[dict[str, Any]],
                    original_source: Path) -> tuple[str, str, str]:
    source_id = manifest.get("source_id")
    asset = manifest.get("original_asset")
    if not isinstance(source_id, str) or not source_id.startswith("SRC-"):
        raise ValueError("Manifest source_id is invalid")
    if not isinstance(asset, dict):
        raise ValueError("Manifest original_asset is missing")
    expected_hash = asset.get("sha256")
    if not isinstance(expected_hash, str) or not SHA256.fullmatch(expected_hash):
        raise ValueError("Manifest original_asset.sha256 must be a SHA-256 digest")
    if manifest.get("ingestion_status") in {"failed", "rejected"}:
        raise ValueError("Failed or rejected extraction cannot be packaged")
    if not original_source.is_file() or original_source.is_symlink():
        raise ValueError("Original source file is missing or is a symlink")
    if sha256_file(original_source) != expected_hash:
        raise ValueError("Original source SHA-256 does not match the manifest")

    seen_text = False
    for unit in units:
        if unit.get("source_id") != source_id or unit.get("source_version") != expected_hash:
            raise ValueError(f"Unit {unit.get('unit_id')} has mismatched source provenance")
        locator = unit.get("locator")
        if not isinstance(locator, dict) or not isinstance(locator.get("kind"), str):
            raise ValueError(f"Unit {unit.get('unit_id')} has no valid evidence locator")
        if unit.get("content_type") == "text" and isinstance(unit.get("content"), str) and unit["content"].strip():
            seen_text = True
    if not units or not seen_text:
        raise ValueError("No non-empty text evidence units were found")
    units_hash = hashlib.sha256(
        json.dumps(units, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return source_id, expected_hash, units_hash


def _write_new(path: Path, content: str) -> None:
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        # Hard-link gives create-only semantics; an existing file is never replaced.
        os.link(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def package_bundle(manifest_path: Path, units_path: Path, original_source: Path,
                   output_dir: Path, bundle_id: str) -> dict[str, str]:
    if not BUNDLE_ID.fullmatch(bundle_id):
        raise ValueError("Invalid bundle ID")
    for path in (manifest_path, units_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Input artifact is missing or is a symlink: {path.name}")
    root = output_dir.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Output path must be an existing directory")
    manifest = read_manifest(manifest_path)
    units = read_units(units_path)
    source_id, source_hash, units_hash = validate_source(manifest, units, original_source)

    names = {
        "sidecar": root / f"{bundle_id}.sidecar.json",
        "units": root / f"{bundle_id}.units.jsonl",
        "attestation": root / f"{bundle_id}.attestation.json",
    }
    if any(path.exists() or path.is_symlink() for path in names.values()):
        raise FileExistsError("Bundle already exists; refusing to overwrite any artifact")

    sidecar = {
        "format": "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1",
        "approval_status": "PENDING_HUMAN",
        "source_id": source_id,
        "source_name": manifest.get("original_asset", {}).get("name"),
        "source_version_sha256": source_hash,
        "source_units_sha256": units_hash,
        "extraction_status": manifest.get("ingestion_status"),
        "coverage": manifest.get("coverage", {}),
        "clinical_validation": False,
        "knowledge_publication": False,
        "learner_progress_write": False,
    }
    attestation = {
        "decision": "PENDING_REVIEW",
        "source_id": source_id,
        "source_version_sha256": source_hash,
        "source_units_sha256": units_hash,
        "reviewer": "",
        "reviewed_at": "",
        "signature_hmac_sha256": "",
        "review_instructions": "Inspect the original source and every relevant unit/locator. Set APPROVED only after review, fill reviewer and reviewed_at, then sign locally.",
    }
    units_text = "".join(json.dumps(unit, ensure_ascii=False) + "\n" for unit in units)
    written: list[Path] = []
    try:
        _write_new(names["sidecar"], json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n")
        written.append(names["sidecar"])
        _write_new(names["units"], units_text)
        written.append(names["units"])
        _write_new(names["attestation"], json.dumps(attestation, ensure_ascii=False, indent=2) + "\n")
        written.append(names["attestation"])
    except Exception:
        for path in written:
            try:
                path.unlink()
            except OSError:
                pass
        raise
    return {key: str(value) for key, value in names.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description="Package Source Engine outputs for explicit human review.")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--units", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path, help="Original PDF/image; its SHA-256 must match the manifest")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--bundle-id", required=True)
    args = parser.parse_args()
    try:
        paths = package_bundle(args.manifest, args.units, args.source, args.out_dir, args.bundle_id)
    except (ValueError, FileExistsError, OSError) as exc:
        parser.exit(2, f"Rejected: {exc}\n")
    print(json.dumps({"status": "PENDING_HUMAN", "approval": "NOT_GRANTED", "files": paths}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
