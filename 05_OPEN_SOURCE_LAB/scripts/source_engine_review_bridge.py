#!/usr/bin/env python3
"""Bridge Source Engine JSON outputs into one human-review OCR intake report.

This is a local, deterministic format adapter. It performs no OCR, network access,
Notion writes, knowledge publication, or learner-progress mutation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read valid UTF-8 JSON from {path.name}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def read_units(path: Path) -> list[dict[str, Any]]:
    units: list[dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                try:
                    unit = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSONL at line {line_no}") from exc
                if not isinstance(unit, dict):
                    raise ValueError(f"Unit at line {line_no} must be an object")
                units.append(unit)
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Cannot read UTF-8 JSONL from {path.name}") from exc
    return units


def build_review_report(manifest: dict[str, Any], units: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    required = ("source_id", "title", "original_asset", "coverage", "ingestion_status")
    missing = [key for key in required if key not in manifest]
    if missing:
        raise ValueError("Manifest missing required fields: " + ", ".join(missing))

    source_id = manifest["source_id"]
    asset = manifest["original_asset"]
    coverage = manifest["coverage"]
    if not isinstance(source_id, str) or not source_id.startswith("SRC-"):
        raise ValueError("Manifest source_id is invalid")
    if not isinstance(asset, dict) or not isinstance(coverage, dict):
        raise ValueError("Manifest original_asset and coverage must be objects")
    source_version = asset.get("sha256")
    source_name = asset.get("name")
    if not isinstance(source_version, str) or not source_version:
        raise ValueError("Manifest original_asset.sha256 is required")
    if not isinstance(source_name, str) or not source_name:
        raise ValueError("Manifest original_asset.name is required")
    if manifest["ingestion_status"] == "failed":
        raise ValueError("Failed extraction cannot enter the human-review queue")

    seen_ids: set[str] = set()
    text_units: list[dict[str, Any]] = []
    non_text_units: list[dict[str, Any]] = []
    for index, unit in enumerate(units, start=1):
        unit_id = unit.get("unit_id")
        if not isinstance(unit_id, str) or not unit_id:
            raise ValueError(f"Unit {index} has no valid unit_id")
        if unit_id in seen_ids:
            raise ValueError(f"Duplicate unit_id: {unit_id}")
        seen_ids.add(unit_id)
        if unit.get("source_id") != source_id:
            raise ValueError(f"Unit {unit_id} belongs to a different source_id")
        if unit.get("source_version") != source_version:
            raise ValueError(f"Unit {unit_id} source_version does not match the manifest")
        locator = unit.get("locator")
        if not isinstance(locator, dict) or not isinstance(locator.get("kind"), str):
            raise ValueError(f"Unit {unit_id} has no valid evidence locator")
        if unit.get("content_type") == "text":
            content = unit.get("content")
            if not isinstance(content, str):
                raise ValueError(f"Text unit {unit_id} must contain string content")
            if content.strip():
                text_units.append(unit)
        else:
            non_text_units.append(unit)

    if not text_units:
        raise ValueError("No non-empty text units found; nothing can be sent to OCR review")

    def sort_key(unit: dict[str, Any]) -> tuple[int, str]:
        locator = unit["locator"]
        page = locator.get("page")
        if isinstance(page, int) and page > 0:
            return page, unit["unit_id"]
        return 0, unit["unit_id"]

    text_units.sort(key=sort_key)
    lines = [
        "SÁCH TRỜI — SOURCE ENGINE REVIEW REPORT v1",
        f"Nguồn: {manifest['title']}",
        f"Source ID: {source_id}",
        f"Tệp gốc: {source_name}",
        f"SHA-256 bản gốc: {source_version}",
        f"Trạng thái trích xuất: {manifest['ingestion_status']}",
        f"Độ phủ: {coverage.get('extracted_units', 0)}/{coverage.get('expected_units', 'không rõ')} đơn vị; lỗi: {coverage.get('failed_units', 0)}",
        "",
        "CẢNH BÁO: Đây chỉ là nội dung trích xuất để con người đối chiếu với tài liệu gốc.",
        "Chưa xác minh OCR, thuật ngữ, số liệu, bảng, hình, tính đúng y khoa hoặc quyền sử dụng.",
        "Không được coi báo cáo này là kiến thức đã duyệt hay dữ liệu tiến trình học.",
        "",
    ]
    for unit in text_units:
        locator = unit["locator"]
        if isinstance(locator.get("page"), int):
            label = f"TRANG PDF {locator['page']}"
        elif locator.get("kind") == "image_region":
            label = "ẢNH GỐC"
        else:
            label = f"VỊ TRÍ {locator.get('kind', 'không rõ')}"
        lines.extend([
            f"===== {label} | {unit['unit_id']} =====",
            unit["content"].strip(),
            "",
        ])

    if non_text_units:
        lines.extend([
            "===== CÁC ĐƠN VỊ KHÔNG PHẢI VĂN BẢN — CẦN MỞ TÀI SẢN GỐC ĐỂ KIỂM TRA =====",
        ])
        for unit in non_text_units:
            locator = unit["locator"]
            page = locator.get("page", "không rõ")
            lines.append(
                f"- {unit['unit_id']} | loại={unit.get('content_type')} | trang={page} | trạng thái={unit.get('verification_status', 'không rõ')}"
            )
        lines.append("")

    summary = {
        "format": "SACH_TROI_SOURCE_ENGINE_REVIEW_BRIDGE_V1",
        "source_id": source_id,
        "source_name": source_name,
        "source_version_sha256": source_version,
        "text_unit_count": len(text_units),
        "non_text_unit_count": len(non_text_units),
        "non_text_unit_ids": [unit["unit_id"] for unit in non_text_units],
        "extraction_status": manifest["ingestion_status"],
        "coverage": coverage,
        "approval_status": "PENDING_HUMAN",
        "clinical_validation": False,
        "knowledge_publication": False,
        "learner_progress_write": False,
        "source_units_sha256": hashlib.sha256(
            json.dumps(units, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest(),
    }
    return "\n".join(lines).rstrip() + "\n", summary


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing report: {path}")
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Source Engine manifest/units into one OCR human-review report."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--units", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="New .txt report path; existing files are never overwritten")
    args = parser.parse_args()
    if args.out.suffix.lower() != ".txt":
        parser.error("--out must end in .txt")
    manifest = read_json(args.manifest)
    units = read_units(args.units)
    report, summary = build_review_report(manifest, units)
    atomic_write(args.out, report)
    sidecar = args.out.with_suffix(".review.json")
    atomic_write(sidecar, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({
        "status": "PENDING_HUMAN",
        "report": str(args.out),
        "sidecar": str(sidecar),
        "text_units": summary["text_unit_count"],
        "non_text_units": summary["non_text_unit_count"],
        "source_id": summary["source_id"],
        "network_access": False,
        "notion_write": False,
        "knowledge_publication": False,
        "learner_progress_write": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
