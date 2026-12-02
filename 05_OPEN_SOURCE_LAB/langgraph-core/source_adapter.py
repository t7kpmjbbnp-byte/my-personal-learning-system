"""Adapter from Source Engine review artifacts to LangGraph evidence contracts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from runtime import LearningRequest, SourceEvidence


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read valid JSON: {path.name}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path.name}")
    return value


def load_approved_source_evidence(
    sidecar_path: Path,
    units_path: Path,
    attestation_path: Path,
) -> list[SourceEvidence]:
    """Require an explicit human attestation matching source and unit fingerprints.

    The Source Engine bridge sidecar itself is PENDING_HUMAN and is never treated
    as approval. A separate signed-off attestation is required.
    """
    sidecar = _load_json(sidecar_path)
    attestation = _load_json(attestation_path)
    raw_units = units_path.read_bytes()
    unit_hash = hashlib.sha256(
        json.dumps(
            [json.loads(line) for line in raw_units.decode("utf-8").splitlines() if line.strip()],
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    if sidecar.get("format") != "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1":
        raise ValueError("Unsupported Source Engine review sidecar")
    if sidecar.get("approval_status") != "PENDING_HUMAN":
        raise ValueError("Unexpected bridge approval status")
    if attestation.get("decision") != "APPROVED":
        raise ValueError("Source has no explicit human approval")
    for key in ("source_id", "source_version_sha256"):
        if attestation.get(key) != sidecar.get(key):
            raise ValueError(f"Human attestation does not match {key}")
    if attestation.get("source_units_sha256") != sidecar.get("source_units_sha256"):
        raise ValueError("Human attestation does not match bridge unit fingerprint")
    if unit_hash != sidecar.get("source_units_sha256"):
        raise ValueError("Source units changed after review")
    if not isinstance(attestation.get("reviewer"), str) or not attestation["reviewer"].strip():
        raise ValueError("Human reviewer identity is required")
    if not isinstance(attestation.get("reviewed_at"), str) or not attestation["reviewed_at"].strip():
        raise ValueError("Human review timestamp is required")

    units = [json.loads(line) for line in raw_units.decode("utf-8").splitlines() if line.strip()]
    evidence: list[SourceEvidence] = []
    for unit in units:
        if unit.get("source_id") != sidecar["source_id"]:
            raise ValueError("Mixed source IDs in Source Engine units")
        if unit.get("source_version") != sidecar["source_version_sha256"]:
            raise ValueError("Mixed source versions in Source Engine units")
        if unit.get("content_type") != "text" or not str(unit.get("content", "")).strip():
            continue
        locator = unit.get("locator")
        if not isinstance(locator, dict) or not isinstance(locator.get("kind"), str):
            raise ValueError(f"Missing evidence locator for unit {unit.get('unit_id')}")
        locator_text = json.dumps(locator, ensure_ascii=False, sort_keys=True)
        evidence.append(SourceEvidence(
            source_ref=f"{sidecar['source_id']}:{unit['unit_id']}",
            locator=locator_text,
            review_status="APPROVED",
        ))
    if not evidence:
        raise ValueError("No approved text evidence units found")
    return evidence



def build_learning_request_from_source_artifacts(
    *,
    task_id: str,
    topic_id: str,
    objective: str,
    sidecar_path: Path,
    units_path: Path,
    attestation_path: Path,
) -> LearningRequest:
    """Build a graph request only from source artifacts with matching human approval."""
    evidence = load_approved_source_evidence(sidecar_path, units_path, attestation_path)
    return LearningRequest(
        task_id=task_id,
        topic_id=topic_id,
        objective=objective,
        source_evidence=evidence,
    )
