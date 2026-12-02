#!/usr/bin/env python3
"""Import retained local OCR handoffs as unsigned PENDING_HUMAN LangGraph bundles.

This is a local, create-only bridge. It never approves, signs, publishes, or writes
learner progress. Only the documented SourceArtifacts directory is scanned.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from package_source_bundle import package_bundle

INDEX_FORMAT = "SACH_TROI_LANGGRAPH_LOCAL_HANDOFF_V1"
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,180}$")


def _local_file(folder: Path, name: Any, label: str) -> Path:
    if not isinstance(name, str) or not SAFE_NAME.fullmatch(name):
        raise ValueError(f"{label} filename is missing or unsafe")
    candidate = folder / name
    if candidate.is_symlink() or not candidate.is_file():
        raise ValueError(f"{label} is missing or is not a regular file")
    resolved = candidate.resolve(strict=True)
    if resolved.parent != folder.resolve(strict=True):
        raise ValueError(f"{label} resolves outside its handoff folder")
    return resolved


def import_handoffs(source_root: Path, bundle_root: Path) -> dict[str, Any]:
    """Package each valid handoff once; malformed folders are reported, never repaired."""
    source_root = source_root.expanduser()
    bundle_root = bundle_root.expanduser()
    if source_root.exists() and (source_root.is_symlink() or not source_root.is_dir()):
        raise ValueError("Source artifact root must be a real directory, not a symlink")
    if not bundle_root.exists():
        bundle_root.mkdir(parents=True, exist_ok=True)
    if bundle_root.is_symlink() or not bundle_root.is_dir():
        raise ValueError("LangGraph bundle root must be a real directory, not a symlink")
    bundle_root = bundle_root.resolve(strict=True)

    result: dict[str, Any] = {"imported": [], "already_present": [], "rejected": []}
    if not source_root.exists():
        return result
    source_root = source_root.resolve(strict=True)

    for folder in sorted(source_root.iterdir(), key=lambda item: item.name.casefold()):
        if folder.is_symlink() or not folder.is_dir():
            continue
        try:
            index_path = _local_file(folder, "langgraph-import.json", "Handoff index")
            index = json.loads(index_path.read_text(encoding="utf-8"))
            if not isinstance(index, dict) or index.get("format") != INDEX_FORMAT:
                raise ValueError("Unsupported handoff index format")
            if index.get("approval_status") != "PENDING_HUMAN":
                raise ValueError("Handoff is not explicitly marked PENDING_HUMAN")
            if index.get("clinical_validation") is not False or index.get("knowledge_publication") is not False or index.get("learner_progress_write") is not False:
                raise ValueError("Handoff safety flags are not in the required false state")
            bundle_id = index.get("langgraph_bundle_id")
            if not isinstance(bundle_id, str) or not re.fullmatch(r"INTAKE-[0-9a-f-]{36}", bundle_id, re.I):
                raise ValueError("Handoff bundle ID is invalid")
            manifest = _local_file(folder, index.get("manifest"), "Manifest")
            units = _local_file(folder, index.get("units"), "Units")
            source = _local_file(folder, index.get("source_engine_input"), "Original Source Engine input")
            expected_source_id = index.get("source_id")
            if not isinstance(expected_source_id, str) or not expected_source_id.startswith("SRC-"):
                raise ValueError("Handoff source ID is invalid")

            sidecar = bundle_root / f"{bundle_id}.sidecar.json"
            unit_bundle = bundle_root / f"{bundle_id}.units.jsonl"
            attestation = bundle_root / f"{bundle_id}.attestation.json"
            if any(path.exists() or path.is_symlink() for path in (sidecar, unit_bundle, attestation)):
                result["already_present"].append({"bundle_id": bundle_id, "folder": folder.name})
                continue

            paths = package_bundle(manifest, units, source, bundle_root, bundle_id)
            sidecar_value = json.loads(Path(paths["sidecar"]).read_text(encoding="utf-8"))
            if sidecar_value.get("source_id") != expected_source_id:
                # Roll back only the three files just created by this invocation.
                for created in paths.values():
                    Path(created).unlink(missing_ok=True)
                raise ValueError("Manifest source ID does not match the handoff index")
            result["imported"].append({"bundle_id": bundle_id, "status": "PENDING_HUMAN"})
        except Exception as exc:
            result["rejected"].append({"folder": folder.name, "reason": str(exc)})

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Import retained OCR handoffs as unsigned PENDING_HUMAN bundles.")
    parser.add_argument("--source-artifact-dir", type=Path,
                        default=Path.home() / "AppData/Local/SACH_TROI/SourceArtifacts")
    parser.add_argument("--bundle-dir", type=Path,
                        default=Path.home() / "AppData/Local/SACH_TROI/LangGraph/approved-source-bundles")
    args = parser.parse_args()
    try:
        result = import_handoffs(args.source_artifact_dir, args.bundle_dir)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Import stopped safely: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("All imported bundles remain PENDING_HUMAN; no signing, approval, publication, or learner-data writes occurred.")
    return 0 if not result["rejected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
