#!/usr/bin/env python3
"""Validate a private Testset 1.0 draft-authoring batch.

The validator is deliberately stricter than the JSON schema for draft rows:
every draft must bind to the frozen queue, cite its mother locator, carry at
least one real verification artifact, and remain visibly unscreened.  It never
prints problem, answer, or solution text.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA = ROOT / "data" / "eval_datasets" / "testset_v1" / "candidate.schema.json"
DEFAULT_QUEUE = Path(
    r"C:\TestsetV1-private\authoring_queue_v2_20260805_0205\authoring_queue.jsonl"
)
FORBIDDEN_MANIFEST_KEYS = {
    "problem",
    "question",
    "solution",
    "answer",
    "prompt",
    "statement",
    "final_answer",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def canonical_problem(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return "".join(normalized.split())


def load_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid JSONL at {path}:{line_number}: {error}") from error
            if not isinstance(value, dict):
                raise ValueError(f"expected object at {path}:{line_number}")
            rows.append(value)
    return rows


def recursive_metadata_guard(value: Any, *, path: str = "manifest") -> None:
    if isinstance(value, Mapping):
        for key, nested in value.items():
            normalized = str(key).casefold()
            if normalized not in {"contains_problem_text", "contains_source_problem_text"} and (
                normalized in FORBIDDEN_MANIFEST_KEYS or normalized.endswith("_text")
            ):
                raise ValueError(f"{path} contains forbidden text-bearing key: {key}")
            recursive_metadata_guard(nested, path=f"{path}.{key}")
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            recursive_metadata_guard(nested, path=f"{path}[{index}]")


def safe_batch_file(batch_dir: Path, relative_path: str) -> Path:
    if not relative_path or Path(relative_path).is_absolute():
        raise ValueError(f"manifest file path must be non-empty and relative: {relative_path!r}")
    resolved_root = batch_dir.resolve()
    resolved = (resolved_root / relative_path).resolve()
    try:
        resolved.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"manifest file escapes batch directory: {relative_path}") from error
    return resolved


def validate_manifest_files(batch_dir: Path, manifest: Mapping[str, Any]) -> Dict[str, Mapping[str, Any]]:
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("batch manifest must contain a non-empty files array")
    by_hash: Dict[str, Mapping[str, Any]] = {}
    seen_paths = set()
    for entry in files:
        if not isinstance(entry, Mapping):
            raise ValueError("manifest file entry must be an object")
        relative_path = entry.get("relative_path")
        if not isinstance(relative_path, str):
            raise ValueError("manifest file relative_path must be a string")
        if relative_path in seen_paths:
            raise ValueError(f"duplicate manifest file path: {relative_path}")
        seen_paths.add(relative_path)
        path = safe_batch_file(batch_dir, relative_path)
        if not path.is_file():
            raise ValueError(f"manifest file does not exist: {relative_path}")
        actual_bytes = path.stat().st_size
        actual_sha = sha256_file(path)
        if entry.get("bytes") != actual_bytes:
            raise ValueError(f"manifest byte count mismatch: {relative_path}")
        if entry.get("sha256") != actual_sha:
            raise ValueError(f"manifest SHA-256 mismatch: {relative_path}")
        if actual_sha in by_hash:
            raise ValueError(f"duplicate manifest artifact hash: {actual_sha}")
        by_hash[actual_sha] = entry
    return by_hash


def schema_errors(schema: Mapping[str, Any], row: Mapping[str, Any]) -> List[str]:
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(row), key=lambda error: list(error.absolute_path))
    return [
        f"{'.'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
        for error in errors
    ]


def validate_candidate(
    row: Mapping[str, Any],
    queue_row: Mapping[str, Any],
    queue_row_sha256: str,
    artifact_by_hash: Mapping[str, Mapping[str, Any]],
) -> None:
    candidate_id = row["candidate_id"]
    slot_id = queue_row["slot_id"]
    mother = queue_row["mother_source"]

    if row["candidate_status"] != "draft":
        raise ValueError(f"{candidate_id}: batch validator accepts draft status only")
    if row["module"] != queue_row["module"] or row["module_slug"] != queue_row["module_slug"]:
        raise ValueError(f"{candidate_id}: module does not match queue slot {slot_id}")

    binding = row.get("authoring_slot")
    if not isinstance(binding, Mapping):
        raise ValueError(f"{candidate_id}: authoring_slot is required for private drafts")
    expected_binding = {
        "slot_id": slot_id,
        "queue_record_sha256": queue_row_sha256,
        "source_locator_hash": mother["source_locator_hash"],
    }
    if dict(binding) != expected_binding:
        raise ValueError(f"{candidate_id}: authoring slot binding mismatch for {slot_id}")

    matching_sources = [
        source
        for source in row["sources"]
        if source.get("source_id") == mother["source_id"]
        and source.get("record_locator_hash") == mother["source_locator_hash"]
        and source.get("usage") == "mother_problem_only"
    ]
    if not matching_sources:
        raise ValueError(f"{candidate_id}: mother source/locator citation is missing")

    required_mechanisms = set(queue_row.get("required_transformation_mechanisms", []))
    actual_mechanisms = set(row["transformation"]["mechanisms"])
    if not required_mechanisms.issubset(actual_mechanisms):
        missing = sorted(required_mechanisms - actual_mechanisms)
        raise ValueError(f"{candidate_id}: required transformation mechanisms missing: {missing}")
    if row["transformation"].get("is_substantive") is not True:
        raise ValueError(f"{candidate_id}: transformation must be substantive")
    if row["transformation"].get("number_only_change") is not False:
        raise ValueError(f"{candidate_id}: number-only transformation is forbidden")

    verification = row["verification"]
    if verification["status"] not in {"pending", "single_checked"}:
        raise ValueError(f"{candidate_id}: draft verification status is too strong")
    hashes = verification.get("artifact_hashes", [])
    if not hashes:
        raise ValueError(f"{candidate_id}: at least one real verification artifact is required")
    for digest in hashes:
        entry = artifact_by_hash.get(digest)
        if entry is None:
            raise ValueError(f"{candidate_id}: verification artifact is absent from manifest: {digest}")
        entry_candidate = entry.get("candidate_id")
        if entry_candidate not in {None, candidate_id}:
            raise ValueError(f"{candidate_id}: verification artifact belongs to {entry_candidate}")

    if row["contamination"]["status"] != "pending":
        raise ValueError(f"{candidate_id}: contamination cannot be self-cleared by the author")
    if row["reviews"]:
        raise ValueError(f"{candidate_id}: authoring batch must not contain self-issued blind reviews")
    if row["model_screen"]["status"] != "not_run" or row["model_screen"]["runs"]:
        raise ValueError(f"{candidate_id}: authoring batch must remain unscreened")


def validate_batch(batch_dir: Path, queue_path: Path, schema_path: Path) -> Dict[str, Any]:
    batch_dir = batch_dir.resolve()
    try:
        batch_dir.relative_to(ROOT.resolve())
    except ValueError:
        pass
    else:
        raise ValueError("private authoring batch must be outside the repository")

    candidates_path = batch_dir / "candidates.jsonl"
    manifest_path = batch_dir / "batch_manifest.json"
    if not candidates_path.is_file() or not manifest_path.is_file():
        raise ValueError("batch requires candidates.jsonl and batch_manifest.json")

    queue_sha = sha256_file(queue_path)
    schema_sha = sha256_file(schema_path)
    queue_rows = load_jsonl(queue_path)
    queue_by_slot = {row["slot_id"]: row for row in queue_rows}
    if len(queue_by_slot) != len(queue_rows):
        raise ValueError("authoring queue contains duplicate slot IDs")

    schema = load_json(schema_path)
    candidates = load_jsonl(candidates_path)
    manifest = load_json(manifest_path)
    recursive_metadata_guard(manifest)
    artifact_by_hash = validate_manifest_files(batch_dir, manifest)

    candidate_ids = [row.get("candidate_id") for row in candidates]
    slot_ids = [row.get("authoring_slot", {}).get("slot_id") for row in candidates]
    if len(candidates) == 0:
        raise ValueError("candidate batch is empty")
    if len(set(candidate_ids)) != len(candidate_ids):
        raise ValueError("candidate batch contains duplicate candidate IDs")
    if len(set(slot_ids)) != len(slot_ids):
        raise ValueError("candidate batch contains duplicate slot IDs")
    if len({canonical_problem(str(row.get("problem", ""))) for row in candidates}) != len(candidates):
        raise ValueError("candidate batch contains exact normalized problem duplicates")

    expected_manifest = {
        "queue_sha256": queue_sha,
        "schema_sha256": schema_sha,
        "candidate_count": len(candidates),
        "candidate_ids": candidate_ids,
        "slot_ids": slot_ids,
        "contains_source_problem_text": False,
        "status": "DRAFT_SINGLE_AUTHOR_NOT_SCREENED",
    }
    for key, expected in expected_manifest.items():
        if manifest.get(key) != expected:
            raise ValueError(f"batch manifest {key} mismatch")
    if sha256_file(candidates_path) not in artifact_by_hash:
        raise ValueError("candidates.jsonl must be hash-bound in batch manifest files")

    schema_failure_count = 0
    for row, slot_id in zip(candidates, slot_ids):
        failures = schema_errors(schema, row)
        if failures:
            schema_failure_count += 1
            raise ValueError(f"{row.get('candidate_id')}: schema failure: {'; '.join(failures[:5])}")
        queue_row = queue_by_slot.get(slot_id)
        if queue_row is None:
            raise ValueError(f"candidate references unknown queue slot: {slot_id}")
        validate_candidate(row, queue_row, canonical_sha256(queue_row), artifact_by_hash)

    return {
        "status": "PASS_DRAFT_ONLY",
        "batch_id": manifest.get("batch_id"),
        "candidate_count": len(candidates),
        "slot_ids": slot_ids,
        "queue_sha256": queue_sha,
        "schema_sha256": schema_sha,
        "candidates_sha256": sha256_file(candidates_path),
        "manifest_sha256": sha256_file(manifest_path),
        "artifact_count": len(artifact_by_hash),
        "schema_failure_count": schema_failure_count,
        "final_candidate_count": 0,
        "frontier_hard_verified_count": 0,
        "contains_problem_text_in_report": False,
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--batch-dir", type=Path, required=True)
    result.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    result.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    return result


def main() -> int:
    args = parser().parse_args()
    summary = validate_batch(args.batch_dir, args.queue, args.schema)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
