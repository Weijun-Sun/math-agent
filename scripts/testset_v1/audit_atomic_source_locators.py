#!/usr/bin/env python3
"""Audit whether Advanced-A/B/C authoring slots resolve to atomic PDF units.

The authoring queue deliberately contains metadata only.  This audit keeps that
property: it verifies locator construction and source-file integrity, but never
extracts or writes problem statements.  A queue ordinal is mapped to a PDF,
problem ordinal, or page range only when the source manifests record enough
evidence.  Aggregate and synthetic ordinals remain explicitly unresolved.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
ADVANCED_A_ROOT = ROOT / "tmp" / "testset_v1_sources" / "Advanced-A"
ADVANCED_B_ROOT = ROOT / "tmp" / "testset_v1_sources" / "Advanced-B"
ADVANCED_C_ROOT = ROOT / "tmp" / "testset_v1_sources" / "Advanced-C"
DEFAULT_A_MANIFEST = ADVANCED_A_ROOT / "source_manifest.json"
DEFAULT_B_MANIFEST = ADVANCED_B_ROOT / "source_manifest.json"
DEFAULT_C_MANIFEST = ADVANCED_C_ROOT / "manifest.json"
DEFAULT_C_FILES = ADVANCED_C_ROOT / "files.csv"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_atomic_locator_audit"
ADVANCED_GROUPS = {"advanced_a", "advanced_b", "advanced_c"}
EXPECTED_ADVANCED_SLOTS = 1178

UMD_SIX_PROBLEM_ARCHIVES = {
    "umd_numerical_qual_archive",
    "umd_ode_qual_archive",
    "umd_pde_qual_archive",
}

# These are reviewed, metadata-only partitions of the three MIT OCW ZIP
# sources that are actually selected by the authoring queue.  The PDF names
# and per-document counts were produced by the same top-level-label audit that
# generated Advanced-B/source_manifest.json.  At load time, the audit derives
# every inner-PDF hash from the manifest-bound ZIP and requires the extracted
# PDF to match those bytes.  Natural assignment number, rather than archive or
# filesystem enumeration order, fixes the cross-document ordinal convention.
MIT_ZIP_ATOMIC_PARTITIONS: Dict[str, Dict[str, Any]] = {
    "mit18_100c_f2012": {
        "filename_regex": r"(?i)_ps(?P<document_number>\d+)\.pdf$",
        "document_label_prefix": "problem_set",
        "question_counts": {1: 4, 2: 4, 3: 4, 4: 4, 5: 4, 6: 4, 7: 3, 8: 3, 9: 3, 10: 3},
        "count_basis": "reviewed contiguous top-level problem numbering",
    },
    "mit18_102_s2009": {
        "filename_regex": r"(?i)_pset(?P<document_number>0?\d+)\.pdf$",
        "document_label_prefix": "problem_set",
        "question_counts": {1: 5, 2: 4, 3: 6, 4: 2, 5: 5, 6: 5, 7: 4, 8: 3, 9: 3, 10: 7},
        "count_basis": "reviewed problem labels with conservative contiguous-number fallback",
    },
    "mit18_950_f2008": {
        "filename_regex": r"(?i)_homework(?P<document_number>\d+)\.pdf$",
        "document_label_prefix": "homework",
        "question_counts": {1: 3, 2: 2, 3: 3, 4: 5, 5: 3, 6: 4, 7: 3, 8: 2, 9: 4, 10: 3},
        "count_basis": "reviewed contiguous top-level problem numbering",
    },
}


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
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid JSONL at {path}:{line_number}: {error}") from error
    return rows


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def safe_source_path(root: Path, relative_path: str) -> Path:
    candidate = (root / relative_path).resolve()
    source_root = root.resolve()
    try:
        candidate.relative_to(source_root)
    except ValueError as error:
        raise ValueError(f"source path escapes its root: {relative_path}") from error
    return candidate


def workspace_relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def parse_int(value: Any) -> Optional[int]:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def expected_locator_suffix(group: str, source_id: str, module_slug: str, record: Mapping[str, Any]) -> str:
    if group == "advanced_a":
        return ""
    if group == "advanced_b":
        return str(record["sha256"])
    if group == "advanced_c":
        if source_id == "wisconsin_algebra_quals_1991_2012_partial":
            return "abstract_slice"
        if source_id == "harvard_quals_2019_2026":
            if module_slug == "advanced_mathematics_topics":
                return "AT_AG_slice"
            if module_slug == "differential_geometry":
                return "DG_slice"
            raise ValueError(f"unexpected Harvard slice module: {module_slug}")
        return ""
    raise ValueError(f"unknown advanced group: {group}")


def expected_locator_hash(
    group: str,
    source_id: str,
    module_slug: str,
    ordinal: int,
    record: Mapping[str, Any],
) -> str:
    suffix = expected_locator_suffix(group, source_id, module_slug, record)
    return sha256_text(f"{group}|{source_id}|{suffix}|{ordinal}")


def top_level_outline_ranges(path: Path) -> List[Dict[str, Any]]:
    """Return top-level bookmark page ranges without inspecting problem text."""

    reader = PdfReader(str(path))
    destinations = []
    for item in reader.outline:
        if isinstance(item, list):
            continue
        try:
            page = reader.get_destination_page_number(item) + 1
        except Exception:
            continue
        destinations.append({"label": str(getattr(item, "title", "")).strip(), "start": page})
    if not destinations:
        return []
    if any(current["start"] >= following["start"] for current, following in zip(destinations, destinations[1:])):
        return []
    page_count = len(reader.pages)
    ranges = []
    for index, destination in enumerate(destinations):
        end = destinations[index + 1]["start"] - 1 if index + 1 < len(destinations) else page_count
        ranges.append({"label": destination["label"], "start": destination["start"], "end": end})
    return ranges


def umd_atomic_position(
    ordinal: int,
    verified_question_count: int,
    outline_ranges: Sequence[Mapping[str, Any]],
) -> Optional[Dict[str, Any]]:
    """Map a UMD aggregate ordinal only when bookmarks and six-question audit agree."""

    if ordinal < 1 or verified_question_count <= 0 or verified_question_count % 6:
        return None
    if len(outline_ranges) * 6 != verified_question_count or ordinal > verified_question_count:
        return None
    sitting_index = (ordinal - 1) // 6
    problem_ordinal = (ordinal - 1) % 6 + 1
    sitting = outline_ranges[sitting_index]
    return {
        "source_document_index": sitting_index + 1,
        "source_document_label": str(sitting["label"]),
        "document_problem_ordinal": problem_ordinal,
        "pdf_page_range_start": int(sitting["start"]),
        "pdf_page_range_end": int(sitting["end"]),
    }


def manifest_ordered_file_position(
    ordinal: int,
    verified_question_count: int,
    question_files: Sequence[Mapping[str, Any]],
) -> Optional[Tuple[Mapping[str, Any], int, int]]:
    """Resolve an aggregate ordinal through an exact per-file count partition.

    The file sequence must already be in manifest order.  Resolution is refused
    if any question file lacks a positive count or if the cumulative counts do
    not exactly equal the source-level verified count.
    """

    if ordinal < 1 or ordinal > verified_question_count or not question_files:
        return None
    counts = [row.get("question_count_in_document") for row in question_files]
    if any(not isinstance(count, int) or count <= 0 for count in counts):
        return None
    if sum(counts) != verified_question_count:
        return None
    cursor = 0
    for document_index, (row, count) in enumerate(zip(question_files, counts), start=1):
        if ordinal <= cursor + count:
            return row, ordinal - cursor, document_index
        cursor += count
    return None


def file_identity_bundle(files: Sequence[Mapping[str, Any]]) -> str:
    identities = sorted(
        {
            (str(row["workspace_relative_path"]), str(row["expected_sha256"]), str(row["role"]))
            for row in files
        }
    )
    return canonical_sha256(identities)


def _a_files(source: Mapping[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for index, item in enumerate(source["files"], start=1):
        rows.append(
            {
                "mother_group": "advanced_a",
                "source_id": source["source_id"],
                "source_file_index": index,
                "source_root": ADVANCED_A_ROOT,
                "manifest_relative_path": item["relative_path"],
                "role": item["role"],
                "artifact_kind": "pdf",
                "expected_sha256": item["sha256"],
                "expected_bytes": parse_int(item.get("bytes")),
                "expected_pages": parse_int(item.get("pages")),
                "question_count_in_document": parse_int(item.get("auto_top_level_question_count")),
                "question_count_basis": item.get("count_method"),
                "duplicate_of": None,
            }
        )
    return rows


def _b_archive_inner_question_files(record: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Build a hash-bound inner-PDF partition for a reviewed MIT ZIP source.

    No extracted text enters the output.  The static part records only reviewed
    problem counts and a filename classifier; paths, sizes, pages, and SHA-256
    values are recomputed from members of the manifest-bound archive.
    """

    source_id = str(record["source_id"])
    partition = MIT_ZIP_ATOMIC_PARTITIONS.get(source_id)
    if partition is None:
        return []
    archive_relative_path = str(record["local_path"])
    archive_path = safe_source_path(ADVANCED_B_ROOT, archive_relative_path)
    if sha256_file(archive_path) != record["sha256"]:
        raise ValueError(f"refusing inner-PDF mapping from manifest-mismatched archive: {source_id}")
    filename_pattern = re.compile(str(partition["filename_regex"]))
    expected_counts = {int(key): int(value) for key, value in partition["question_counts"].items()}
    selected: Dict[int, Tuple[zipfile.ZipInfo, bytes]] = {}
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            basename = PurePosixPath(member.filename).name
            if "sol_" in basename.lower():
                continue
            match = filename_pattern.search(basename)
            if match is None:
                continue
            document_number = int(match.group("document_number"))
            if document_number in selected:
                raise ValueError(f"duplicate MIT archive document number {source_id}:{document_number}")
            selected[document_number] = (member, archive.read(member))

    if set(selected) != set(expected_counts):
        raise ValueError(
            f"MIT archive document set mismatch for {source_id}: "
            f"expected {sorted(expected_counts)}, found {sorted(selected)}"
        )
    manifest_document_count = parse_int(record.get("seed_document_count"))
    if manifest_document_count != len(selected):
        raise ValueError(
            f"MIT archive document count mismatch for {source_id}: "
            f"manifest={manifest_document_count}, partition={len(selected)}"
        )
    manifest_question_count = parse_int(record.get("question_count_lower_bound") or record.get("question_count"))
    if manifest_question_count != sum(expected_counts.values()):
        raise ValueError(
            f"MIT archive question count mismatch for {source_id}: "
            f"manifest={manifest_question_count}, partition={sum(expected_counts.values())}"
        )

    archive_parent = PurePosixPath(archive_relative_path).parent
    rows = []
    for file_index, document_number in enumerate(sorted(selected), start=2):
        member, content = selected[document_number]
        extracted_relative_path = (archive_parent / source_id / PurePosixPath(member.filename)).as_posix()
        # Resolve now as a path-safety assertion; existence and byte identity
        # are independently checked by audit_source_file.
        safe_source_path(ADVANCED_B_ROOT, extracted_relative_path)
        rows.append(
            {
                "mother_group": "advanced_b",
                "source_id": source_id,
                "source_file_index": file_index,
                "source_root": ADVANCED_B_ROOT,
                "manifest_relative_path": extracted_relative_path,
                "role": "question",
                "artifact_kind": "pdf",
                "expected_sha256": hashlib.sha256(content).hexdigest(),
                "expected_bytes": member.file_size,
                "expected_pages": len(PdfReader(io.BytesIO(content)).pages),
                "question_count_in_document": expected_counts[document_number],
                "question_count_basis": partition["count_basis"],
                "source_document_label": f"{partition['document_label_prefix']}_{document_number}",
                "natural_document_number": document_number,
                "parent_archive_manifest_relative_path": archive_relative_path,
                "parent_archive_expected_sha256": record["sha256"],
                "archive_member_path": PurePosixPath(member.filename).as_posix(),
                "archive_member_crc32": f"{member.CRC:08x}",
                "duplicate_of": None,
            }
        )
    return rows


def _b_files(record: Mapping[str, Any]) -> List[Dict[str, Any]]:
    is_archive = str(record["local_path"]).lower().endswith(".zip")
    rows = [
        {
            "mother_group": "advanced_b",
            "source_id": record["source_id"],
            "source_file_index": 1,
            "source_root": ADVANCED_B_ROOT,
            "manifest_relative_path": record["local_path"],
            "role": "source_archive" if is_archive else "question",
            "artifact_kind": "zip_archive" if is_archive else "pdf",
            "expected_sha256": record["sha256"],
            "expected_bytes": parse_int(record.get("bytes")),
            "expected_pages": None if is_archive else parse_int(record.get("pages")),
            "question_count_in_document": None if is_archive else parse_int(
                record.get("question_count_lower_bound") or record.get("question_count")
            ),
            "question_count_basis": None if is_archive else record.get("count_kind"),
            "duplicate_of": None,
        }
    ]
    if is_archive:
        rows.extend(_b_archive_inner_question_files(record))
    return rows


def _c_files(source_id: str, rows: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    output = []
    for index, item in enumerate((row for row in rows if row["source_id"] == source_id), start=1):
        output.append(
            {
                "mother_group": "advanced_c",
                "source_id": source_id,
                "source_file_index": index,
                "source_root": ADVANCED_C_ROOT,
                "manifest_relative_path": item["relative_path"],
                "role": item["role"],
                "artifact_kind": "pdf",
                "expected_sha256": item["sha256"],
                "expected_bytes": parse_int(item.get("bytes")),
                "expected_pages": parse_int(item.get("pages")),
                "question_count_in_document": parse_int(item.get("question_count_in_document")),
                "question_count_basis": item.get("question_count_basis"),
                "duplicate_of": item.get("duplicate_of") or None,
            }
        )
    return output


def load_source_catalog(
    a_manifest_path: Path,
    b_manifest_path: Path,
    c_manifest_path: Path,
    c_files_path: Path,
) -> Tuple[Dict[Tuple[str, str], Dict[str, Any]], Dict[str, str]]:
    a_manifest = load_json(a_manifest_path)
    b_manifest = load_json(b_manifest_path)
    c_manifest = load_json(c_manifest_path)
    with c_files_path.open("r", encoding="utf-8-sig", newline="") as handle:
        c_file_rows = list(csv.DictReader(handle))

    catalog: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for source in a_manifest["sources"]:
        catalog[("advanced_a", source["source_id"])] = {
            "record": source,
            "record_sha256": canonical_sha256(source),
            "files": _a_files(source),
        }
    for record in b_manifest["records"]:
        catalog[("advanced_b", record["source_id"])] = {
            "record": record,
            "record_sha256": canonical_sha256(record),
            "files": _b_files(record),
        }
    for source in c_manifest["sources"]:
        catalog[("advanced_c", source["id"])] = {
            "record": source,
            "record_sha256": canonical_sha256(source),
            "files": _c_files(source["id"], c_file_rows),
        }
    manifest_hashes = {
        "advanced_a": sha256_file(a_manifest_path),
        "advanced_b": sha256_file(b_manifest_path),
        "advanced_c": sha256_file(c_manifest_path),
    }
    return catalog, manifest_hashes


def audit_source_file(row: Mapping[str, Any]) -> Dict[str, Any]:
    path = safe_source_path(Path(row["source_root"]), str(row["manifest_relative_path"]))
    result = {
        key: value
        for key, value in row.items()
        if key != "source_root"
    }
    result["workspace_relative_path"] = workspace_relative(path)
    result["exists"] = path.is_file()
    result["actual_sha256"] = None
    result["sha256_match"] = False
    result["actual_bytes"] = None
    result["bytes_match"] = False
    result["actual_pages"] = None
    result["pages_match"] = None
    result["archive_crc_valid"] = None
    result["read_error"] = None
    if path.is_file():
        try:
            result["actual_sha256"] = sha256_file(path)
            result["actual_bytes"] = path.stat().st_size
            result["sha256_match"] = result["actual_sha256"] == row["expected_sha256"]
            result["bytes_match"] = (
                row["expected_bytes"] is None or result["actual_bytes"] == row["expected_bytes"]
            )
            if row["artifact_kind"] == "pdf":
                result["actual_pages"] = len(PdfReader(str(path)).pages)
                result["pages_match"] = (
                    row["expected_pages"] is None or result["actual_pages"] == row["expected_pages"]
                )
            elif row["artifact_kind"] == "zip_archive":
                with zipfile.ZipFile(path) as archive:
                    result["archive_crc_valid"] = archive.testzip() is None
            else:
                raise ValueError(f"unsupported source artifact kind: {row['artifact_kind']}")
        except Exception as error:  # preserve a metadata-only failure record
            result["read_error"] = f"{type(error).__name__}: {error}"
    result["integrity_status"] = (
        "PASS"
        if result["exists"] and result["sha256_match"] and result["bytes_match"]
        and (result["pages_match"] is not False) and (result["archive_crc_valid"] is not False)
        and result["read_error"] is None
        else "FAIL"
    )
    result["source_file_record_sha256"] = canonical_sha256(
        {
            "mother_group": result["mother_group"],
            "source_id": result["source_id"],
            "path": result["workspace_relative_path"],
            "sha256": result["expected_sha256"],
            "role": result["role"],
        }
    )
    return result


def candidate_mother_files(group: str, source_id: str, files: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    if group == "advanced_a":
        return [dict(row) for row in files if row["role"] == "question"]
    if group == "advanced_b":
        question_files = [dict(row) for row in files if row["role"] == "question"]
        return question_files or [dict(row) for row in files]
    if group == "advanced_c":
        # Some C sources put problem statements in solution/support PDFs.  The
        # per-document count is the only safe metadata signal for those files.
        selected = [
            dict(row)
            for row in files
            if (row.get("question_count_in_document") or 0) > 0 or row["role"] in {"question", "support"}
        ]
        return selected
    raise ValueError(group)


def audit_locator(
    queue_row: Mapping[str, Any],
    source: Mapping[str, Any],
    manifest_hash: str,
    file_lookup: Mapping[Tuple[str, str, str], Mapping[str, Any]],
    outline_cache: Dict[str, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    mother = queue_row["mother_source"]
    group = mother["mother_group"]
    source_id = mother["source_id"]
    module_slug = queue_row["module_slug"]
    ordinal = int(mother["source_unit_ordinal"])
    record = source["record"]
    files = source["files"]
    mother_files = candidate_mother_files(group, source_id, files)
    expected_hash = expected_locator_hash(group, source_id, module_slug, ordinal, record)
    queue_manifest_hash = mother.get("manifest_sha256")
    row: Dict[str, Any] = {
        "slot_id": queue_row["slot_id"],
        "module_slug": module_slug,
        "mother_group": group,
        "source_id": source_id,
        "source_unit_ordinal": ordinal,
        "source_locator_hash": mother["source_locator_hash"],
        "expected_source_locator_hash": expected_hash,
        "locator_hash_valid": mother["source_locator_hash"] == expected_hash,
        "queue_manifest_sha256": queue_manifest_hash,
        "actual_manifest_sha256": manifest_hash,
        "manifest_hash_valid": queue_manifest_hash == manifest_hash,
        "source_manifest_record_sha256": source["record_sha256"],
        "resolution_status": "aggregate_source_unresolved",
        "resolution_level": "source_bundle_only",
        "source_file_path": None,
        "source_file_sha256": None,
        "source_file_integrity_status": None,
        "source_archive_path": None,
        "source_archive_sha256": None,
        "source_archive_integrity_status": None,
        "archive_member_path": None,
        "document_problem_ordinal": None,
        "source_document_index": None,
        "source_document_label": None,
        "pdf_page": None,
        "pdf_page_range_start": None,
        "pdf_page_range_end": None,
        "page_resolution_status": "not_available",
        "candidate_pdf_count": len(mother_files),
        "candidate_pdf_bundle_sha256": file_identity_bundle(mother_files),
        "evidence_basis": "manifest source record and selected-PDF inventory",
        "unresolved_reason": "queue ordinal has no recorded ordinal-to-PDF binding",
        "contains_problem_text": False,
    }

    if (
        group == "advanced_b"
        and not str(record["local_path"]).lower().endswith(".zip")
        and mother_files[0]["artifact_kind"] == "pdf"
    ):
        # For one-PDF B records, the locator suffix is the file SHA, so both
        # the PDF and its within-document ordinal are cryptographically bound.
        exact_file = mother_files[0]
        audited = file_lookup[(group, source_id, exact_file["workspace_relative_path"])]
        row.update(
            {
                "resolution_status": "exact_pdf_and_document_problem_ordinal",
                "resolution_level": "atomic_without_exact_page",
                "source_file_path": exact_file["workspace_relative_path"],
                "source_file_sha256": exact_file["expected_sha256"],
                "source_file_integrity_status": audited["integrity_status"],
                "document_problem_ordinal": ordinal,
                "page_resolution_status": "manifest_has_no_per-problem_page_map",
                "candidate_pdf_count": 1,
                "evidence_basis": "one-file source record; locator suffix equals PDF SHA-256; per-document verified count",
                "unresolved_reason": None,
            }
        )
        return row

    if group == "advanced_b" and str(record["local_path"]).lower().endswith(".zip"):
        archive = next(file_row for file_row in files if file_row["artifact_kind"] == "zip_archive")
        audited = file_lookup[(group, source_id, archive["workspace_relative_path"])]
        verified_count = parse_int(record.get("question_count_lower_bound") or record.get("question_count"))
        position = (
            manifest_ordered_file_position(ordinal, verified_count, mother_files)
            if verified_count is not None and all(row["artifact_kind"] == "pdf" for row in mother_files)
            else None
        )
        if position is not None:
            exact_file, local_ordinal, document_index = position
            audited_pdf = file_lookup[(group, source_id, exact_file["workspace_relative_path"])]
            row.update(
                {
                    "resolution_status": "exact_archive_member_pdf_and_document_problem_ordinal",
                    "resolution_level": "atomic_without_exact_page",
                    "source_file_path": exact_file["workspace_relative_path"],
                    "source_file_sha256": exact_file["expected_sha256"],
                    "source_file_integrity_status": audited_pdf["integrity_status"],
                    "source_archive_path": archive["workspace_relative_path"],
                    "source_archive_sha256": archive["expected_sha256"],
                    "source_archive_integrity_status": audited["integrity_status"],
                    "archive_member_path": exact_file["archive_member_path"],
                    "document_problem_ordinal": local_ordinal,
                    "source_document_index": document_index,
                    "source_document_label": exact_file["source_document_label"],
                    "page_resolution_status": "reviewed_partition_has_no_per-problem_page_map",
                    "candidate_pdf_count": len(mother_files),
                    "candidate_pdf_bundle_sha256": file_identity_bundle(mother_files),
                    "evidence_basis": (
                        "manifest fixes ZIP SHA-256; archive member bytes fix inner-PDF SHA-256; "
                        "natural assignment-number order and reviewed per-document counts form "
                        "an exact partition of the manifest question count"
                    ),
                    "unresolved_reason": None,
                }
            )
            return row

        # Unreviewed ZIP sources retain the conservative bundle-only result.
        row.update(
            {
                "resolution_status": "archive_bundle_unresolved",
                "resolution_level": "source_bundle_only",
                "source_file_path": archive["workspace_relative_path"],
                "source_file_sha256": archive["expected_sha256"],
                "source_file_integrity_status": audited["integrity_status"],
                "source_archive_path": archive["workspace_relative_path"],
                "source_archive_sha256": archive["expected_sha256"],
                "source_archive_integrity_status": audited["integrity_status"],
                "candidate_pdf_count": int(record.get("seed_document_count") or 0),
                "candidate_pdf_bundle_sha256": None,
                "evidence_basis": "locator suffix equals ZIP SHA-256; manifest reports only aggregate seed-document count/pages",
                "unresolved_reason": "manifest omits selected inner-PDF paths, hashes, and ordinal-to-PDF mapping",
            }
        )
        return row

    if group == "advanced_a" and source_id not in UMD_SIX_PROBLEM_ARCHIVES:
        verified_count = parse_int(record.get("question_count_audit", {}).get("verified_question_count"))
        position = (
            manifest_ordered_file_position(ordinal, verified_count, mother_files)
            if verified_count is not None
            else None
        )
        if position is not None:
            exact_file, local_ordinal, document_index = position
            audited = file_lookup[(group, source_id, exact_file["workspace_relative_path"])]
            row.update(
                {
                    "resolution_status": "exact_pdf_and_document_problem_ordinal",
                    "resolution_level": "atomic_without_exact_page",
                    "source_file_path": exact_file["workspace_relative_path"],
                    "source_file_sha256": exact_file["expected_sha256"],
                    "source_file_integrity_status": audited["integrity_status"],
                    "document_problem_ordinal": local_ordinal,
                    "source_document_index": document_index,
                    "page_resolution_status": "manifest_has_no_per-problem_page_map",
                    "evidence_basis": "question files in manifest order; every per-file count is positive; cumulative count exactly equals verified source count",
                    "unresolved_reason": None,
                }
            )
        return row

    if group == "advanced_c":
        # files.csv is atomic enough only when every row explicitly classified
        # as a question PDF has a positive count and those counts sum exactly
        # to the manifest's source-level problem count.  Solution/support rows
        # are never used to repair an incomplete question-PDF partition.
        question_files = [file_row for file_row in files if file_row["role"] == "question"]
        manifest_count = parse_int(record.get("problem_count", {}).get("value"))
        position = (
            manifest_ordered_file_position(ordinal, manifest_count, question_files)
            if manifest_count is not None
            else None
        )
        if position is not None:
            exact_file, local_ordinal, document_index = position
            audited = file_lookup[(group, source_id, exact_file["workspace_relative_path"])]
            row.update(
                {
                    "resolution_status": "exact_pdf_and_document_problem_ordinal",
                    "resolution_level": "atomic_without_exact_page",
                    "source_file_path": exact_file["workspace_relative_path"],
                    "source_file_sha256": exact_file["expected_sha256"],
                    "source_file_integrity_status": audited["integrity_status"],
                    "document_problem_ordinal": local_ordinal,
                    "source_document_index": document_index,
                    "page_resolution_status": "files_csv_has_no_per-problem_page_map",
                    "candidate_pdf_count": len(question_files),
                    "candidate_pdf_bundle_sha256": file_identity_bundle(question_files),
                    "evidence_basis": "question PDFs in files.csv order; every question PDF count is positive; cumulative count exactly equals manifest problem_count",
                    "unresolved_reason": None,
                }
            )
            return row

    if group == "advanced_a" and source_id in UMD_SIX_PROBLEM_ARCHIVES and len(mother_files) == 1:
        exact_file = mother_files[0]
        audited = file_lookup[(group, source_id, exact_file["workspace_relative_path"])]
        audit_count = int(record["question_count_audit"]["verified_question_count"])
        path = ROOT / exact_file["workspace_relative_path"]
        if exact_file["workspace_relative_path"] not in outline_cache:
            outline_cache[exact_file["workspace_relative_path"]] = top_level_outline_ranges(path)
        position = umd_atomic_position(ordinal, audit_count, outline_cache[exact_file["workspace_relative_path"]])
        row.update(
            {
                "source_file_path": exact_file["workspace_relative_path"],
                "source_file_sha256": exact_file["expected_sha256"],
                "source_file_integrity_status": audited["integrity_status"],
                "candidate_pdf_count": 1,
            }
        )
        if position is not None:
            row.update(position)
            row.update(
                {
                    "resolution_status": "exact_pdf_sitting_and_problem_ordinal",
                    "resolution_level": "atomic_with_sitting_page_range",
                    "page_resolution_status": "bookmarked_exam_sitting_range_only",
                    "evidence_basis": "single aggregate PDF; strictly increasing top-level bookmarks; manifest audit fixes six problems per sitting",
                    "unresolved_reason": None,
                }
            )
        else:
            row.update(
                {
                    "resolution_status": "exact_pdf_aggregate_ordinal_only",
                    "resolution_level": "exact_pdf_only",
                    "evidence_basis": "single aggregate PDF, but bookmark/count evidence did not establish an atomic sitting map",
                    "unresolved_reason": "cannot validate six-problem bookmark partition",
                }
            )
        return row

    if group == "advanced_c" and source_id == "harvard_quals_2019_2026":
        row.update(
            {
                "resolution_status": "synthetic_topic_slice_unresolved",
                "resolution_level": "source_bundle_only",
                "evidence_basis": "manifest aggregate plus queue AT/AG or DG synthetic slice",
                "unresolved_reason": "no atomic table binds synthetic topic-slice ordinal to a PDF and tagged problem",
            }
        )
    return row


def metadata_only_guard(rows: Iterable[Mapping[str, Any]]) -> None:
    forbidden = {"problem", "question", "solution", "answer", "prompt", "statement", "final_answer"}
    for row in rows:
        for key in row:
            if key == "contains_problem_text":
                continue
            normalized = key.lower()
            if normalized in forbidden or normalized.endswith("_text"):
                raise ValueError(f"metadata audit unexpectedly contains text-bearing key: {key}")


def run(args: argparse.Namespace) -> int:
    queue = [
        row
        for row in load_jsonl(args.queue)
        if row.get("mother_source", {}).get("mother_group") in ADVANCED_GROUPS
    ]
    if len(queue) != args.expected_slots:
        raise ValueError(f"expected {args.expected_slots} advanced slots, found {len(queue)}")
    if len({row["mother_source"]["source_locator_hash"] for row in queue}) != len(queue):
        raise ValueError("advanced queue contains duplicate source locator hashes")

    catalog, manifest_hashes = load_source_catalog(
        args.advanced_a_manifest,
        args.advanced_b_manifest,
        args.advanced_c_manifest,
        args.advanced_c_files,
    )
    selected_keys = sorted(
        {(row["mother_source"]["mother_group"], row["mother_source"]["source_id"]) for row in queue}
    )
    missing_sources = [key for key in selected_keys if key not in catalog]
    if missing_sources:
        raise ValueError(f"queue sources absent from manifests: {missing_sources}")

    selected_files = []
    for key in selected_keys:
        selected_files.extend(catalog[key]["files"])
    file_audit = [audit_source_file(row) for row in selected_files]
    file_audit.sort(key=lambda row: (row["mother_group"], row["source_id"], row["workspace_relative_path"]))
    file_lookup = {
        (row["mother_group"], row["source_id"], row["workspace_relative_path"]): row
        for row in file_audit
    }

    # Replace catalog file records with their workspace-relative, audited form.
    by_source = defaultdict(list)
    for row in file_audit:
        by_source[(row["mother_group"], row["source_id"])].append(row)
    for key in selected_keys:
        catalog[key]["files"] = sorted(by_source[key], key=lambda row: row["source_file_index"])

    outline_cache: Dict[str, List[Dict[str, Any]]] = {}
    locator_audit = []
    for queue_row in queue:
        mother = queue_row["mother_source"]
        key = (mother["mother_group"], mother["source_id"])
        locator_audit.append(
            audit_locator(
                queue_row,
                catalog[key],
                manifest_hashes[mother["mother_group"]],
                file_lookup,
                outline_cache,
            )
        )
    locator_audit.sort(key=lambda row: row["slot_id"])
    metadata_only_guard(locator_audit)
    metadata_only_guard(file_audit)

    integrity_failures = [row for row in file_audit if row["integrity_status"] != "PASS"]
    locator_failures = [row for row in locator_audit if not row["locator_hash_valid"]]
    manifest_failures = [row for row in locator_audit if not row["manifest_hash_valid"]]
    unresolved = [row for row in locator_audit if row["resolution_level"] == "source_bundle_only"]
    summary = {
        "status": (
            "FAIL"
            if integrity_failures or locator_failures or manifest_failures
            else "PASS_WITH_DECLARED_GAPS" if unresolved else "PASS"
        ),
        "contains_problem_text": False,
        "advanced_slot_count": len(locator_audit),
        "expected_advanced_slot_count": args.expected_slots,
        "group_slot_counts": dict(sorted(Counter(row["mother_group"] for row in locator_audit).items())),
        "module_slot_counts": dict(sorted(Counter(row["module_slug"] for row in locator_audit).items())),
        "resolution_counts": dict(sorted(Counter(row["resolution_status"] for row in locator_audit).items())),
        "resolution_level_counts": dict(sorted(Counter(row["resolution_level"] for row in locator_audit).items())),
        "exact_pdf_count": sum(row["resolution_level"].startswith("atomic_") for row in locator_audit),
        "problem_ordinal_resolved_count": sum(row["document_problem_ordinal"] is not None for row in locator_audit),
        "exact_page_count": sum(row["pdf_page"] is not None for row in locator_audit),
        "sitting_page_range_count": sum(row["pdf_page_range_start"] is not None for row in locator_audit),
        "unresolved_or_synthetic_count": len(unresolved),
        "locator_hash_failure_count": len(locator_failures),
        "manifest_hash_failure_count": len(manifest_failures),
        "selected_source_count": len(selected_keys),
        "selected_source_artifact_record_count": len(file_audit),
        "selected_pdf_record_count": sum(row["artifact_kind"] == "pdf" for row in file_audit),
        "unique_selected_pdf_sha256_count": len(
            {row["expected_sha256"] for row in file_audit if row["artifact_kind"] == "pdf"}
        ),
        "unique_source_artifact_sha256_count": len({row["expected_sha256"] for row in file_audit}),
        "source_artifact_kind_counts": dict(sorted(Counter(row["artifact_kind"] for row in file_audit).items())),
        "archive_bound_slot_count": sum(row["source_archive_sha256"] is not None for row in locator_audit),
        "archive_atomic_resolved_slot_count": sum(
            row["resolution_status"] == "exact_archive_member_pdf_and_document_problem_ordinal"
            for row in locator_audit
        ),
        "archive_sources_missing_inner_pdf_hash_table_count": len(
            {
                row["source_id"]
                for row in locator_audit
                if row["resolution_status"] == "archive_bundle_unresolved"
            }
        ),
        "file_integrity_pass_count": len(file_audit) - len(integrity_failures),
        "file_integrity_failure_count": len(integrity_failures),
        "selected_pdf_integrity_pass_count": sum(
            row["artifact_kind"] == "pdf" and row["integrity_status"] == "PASS" for row in file_audit
        ),
        "selected_pdf_integrity_failure_count": sum(
            row["artifact_kind"] == "pdf" and row["integrity_status"] != "PASS" for row in file_audit
        ),
        "archive_integrity_pass_count": sum(
            row["artifact_kind"] == "zip_archive" and row["integrity_status"] == "PASS" for row in file_audit
        ),
        "archive_integrity_failure_count": sum(
            row["artifact_kind"] == "zip_archive" and row["integrity_status"] != "PASS" for row in file_audit
        ),
        "input_sha256": {
            "authoring_queue": sha256_file(args.queue),
            "advanced_a_manifest": sha256_file(args.advanced_a_manifest),
            "advanced_b_manifest": sha256_file(args.advanced_b_manifest),
            "advanced_c_manifest": sha256_file(args.advanced_c_manifest),
            "advanced_c_files": sha256_file(args.advanced_c_files),
        },
    }

    locator_path = args.output_dir / "atomic_locator_audit.jsonl"
    file_path = args.output_dir / "source_file_audit.jsonl"
    summary_path = args.output_dir / "summary.json"
    locator_text = "".join(canonical_json(row) + "\n" for row in locator_audit)
    file_text = "".join(canonical_json(row) + "\n" for row in file_audit)
    summary_text = json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    atomic_write(locator_path, locator_text)
    atomic_write(file_path, file_text)
    atomic_write(summary_path, summary_text)
    run_manifest = {
        "status": summary["status"],
        "script_sha256": sha256_file(Path(__file__)),
        "input_sha256": summary["input_sha256"],
        "output_sha256": {
            "atomic_locator_audit.jsonl": sha256_file(locator_path),
            "source_file_audit.jsonl": sha256_file(file_path),
            "summary.json": sha256_file(summary_path),
        },
    }
    atomic_write(
        args.output_dir / "run_manifest.json",
        json.dumps(run_manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
    )
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    return 2 if summary["status"] == "FAIL" else 0


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    result.add_argument("--advanced-a-manifest", type=Path, default=DEFAULT_A_MANIFEST)
    result.add_argument("--advanced-b-manifest", type=Path, default=DEFAULT_B_MANIFEST)
    result.add_argument("--advanced-c-manifest", type=Path, default=DEFAULT_C_MANIFEST)
    result.add_argument("--advanced-c-files", type=Path, default=DEFAULT_C_FILES)
    result.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    result.add_argument("--expected-slots", type=int, default=EXPECTED_ADVANCED_SLOTS)
    return result


if __name__ == "__main__":
    raise SystemExit(run(parser().parse_args()))
