#!/usr/bin/env python3
"""Merge independently audited atomic source evidence into one complete index.

The merger never reads or emits problem statements.  It treats the authoring
queue as the identity authority, verifies every package hash and queue binding,
and permits supplemental evidence to replace only base rows whose resolution
level is ``source_bundle_only``.  A successful production merge has exactly
1,178 rows, all atomic, with the 275 base gaps covered once and only once.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
DEFAULT_BASE = ROOT / "tmp" / "testset_v1_atomic_locator_audit" / "atomic_locator_audit.jsonl"
DEFAULT_HARVARD_MIT = (
    ROOT / "tmp" / "testset_v1_harvard_mit_atomic_evidence" / "atomic_evidence.jsonl"
)
DEFAULT_ADVANCED_C = (
    ROOT / "tmp" / "testset_v1_advanced_c_atomic_evidence" / "slot_evidence.jsonl"
)
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_merged_atomic_evidence"

EXPECTED_BASE_SLOTS = 1178
EXPECTED_BASE_ATOMIC_SLOTS = 903
EXPECTED_UNRESOLVED_SLOTS = 275
EXPECTED_HARVARD_MIT_SLOTS = 61
EXPECTED_ADVANCED_C_SLOTS = 214
IDENTITY_FIELDS = ("source_id", "source_unit_ordinal", "module_slug", "source_locator_hash")
FORBIDDEN_TEXT_KEYS = {
    "problem",
    "question",
    "solution",
    "answer",
    "prompt",
    "statement",
    "final_answer",
}
HASH_ALIASES = {
    "slot_evidence": "slot_evidence.jsonl",
    "document_evidence": "document_evidence.jsonl",
    "summary": "summary.json",
}


class MergeValidationError(ValueError):
    """Raised when an input cannot support a provenance-safe atomic merge."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_sha256(value: Any) -> str:
    return sha256_text(canonical_json(value))


def load_json(path: Path) -> Dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        raise MergeValidationError(f"cannot load JSON {path}: {error}") from error
    if not isinstance(value, dict):
        raise MergeValidationError(f"JSON root must be an object: {path}")
    return value


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as error:
                    raise MergeValidationError(
                        f"invalid JSONL at {path}:{line_number}: {error}"
                    ) from error
                if not isinstance(value, dict):
                    raise MergeValidationError(f"JSONL row is not an object at {path}:{line_number}")
                rows.append(value)
    except OSError as error:
        raise MergeValidationError(f"cannot load JSONL {path}: {error}") from error
    return rows


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def workspace_relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def safe_package_path(package_root: Path, relative_path: str) -> Path:
    candidate = (package_root / relative_path).resolve()
    try:
        candidate.relative_to(package_root.resolve())
    except ValueError as error:
        raise MergeValidationError(f"package path escapes its root: {relative_path}") from error
    return candidate


def assert_metadata_only(value: Any, label: str = "root") -> None:
    """Recursively reject text-bearing fields and positive disclosure flags."""

    if isinstance(value, Mapping):
        for key, child in value.items():
            normalized = str(key).lower()
            location = f"{label}.{key}"
            if normalized == "contains_problem_text":
                if child is not False:
                    raise MergeValidationError(f"problem-text disclosure flag is not false: {location}")
                continue
            if normalized in FORBIDDEN_TEXT_KEYS or normalized.endswith("_text"):
                raise MergeValidationError(f"text-bearing key rejected: {location}")
            assert_metadata_only(child, location)
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            assert_metadata_only(child, f"{label}[{index}]")


def require_false_disclosure_flag(value: Mapping[str, Any], label: str) -> None:
    if value.get("contains_problem_text") is not False:
        raise MergeValidationError(f"{label} must declare contains_problem_text=false")


def require_queue_binding(value: Mapping[str, Any], queue_sha256: str, label: str) -> None:
    actual = value.get("input_sha256", {}).get("authoring_queue")
    if actual != queue_sha256:
        raise MergeValidationError(
            f"{label} authoring-queue SHA mismatch: expected {queue_sha256}, got {actual}"
        )


def require_sha256(path: Path, expected: Any, label: str) -> None:
    if not isinstance(expected, str) or len(expected) != 64:
        raise MergeValidationError(f"{label} has no valid SHA-256 declaration")
    actual = sha256_file(path)
    if actual != expected.lower():
        raise MergeValidationError(f"{label} SHA-256 mismatch: expected {expected}, got {actual}")


def count_nonempty_lines(path: Path) -> int:
    with path.open("r", encoding="utf-8") as handle:
        return sum(bool(line.strip()) for line in handle)


def verify_run_manifest_outputs(package_root: Path, manifest: Mapping[str, Any], label: str) -> None:
    outputs = manifest.get("output_sha256")
    if not isinstance(outputs, Mapping) or not outputs:
        raise MergeValidationError(f"{label} has no output_sha256 map")
    for key, expected_sha256 in outputs.items():
        filename = HASH_ALIASES.get(str(key), str(key))
        output_path = safe_package_path(package_root, filename)
        if not output_path.is_file():
            raise MergeValidationError(f"{label} referenced output is missing: {filename}")
        require_sha256(output_path, expected_sha256, f"{label}:{filename}")


def verify_harvard_manifest(
    package_root: Path,
    manifest: Mapping[str, Any],
    evidence_path: Path,
) -> None:
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise MergeValidationError("Harvard/MIT manifest has no files list")
    seen_paths = set()
    for record in files:
        if not isinstance(record, Mapping) or not isinstance(record.get("path"), str):
            raise MergeValidationError("Harvard/MIT manifest has an invalid file record")
        relative_path = record["path"]
        if relative_path in seen_paths:
            raise MergeValidationError(f"Harvard/MIT manifest repeats file: {relative_path}")
        seen_paths.add(relative_path)
        path = safe_package_path(package_root, relative_path)
        if not path.is_file():
            raise MergeValidationError(f"Harvard/MIT manifest file is missing: {relative_path}")
        require_sha256(path, record.get("sha256"), f"Harvard/MIT:{relative_path}")
        if "rows" in record and count_nonempty_lines(path) != record["rows"]:
            raise MergeValidationError(f"Harvard/MIT row-count mismatch: {relative_path}")
    evidence_relative = evidence_path.resolve().relative_to(package_root.resolve()).as_posix()
    if evidence_relative not in seen_paths:
        raise MergeValidationError("Harvard/MIT manifest does not bind the selected evidence file")
    if "summary.json" not in seen_paths:
        raise MergeValidationError("Harvard/MIT manifest does not bind summary.json")


def validate_row_identity(row: Mapping[str, Any], label: str) -> Tuple[Any, ...]:
    slot_id = row.get("slot_id")
    if not isinstance(slot_id, str) or not slot_id:
        raise MergeValidationError(f"{label} has no valid slot_id")
    ordinal = row.get("source_unit_ordinal")
    if isinstance(ordinal, bool) or not isinstance(ordinal, int) or ordinal < 1:
        raise MergeValidationError(f"{label} has no valid source_unit_ordinal")
    locator = row.get("source_locator_hash")
    if not isinstance(locator, str) or len(locator) != 64:
        raise MergeValidationError(f"{label} has no valid source_locator_hash")
    for field in ("source_id", "module_slug"):
        if not isinstance(row.get(field), str) or not row[field]:
            raise MergeValidationError(f"{label} has no valid {field}")
    return tuple(row[field] for field in IDENTITY_FIELDS)


def queue_identity(row: Mapping[str, Any], label: str) -> Tuple[Any, ...]:
    mother = row.get("mother_source")
    if not isinstance(mother, Mapping):
        raise MergeValidationError(f"{label} has no mother_source")
    projected = {
        "source_id": mother.get("source_id"),
        "source_unit_ordinal": mother.get("source_unit_ordinal"),
        "module_slug": row.get("module_slug"),
        "source_locator_hash": mother.get("source_locator_hash"),
        "slot_id": row.get("slot_id"),
    }
    return validate_row_identity(projected, label)


def unique_rows_by_slot(rows: Sequence[Mapping[str, Any]], label: str) -> Dict[str, Mapping[str, Any]]:
    output: Dict[str, Mapping[str, Any]] = {}
    for index, row in enumerate(rows, start=1):
        slot_id = row.get("slot_id")
        if not isinstance(slot_id, str) or not slot_id:
            raise MergeValidationError(f"{label} row {index} has no valid slot_id")
        if slot_id in output:
            raise MergeValidationError(f"duplicate slot_id in {label}: {slot_id}")
        output[slot_id] = row
    return output


def verify_base_package(
    evidence_path: Path,
    queue_sha256: str,
    expected_slots: int,
    expected_atomic: int,
    expected_unresolved: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    package_root = evidence_path.resolve().parent
    summary_path = package_root / "summary.json"
    manifest_path = package_root / "run_manifest.json"
    summary = load_json(summary_path)
    manifest = load_json(manifest_path)
    assert_metadata_only(summary, "base.summary")
    assert_metadata_only(manifest, "base.run_manifest")
    require_false_disclosure_flag(summary, "base summary")
    require_queue_binding(summary, queue_sha256, "base summary")
    require_queue_binding(manifest, queue_sha256, "base run manifest")
    verify_run_manifest_outputs(package_root, manifest, "base run manifest")
    rows = load_jsonl(evidence_path)
    if len(rows) != expected_slots or summary.get("advanced_slot_count") != expected_slots:
        raise MergeValidationError(f"base slot count must be {expected_slots}")
    if summary.get("exact_pdf_count") != expected_atomic:
        raise MergeValidationError(f"base atomic count must be {expected_atomic}")
    if summary.get("unresolved_or_synthetic_count") != expected_unresolved:
        raise MergeValidationError(f"base unresolved count must be {expected_unresolved}")
    return rows, {
        "base_atomic_locator_audit": sha256_file(evidence_path),
        "base_summary": sha256_file(summary_path),
        "base_run_manifest": sha256_file(manifest_path),
    }


def verify_harvard_mit_package(
    evidence_path: Path,
    queue_sha256: str,
    expected_slots: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    package_root = evidence_path.resolve().parent
    summary_path = package_root / "summary.json"
    manifest_path = package_root / "manifest.json"
    summary = load_json(summary_path)
    manifest = load_json(manifest_path)
    assert_metadata_only(summary, "harvard_mit.summary")
    assert_metadata_only(manifest, "harvard_mit.manifest")
    require_false_disclosure_flag(summary, "Harvard/MIT summary")
    require_false_disclosure_flag(manifest, "Harvard/MIT manifest")
    require_queue_binding(summary, queue_sha256, "Harvard/MIT summary")
    require_queue_binding(manifest, queue_sha256, "Harvard/MIT manifest")
    verify_harvard_manifest(package_root, manifest, evidence_path.resolve())
    rows = load_jsonl(evidence_path)
    if len(rows) != expected_slots or summary.get("selected_queue_count") != expected_slots:
        raise MergeValidationError(f"Harvard/MIT evidence count must be {expected_slots}")
    if summary.get("unresolved_selected_slot_count") != 0:
        raise MergeValidationError("Harvard/MIT package still reports unresolved slots")
    require_sha256(evidence_path, summary.get("evidence_sha256"), "Harvard/MIT summary evidence")
    return rows, {
        "harvard_mit_atomic_evidence": sha256_file(evidence_path),
        "harvard_mit_summary": sha256_file(summary_path),
        "harvard_mit_manifest": sha256_file(manifest_path),
    }


def verify_advanced_c_package(
    evidence_path: Path,
    queue_sha256: str,
    expected_slots: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    package_root = evidence_path.resolve().parent
    summary_path = package_root / "summary.json"
    manifest_path = package_root / "run_manifest.json"
    summary = load_json(summary_path)
    manifest = load_json(manifest_path)
    assert_metadata_only(summary, "advanced_c.summary")
    assert_metadata_only(manifest, "advanced_c.run_manifest")
    require_false_disclosure_flag(summary, "Advanced-C summary")
    require_false_disclosure_flag(manifest, "Advanced-C run manifest")
    require_queue_binding(summary, queue_sha256, "Advanced-C summary")
    require_queue_binding(manifest, queue_sha256, "Advanced-C run manifest")
    verify_run_manifest_outputs(package_root, manifest, "Advanced-C run manifest")
    rows = load_jsonl(evidence_path)
    if len(rows) != expected_slots or summary.get("selected_slot_count") != expected_slots:
        raise MergeValidationError(f"Advanced-C evidence count must be {expected_slots}")
    if summary.get("unresolved_slot_count") != 0:
        raise MergeValidationError("Advanced-C package still reports unresolved slots")
    return rows, {
        "advanced_c_slot_evidence": sha256_file(evidence_path),
        "advanced_c_summary": sha256_file(summary_path),
        "advanced_c_run_manifest": sha256_file(manifest_path),
    }


def merge_atomic_rows(
    base_rows: Sequence[Mapping[str, Any]],
    evidence_packages: Sequence[Tuple[str, Sequence[Mapping[str, Any]]]],
    queue_rows: Optional[Sequence[Mapping[str, Any]]] = None,
    expected_unresolved: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Overlay atomic evidence after exact identity and coverage validation."""

    assert_metadata_only(base_rows, "base_rows")
    base_by_slot = unique_rows_by_slot(base_rows, "base evidence")
    for slot_id, row in base_by_slot.items():
        validate_row_identity(row, f"base:{slot_id}")
        if row.get("contains_problem_text") is not False:
            raise MergeValidationError(f"base row does not declare metadata-only: {slot_id}")
        if row.get("locator_hash_valid") is not True or row.get("manifest_hash_valid") is not True:
            raise MergeValidationError(f"base locator or manifest validation failed: {slot_id}")

    if queue_rows is not None:
        queue_by_slot = unique_rows_by_slot(queue_rows, "authoring queue")
        for slot_id, base_row in base_by_slot.items():
            if slot_id not in queue_by_slot:
                raise MergeValidationError(f"base slot absent from authoring queue: {slot_id}")
            if validate_row_identity(base_row, f"base:{slot_id}") != queue_identity(
                queue_by_slot[slot_id], f"queue:{slot_id}"
            ):
                raise MergeValidationError(f"base-to-queue identity mismatch: {slot_id}")

    unresolved_ids = {
        slot_id
        for slot_id, row in base_by_slot.items()
        if row.get("resolution_level") == "source_bundle_only"
    }
    if expected_unresolved is not None and len(unresolved_ids) != expected_unresolved:
        raise MergeValidationError(
            f"base unresolved count mismatch: expected {expected_unresolved}, got {len(unresolved_ids)}"
        )

    overlay_by_slot: Dict[str, Tuple[str, Mapping[str, Any]]] = {}
    package_counts: Counter[str] = Counter()
    for package_name, rows in evidence_packages:
        assert_metadata_only(rows, package_name)
        package_rows = unique_rows_by_slot(rows, package_name)
        for slot_id, row in package_rows.items():
            if slot_id in overlay_by_slot:
                previous = overlay_by_slot[slot_id][0]
                raise MergeValidationError(
                    f"duplicate overlay slot_id across packages: {slot_id} ({previous}, {package_name})"
                )
            validate_row_identity(row, f"{package_name}:{slot_id}")
            if row.get("contains_problem_text") is not False:
                raise MergeValidationError(f"overlay row does not declare metadata-only: {slot_id}")
            if not str(row.get("resolution_level", "")).startswith("atomic_"):
                raise MergeValidationError(f"overlay row is not atomic: {slot_id}")
            if row.get("unresolved_reason") is not None:
                raise MergeValidationError(f"overlay row retains an unresolved reason: {slot_id}")
            if row.get("source_file_integrity_status") != "PASS":
                raise MergeValidationError(f"overlay source-file integrity is not PASS: {slot_id}")
            overlay_by_slot[slot_id] = (package_name, row)
            package_counts[package_name] += 1

    overlay_ids = set(overlay_by_slot)
    if overlay_ids != unresolved_ids:
        missing = sorted(unresolved_ids - overlay_ids)
        unexpected = sorted(overlay_ids - unresolved_ids)
        raise MergeValidationError(
            "overlay coverage does not exactly equal base unresolved slots: "
            f"missing={missing[:10]} unexpected={unexpected[:10]}"
        )

    merged_rows: List[Dict[str, Any]] = []
    for slot_id in sorted(base_by_slot):
        base_row = base_by_slot[slot_id]
        merged = dict(base_row)
        overlay_source = "base"
        if slot_id in overlay_by_slot:
            overlay_source, overlay = overlay_by_slot[slot_id]
            if validate_row_identity(base_row, f"base:{slot_id}") != validate_row_identity(
                overlay, f"{overlay_source}:{slot_id}"
            ):
                raise MergeValidationError(f"overlay identity mismatch: {slot_id}")
            if base_row.get("mother_group") != overlay.get("mother_group"):
                raise MergeValidationError(f"overlay mother_group mismatch: {slot_id}")
            merged.update(overlay)
            merged["base_resolution_status_before_overlay"] = base_row.get("resolution_status")
            merged["base_resolution_level_before_overlay"] = base_row.get("resolution_level")
            # Advanced-C evidence omits this optional field; the atomic overlay
            # itself is the proof that the base gap has been discharged.
            merged["unresolved_reason"] = None
        merged["atomic_evidence_source"] = overlay_source
        merged["contains_problem_text"] = False
        merged["complete_record_sha256"] = canonical_sha256(merged)
        merged_rows.append(merged)

    assert_metadata_only(merged_rows, "merged_rows")
    for row in merged_rows:
        slot_id = row["slot_id"]
        if not str(row.get("resolution_level", "")).startswith("atomic_"):
            raise MergeValidationError(f"merged row is not atomic: {slot_id}")
        if row.get("unresolved_reason") is not None:
            raise MergeValidationError(f"merged row remains unresolved: {slot_id}")
        if row.get("source_file_integrity_status") != "PASS":
            raise MergeValidationError(f"merged source-file integrity is not PASS: {slot_id}")
        if not isinstance(row.get("source_file_path"), str) or not row["source_file_path"]:
            raise MergeValidationError(f"merged row has no source file: {slot_id}")
        if not isinstance(row.get("source_file_sha256"), str) or len(row["source_file_sha256"]) != 64:
            raise MergeValidationError(f"merged row has no source-file SHA-256: {slot_id}")
        problem_ordinal = row.get("document_problem_ordinal")
        if isinstance(problem_ordinal, bool) or not isinstance(problem_ordinal, int) or problem_ordinal < 1:
            raise MergeValidationError(f"merged row has no document problem ordinal: {slot_id}")
    if len({row["source_locator_hash"] for row in merged_rows}) != len(merged_rows):
        raise MergeValidationError("merged rows contain duplicate source locator hashes")
    if len({row["complete_record_sha256"] for row in merged_rows}) != len(merged_rows):
        raise MergeValidationError("merged rows contain duplicate complete-record hashes")
    return merged_rows


def run_merge(
    queue_path: Path,
    base_path: Path,
    harvard_mit_path: Path,
    advanced_c_path: Path,
    output_dir: Path,
    expected_base_slots: int = EXPECTED_BASE_SLOTS,
    expected_base_atomic: int = EXPECTED_BASE_ATOMIC_SLOTS,
    expected_unresolved: int = EXPECTED_UNRESOLVED_SLOTS,
    expected_harvard_mit: int = EXPECTED_HARVARD_MIT_SLOTS,
    expected_advanced_c: int = EXPECTED_ADVANCED_C_SLOTS,
) -> Dict[str, Any]:
    queue_sha256 = sha256_file(queue_path)
    queue_rows = load_jsonl(queue_path)
    if len(queue_rows) != 2000:
        raise MergeValidationError(f"authoring queue must contain 2000 slots, got {len(queue_rows)}")

    base_rows, base_hashes = verify_base_package(
        base_path,
        queue_sha256,
        expected_base_slots,
        expected_base_atomic,
        expected_unresolved,
    )
    harvard_rows, harvard_hashes = verify_harvard_mit_package(
        harvard_mit_path, queue_sha256, expected_harvard_mit
    )
    advanced_c_rows, advanced_c_hashes = verify_advanced_c_package(
        advanced_c_path, queue_sha256, expected_advanced_c
    )
    if expected_harvard_mit + expected_advanced_c != expected_unresolved:
        raise MergeValidationError("supplemental expected counts do not sum to unresolved count")

    merged_rows = merge_atomic_rows(
        base_rows,
        (("harvard_mit", harvard_rows), ("advanced_c", advanced_c_rows)),
        queue_rows=queue_rows,
        expected_unresolved=expected_unresolved,
    )
    if len(merged_rows) != expected_base_slots:
        raise MergeValidationError(f"merged output must contain {expected_base_slots} rows")

    complete_text = "".join(canonical_json(row) + "\n" for row in merged_rows)
    complete_sha256 = sha256_text(complete_text)
    input_hashes = {
        "authoring_queue": queue_sha256,
        **base_hashes,
        **harvard_hashes,
        **advanced_c_hashes,
    }
    summary = {
        "schema_version": "1.0",
        "status": "PASS",
        "contains_problem_text": False,
        "authoring_queue_sha256": queue_sha256,
        "input_sha256": input_hashes,
        "base_slot_count": len(base_rows),
        "base_atomic_slot_count": expected_base_atomic,
        "base_unresolved_slot_count_before_overlay": expected_unresolved,
        "overlay_slot_count": expected_unresolved,
        "overlay_package_counts": {
            "harvard_mit": len(harvard_rows),
            "advanced_c": len(advanced_c_rows),
        },
        "output_slot_count": len(merged_rows),
        "atomic_slot_count": sum(
            str(row["resolution_level"]).startswith("atomic_") for row in merged_rows
        ),
        "unresolved_slot_count": sum(
            row["resolution_level"] == "source_bundle_only" or row["unresolved_reason"] is not None
            for row in merged_rows
        ),
        "source_file_integrity_pass_count": sum(
            row["source_file_integrity_status"] == "PASS" for row in merged_rows
        ),
        "resolution_level_counts": dict(
            sorted(Counter(row["resolution_level"] for row in merged_rows).items())
        ),
        "atomic_evidence_source_counts": dict(
            sorted(Counter(row["atomic_evidence_source"] for row in merged_rows).items())
        ),
        "module_slot_counts": dict(sorted(Counter(row["module_slug"] for row in merged_rows).items())),
        "mother_group_counts": dict(sorted(Counter(row["mother_group"] for row in merged_rows).items())),
        "complete_record_sha256_unique_count": len(
            {row["complete_record_sha256"] for row in merged_rows}
        ),
        "atomic_locator_complete_sha256": complete_sha256,
    }
    if summary["atomic_slot_count"] != expected_base_slots or summary["unresolved_slot_count"] != 0:
        raise MergeValidationError("merged summary does not certify full atomic coverage")

    summary_text = json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    summary_sha256 = sha256_text(summary_text)
    run_manifest = {
        "schema_version": "1.0",
        "status": "PASS",
        "contains_problem_text": False,
        "generator": workspace_relative(Path(__file__)),
        "generator_sha256": sha256_file(Path(__file__)),
        "input_sha256": input_hashes,
        "output_sha256": {
            "atomic_locator_complete.jsonl": complete_sha256,
            "summary.json": summary_sha256,
        },
        "output_slot_count": len(merged_rows),
        "atomic_slot_count": summary["atomic_slot_count"],
        "unresolved_slot_count": summary["unresolved_slot_count"],
    }
    run_manifest_text = json.dumps(run_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    assert_metadata_only(summary, "output.summary")
    assert_metadata_only(run_manifest, "output.run_manifest")
    output_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(output_dir / "atomic_locator_complete.jsonl", complete_text)
    atomic_write(output_dir / "summary.json", summary_text)
    atomic_write(output_dir / "run_manifest.json", run_manifest_text)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    parser.add_argument("--base", "--base-evidence", dest="base", type=Path, default=DEFAULT_BASE)
    parser.add_argument(
        "--harvard-mit",
        "--harvard-mit-evidence",
        dest="harvard_mit",
        type=Path,
        default=DEFAULT_HARVARD_MIT,
    )
    parser.add_argument(
        "--advanced-c",
        "--advanced-c-evidence",
        dest="advanced_c",
        type=Path,
        default=DEFAULT_ADVANCED_C,
    )
    parser.add_argument("--output", "--output-dir", dest="output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = run_merge(
        args.queue,
        args.base,
        args.harvard_mit,
        args.advanced_c,
        args.output,
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
