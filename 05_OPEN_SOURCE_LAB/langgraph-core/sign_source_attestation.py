"""Sign a reviewed Source Engine attestation for the laptop-local LangGraph bridge.

This does not review content. The human reviewer must inspect the original source,
units and locators first, then set decision/reviewer/reviewed_at before signing.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
from pathlib import Path

from app_bridge_server import SIGNED_FIELDS, canonical_attestation


def sign(path: Path, key: str) -> None:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("decision") != "APPROVED":
        raise ValueError("Set decision=APPROVED only after manually reviewing the source")
    if any(not isinstance(value.get(field), str) or not value[field].strip()
           for field in ("source_id", "source_version_sha256", "source_units_sha256", "reviewer", "reviewed_at")):
        raise ValueError("Source hashes, reviewer identity and review timestamp are required")
    value["signature_hmac_sha256"] = hmac.new(
        key.encode("utf-8"), canonical_attestation(value), hashlib.sha256
    ).hexdigest()
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    secret = os.environ.get("SACH_TROI_REVIEWER_HMAC_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise SystemExit("Set SACH_TROI_REVIEWER_HMAC_KEY locally (minimum 32 UTF-8 bytes).")
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python sign_source_attestation.py <bundle-id.attestation.json>")
    sign(Path(sys.argv[1]), secret)
