#!/usr/bin/env python3
"""Validate an isolated blind-review response without reading coordinator gold."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional


REQUIRED_RESPONSE_FIELDS = {
    "opaque_id",
    "final_answer",
    "full_derivation",
    "key_checks",
    "confidence",
    "verdict",
}
ALLOWED_VERDICTS = {"complete", "incomplete", "invalid_problem"}
PROHIBITED_RESPONSE_FIELDS = {
    "problem",
    "answer",
    "solution",
    "rubric",
    "slot_id",
    "candidate_id",
    "module",
    "module_slug",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                raise ValueError(f"blank JSONL row at {path}:{line_number}")
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ValueError(f"expected JSON object at {path}:{line_number}")
            rows.append(value)
    if not rows:
        raise ValueError(f"empty JSONL file: {path}")
    return rows


def _unique_ids(rows: Iterable[Mapping[str, Any]], field: str, label: str) -> List[str]:
    identifiers: List[str] = []
    for index, row in enumerate(rows, start=1):
        identifier = row.get(field)
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError(f"{label} row {index} has invalid {field}")
        identifiers.append(identifier)
    if len(set(identifiers)) != len(identifiers):
        raise ValueError(f"duplicate {field} in {label}")
    return identifiers


def _validate_response_row(row: Mapping[str, Any], index: int) -> None:
    missing = REQUIRED_RESPONSE_FIELDS - set(row)
    if missing:
        raise ValueError(f"response row {index} missing fields: {sorted(missing)}")
    leaked = PROHIBITED_RESPONSE_FIELDS.intersection(row)
    if leaked:
        raise ValueError(f"response row {index} contains prohibited fields: {sorted(leaked)}")

    verdict = row["verdict"]
    if verdict not in ALLOWED_VERDICTS:
        raise ValueError(f"response row {index} has invalid verdict: {verdict!r}")
    confidence = row["confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise ValueError(f"response row {index} confidence must be numeric")
    if not math.isfinite(float(confidence)) or not 0.0 <= float(confidence) <= 1.0:
        raise ValueError(f"response row {index} confidence must be finite and in [0, 1]")
    checks = row["key_checks"]
    if not isinstance(checks, list) or any(not isinstance(item, str) or not item.strip() for item in checks):
        raise ValueError(f"response row {index} key_checks must be a list of nonempty strings")
    for field in ("final_answer", "full_derivation"):
        if not isinstance(row[field], str):
            raise ValueError(f"response row {index} {field} must be a string")
    if verdict == "complete":
        if not row["final_answer"].strip() or not row["full_derivation"].strip() or not checks:
            raise ValueError(f"complete response row {index} lacks answer, derivation, or checks")


def validate(
    blind_path: Path,
    responses_path: Path,
    review_manifest_path: Optional[Path] = None,
) -> Dict[str, Any]:
    blind_rows = load_jsonl(blind_path)
    response_rows = load_jsonl(responses_path)
    blind_ids = _unique_ids(blind_rows, "id", "blind input")
    response_ids = _unique_ids(response_rows, "opaque_id", "response")

    for index, row in enumerate(blind_rows, start=1):
        if set(row) - {"id", "problem", "assets"}:
            raise ValueError(f"blind row {index} contains unexpected fields")
        if not isinstance(row.get("problem"), str) or not row["problem"].strip():
            raise ValueError(f"blind row {index} has an empty problem")
    for index, row in enumerate(response_rows, start=1):
        _validate_response_row(row, index)

    missing = sorted(set(blind_ids) - set(response_ids))
    extra = sorted(set(response_ids) - set(blind_ids))
    if missing or extra:
        raise ValueError(f"response coverage mismatch: missing={missing}, extra={extra}")

    blind_sha = sha256_file(blind_path)
    responses_sha = sha256_file(responses_path)
    if review_manifest_path is not None:
        manifest = load_json(review_manifest_path)
        declared_count = manifest.get("output_count")
        if declared_count != len(response_rows):
            raise ValueError("review manifest output_count mismatch")
        if str(manifest.get("input_sha256", "")).lower() != blind_sha:
            raise ValueError("review manifest input_sha256 mismatch")
        if str(manifest.get("output_sha256", "")).lower() != responses_sha:
            raise ValueError("review manifest output_sha256 mismatch")

    verdict_counts = {
        verdict: sum(row["verdict"] == verdict for row in response_rows)
        for verdict in sorted(ALLOWED_VERDICTS)
    }
    return {
        "status": "PASS_BLIND_RESPONSE_ONLY_NOT_GOLD_ASSESSED",
        "question_count": len(blind_rows),
        "response_count": len(response_rows),
        "id_coverage_complete": True,
        "contains_problem_text": False,
        "gold_accessed": False,
        "blind_sha256": blind_sha,
        "responses_sha256": responses_sha,
        "verdict_counts": verdict_counts,
        "manifest_validated": review_manifest_path is not None,
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--blind", type=Path, required=True)
    result.add_argument("--responses", type=Path, required=True)
    result.add_argument("--review-manifest", type=Path)
    return result


def main() -> int:
    args = parser().parse_args()
    summary = validate(args.blind, args.responses, args.review_manifest)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
