#!/usr/bin/env python3
"""Build metadata-only atomic evidence for Harvard quals and MIT 18.700.

The Advanced-C manifest deliberately records these two sources at aggregate
level.  This helper closes only the queue slots whose physical PDF and
top-level marker can be proved from the local, hash-pinned source files.  It
extracts text transiently to locate markers, but never writes problem or
solution text.

Harvard ordering contract
-------------------------
The manifest defines a 90-item synthetic subset as 30 AT, then 30 AG, then
30 DG items.  Within each tag, PDFs are ordered by their ``files.csv`` relative
path and markers retain document order.  This exactly matches queue ordinals
1-30 (AT), 31-60 (AG), and 61-90 (DG).

MIT ordering contract
---------------------
The source is nine numbered problem sets.  PDFs are ordered by the problem-set
number parsed from their filenames and then by the numbered top-level marker.
The two PS9 copies are irrelevant to the selected first eight queue ordinals;
the hash-prefixed OCW copy is the canonical PS9 record for aggregate checks.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
ADVANCED_C_ROOT = ROOT / "tmp" / "testset_v1_sources" / "Advanced-C"
DEFAULT_QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
DEFAULT_FILES = ADVANCED_C_ROOT / "files.csv"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_harvard_mit_atomic_evidence"

HARVARD_SOURCE_ID = "harvard_quals_2019_2026"
MIT_SOURCE_ID = "mit_18_700_f13"
HARVARD_TAGS = ("AT", "AG", "DG")
HARVARD_ALL_TAG_COUNTS = {"A": 3, "AG": 3, "AT": 3, "CA": 3, "DG": 3, "RA": 3}
HARVARD_MARKER = re.compile(r"^\s*(\d+)\.\s*\(([A-Z]{1,4})\)", re.MULTILINE)
MIT_MARKER = re.compile(r"^\s*(\d+)\.\s+(?:\(\d+\s+points?\))?", re.MULTILINE | re.IGNORECASE)
MIT_PS_NUMBER = re.compile(r"ps(\d+)\.pdf$", re.IGNORECASE)
EXPECTED_QUEUE_COUNTS = {HARVARD_SOURCE_ID: 53, MIT_SOURCE_ID: 8}
EXPECTED_MIT_COUNTS = {1: 7, 2: 7, 3: 6, 4: 6, 5: 6, 6: 5, 7: 5, 8: 2, 9: 3}

HARVARD_ORDERING_CONTRACT = {
    "contract_id": "harvard_tag_major_files_csv_path_marker_order_v1",
    "tag_blocks": ["AT:1-30", "AG:31-60", "DG:61-90"],
    "document_order": "files.csv relative_path ascending among fully tagged PDFs",
    "within_document_order": "top-level tagged marker order",
}
MIT_ORDERING_CONTRACT = {
    "contract_id": "mit_18_700_problem_set_then_marker_order_v1",
    "document_order": "problem-set number ascending",
    "within_document_order": "top-level printed problem number ascending",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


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


def load_files(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def safe_path(relative_path: str) -> Path:
    candidate = (ADVANCED_C_ROOT / relative_path).resolve()
    candidate.relative_to(ADVANCED_C_ROOT.resolve())
    return candidate


def workspace_relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def metadata_only_guard(rows: Iterable[Mapping[str, Any]]) -> None:
    forbidden = {"problem", "question", "solution", "answer", "prompt", "statement", "final_answer"}

    def visit(value: Any) -> None:
        if isinstance(value, Mapping):
            for key, nested in value.items():
                normalized = str(key).lower()
                if normalized != "contains_problem_text" and (
                    normalized in forbidden or normalized.endswith("_text")
                ):
                    raise ValueError(f"metadata output unexpectedly contains text-bearing key: {key}")
                visit(nested)
        elif isinstance(value, (list, tuple)):
            for nested in value:
                visit(nested)

    for row in rows:
        visit(row)


def expected_source_locator_hash(queue_row: Mapping[str, Any]) -> str:
    mother = queue_row["mother_source"]
    source_id = str(mother["source_id"])
    if source_id == HARVARD_SOURCE_ID:
        locator_suffix = "DG_slice" if queue_row["module_slug"] == "differential_geometry" else "AT_AG_slice"
    elif source_id == MIT_SOURCE_ID:
        locator_suffix = ""
    else:
        raise ValueError(f"unsupported source for locator recomputation: {source_id}")
    locator = f"advanced_c|{source_id}|{locator_suffix}|{int(mother['source_unit_ordinal'])}"
    return hashlib.sha256(locator.encode("utf-8")).hexdigest()


def _marker_rows(path: Path, pattern: re.Pattern[str], tagged: bool) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for page_number, page in enumerate(PdfReader(str(path)).pages, start=1):
        page_marker_index = 0
        for match in pattern.finditer(page.extract_text() or ""):
            page_marker_index += 1
            rows.append(
                {
                    "document_problem_ordinal": len(rows) + 1,
                    "printed_problem_number": int(match.group(1)),
                    "topic_tag": match.group(2) if tagged else None,
                    "pdf_start_page": page_number,
                    "marker_ordinal_on_page": page_marker_index,
                }
            )
    for index, row in enumerate(rows):
        following = rows[index + 1] if index + 1 < len(rows) else None
        row["boundary_end_kind"] = "next_top_level_marker" if following else "end_of_document"
        row["next_marker_start_page"] = following["pdf_start_page"] if following else None
        row["next_document_problem_ordinal"] = following["document_problem_ordinal"] if following else None
    return rows


def harvard_slice_position(ordinal: int) -> Tuple[str, int]:
    if ordinal < 1 or ordinal > 90:
        raise ValueError(f"Harvard subset ordinal must be 1-90, got {ordinal}")
    block = (ordinal - 1) // 30
    return HARVARD_TAGS[block], (ordinal - 1) % 30 + 1


def cumulative_position(ordinal: int, counts: Sequence[Tuple[int, int]]) -> Tuple[int, int]:
    if ordinal < 1:
        raise ValueError(f"ordinal must be positive, got {ordinal}")
    cursor = 0
    for document_number, count in counts:
        if ordinal <= cursor + count:
            return document_number, ordinal - cursor
        cursor += count
    raise ValueError(f"ordinal {ordinal} exceeds cumulative count {cursor}")


def _verify_file(row: Mapping[str, str]) -> Tuple[Path, str]:
    path = safe_path(row["relative_path"])
    if not path.is_file():
        raise ValueError(f"missing source file: {path}")
    actual = sha256_file(path)
    if actual != row["sha256"]:
        raise ValueError(f"source SHA-256 mismatch: {path}")
    return path, actual


def build_harvard_index(file_rows: Sequence[Mapping[str, str]]) -> Tuple[Dict[int, Dict[str, Any]], Dict[str, Any]]:
    source_rows = sorted(
        (row for row in file_rows if row["source_id"] == HARVARD_SOURCE_ID),
        key=lambda row: row["relative_path"],
    )
    tagged_documents: List[Dict[str, Any]] = []
    untagged_documents: List[Dict[str, Any]] = []
    for source_document_index, row in enumerate(source_rows, start=1):
        path, actual_sha = _verify_file(row)
        markers = _marker_rows(path, HARVARD_MARKER, tagged=True)
        if not markers:
            untagged_documents.append(
                {
                    "source_file_path": workspace_relative(path),
                    "source_file_sha256": actual_sha,
                    "page_count": int(row["pages"]),
                    "exclusion_reason": "no abbreviated top-level topic tags; outside manifest 90-item tagged subset",
                }
            )
            continue
        counts = Counter(marker["topic_tag"] for marker in markers)
        if len(markers) != 18 or dict(counts) != HARVARD_ALL_TAG_COUNTS:
            raise ValueError(
                f"partially tagged or unexpected Harvard document: {path}; "
                f"markers={len(markers)}, tags={dict(counts)}"
            )
        tagged_documents.append(
            {
                "source_document_index": source_document_index,
                "source_file_path": workspace_relative(path),
                "source_file_sha256": actual_sha,
                "markers": markers,
            }
        )
    if len(tagged_documents) != 10:
        raise ValueError(f"expected 10 fully tagged Harvard documents, found {len(tagged_documents)}")

    indexed: Dict[int, Dict[str, Any]] = {}
    topic_totals: Dict[str, int] = {}
    for tag_block, tag in enumerate(HARVARD_TAGS):
        tagged_markers = []
        for document in tagged_documents:
            occurrence = 0
            for marker in document["markers"]:
                if marker["topic_tag"] != tag:
                    continue
                occurrence += 1
                tagged_markers.append(
                    {
                        **{key: value for key, value in document.items() if key != "markers"},
                        **marker,
                        "tag_occurrence_in_document": occurrence,
                    }
                )
        if len(tagged_markers) != 30:
            raise ValueError(f"expected 30 Harvard {tag} markers, found {len(tagged_markers)}")
        topic_totals[tag] = len(tagged_markers)
        for tag_index, marker in enumerate(tagged_markers, start=1):
            indexed[tag_block * 30 + tag_index] = marker

    return indexed, {
        "fully_tagged_document_count": len(tagged_documents),
        "excluded_untagged_document_count": len(untagged_documents),
        "excluded_untagged_documents": untagged_documents,
        "full_subset_topic_counts": topic_totals,
        "ordering_contract": HARVARD_ORDERING_CONTRACT,
        "ordering_contract_sha256": canonical_sha256(HARVARD_ORDERING_CONTRACT),
    }


def _mit_canonical_rows(file_rows: Sequence[Mapping[str, str]]) -> Dict[int, Mapping[str, str]]:
    grouped: Dict[int, List[Mapping[str, str]]] = defaultdict(list)
    for row in file_rows:
        if row["source_id"] != MIT_SOURCE_ID:
            continue
        match = MIT_PS_NUMBER.search(Path(row["relative_path"]).name)
        if not match:
            raise ValueError(f"MIT 18.700 file lacks problem-set number: {row['relative_path']}")
        grouped[int(match.group(1))].append(row)
    if set(grouped) != set(EXPECTED_MIT_COUNTS):
        raise ValueError(f"MIT problem-set coverage mismatch: {sorted(grouped)}")

    canonical: Dict[int, Mapping[str, str]] = {}
    for number, rows in grouped.items():
        expected = EXPECTED_MIT_COUNTS[number]
        if any(int(row["question_count_in_document"]) != expected for row in rows):
            raise ValueError(f"MIT PS{number} count mismatch")
        # Prefer the archive's hash-prefixed, course-labelled name when PS9 has
        # a second site-export copy.  Selected queue ordinals touch only PS1/2.
        canonical[number] = sorted(
            rows,
            key=lambda row: (
                not bool(re.match(r"^[0-9a-f]{32}_MIT18_700F13_ps\d+\.pdf$", Path(row["relative_path"]).name)),
                row["relative_path"],
            ),
        )[0]
    if sum(EXPECTED_MIT_COUNTS.values()) != 47:
        raise AssertionError("MIT 18.700 aggregate count contract changed")
    return canonical


def build_mit_index(file_rows: Sequence[Mapping[str, str]], selected_ordinals: Sequence[int]) -> Tuple[Dict[int, Dict[str, Any]], Dict[str, Any]]:
    canonical = _mit_canonical_rows(file_rows)
    counts = sorted(EXPECTED_MIT_COUNTS.items())
    indexed: Dict[int, Dict[str, Any]] = {}
    verified_files: Dict[int, Dict[str, Any]] = {}
    for ordinal in sorted(set(selected_ordinals)):
        ps_number, local_ordinal = cumulative_position(ordinal, counts)
        row = canonical[ps_number]
        path, actual_sha = _verify_file(row)
        if ps_number not in verified_files:
            markers = _marker_rows(path, MIT_MARKER, tagged=False)
            printed = [marker["printed_problem_number"] for marker in markers]
            expected_printed = list(range(1, EXPECTED_MIT_COUNTS[ps_number] + 1))
            if printed != expected_printed:
                raise ValueError(
                    f"MIT PS{ps_number} top-level marker sequence mismatch: "
                    f"expected {expected_printed}, got {printed}"
                )
            verified_files[ps_number] = {
                "source_file_path": workspace_relative(path),
                "source_file_sha256": actual_sha,
                "markers": markers,
            }
        document = verified_files[ps_number]
        marker = document["markers"][local_ordinal - 1]
        indexed[ordinal] = {
            "source_document_index": ps_number,
            "source_document_label": f"problem_set_{ps_number}",
            "source_file_path": document["source_file_path"],
            "source_file_sha256": document["source_file_sha256"],
            **marker,
        }
    return indexed, {
        "full_aggregate_count": sum(EXPECTED_MIT_COUNTS.values()),
        "problem_set_counts": {str(key): value for key, value in counts},
        "verified_selected_problem_sets": sorted(verified_files),
        "ordering_contract": MIT_ORDERING_CONTRACT,
        "ordering_contract_sha256": canonical_sha256(MIT_ORDERING_CONTRACT),
    }


def _evidence_row(
    queue_row: Mapping[str, Any],
    atomic: Mapping[str, Any],
    contract: Mapping[str, Any],
    evidence_basis: str,
) -> Dict[str, Any]:
    mother = queue_row["mother_source"]
    recomputed_locator = expected_source_locator_hash(queue_row)
    if recomputed_locator != mother["source_locator_hash"]:
        raise ValueError(f"queue source locator hash mismatch for {queue_row['slot_id']}")
    row = {
        "slot_id": queue_row["slot_id"],
        "module_slug": queue_row["module_slug"],
        "mother_group": mother["mother_group"],
        "source_id": mother["source_id"],
        "source_unit_ordinal": int(mother["source_unit_ordinal"]),
        "source_locator_hash": recomputed_locator,
        "resolution_status": "exact_pdf_top_level_marker_and_start_page",
        "resolution_level": "atomic_with_start_page",
        "source_file_path": atomic["source_file_path"],
        "source_file_sha256": atomic["source_file_sha256"],
        "source_file_integrity_status": "PASS",
        "source_document_index": atomic["source_document_index"],
        "source_document_label": atomic.get("source_document_label"),
        "document_problem_ordinal": atomic["document_problem_ordinal"],
        "printed_problem_number": atomic["printed_problem_number"],
        "topic_tag": atomic.get("topic_tag"),
        "tag_occurrence_in_document": atomic.get("tag_occurrence_in_document"),
        "pdf_start_page": atomic["pdf_start_page"],
        "marker_ordinal_on_page": atomic["marker_ordinal_on_page"],
        "boundary_end_kind": atomic["boundary_end_kind"],
        "next_marker_start_page": atomic["next_marker_start_page"],
        "next_document_problem_ordinal": atomic["next_document_problem_ordinal"],
        "boundary_verification_status": "top_level_start_and_next_marker_or_eof_verified",
        "ordering_contract_id": contract["contract_id"],
        "ordering_contract_sha256": canonical_sha256(contract),
        "evidence_basis": evidence_basis,
        "unresolved_reason": None,
        "contains_problem_text": False,
    }
    row["evidence_record_sha256"] = canonical_sha256(row)
    return row


def run(args: argparse.Namespace) -> int:
    queue_sha256 = sha256_file(args.queue)
    files_sha256 = sha256_file(args.files)
    queue = [
        row
        for row in load_jsonl(args.queue)
        if row.get("mother_source", {}).get("source_id") in EXPECTED_QUEUE_COUNTS
    ]
    actual_counts = Counter(row["mother_source"]["source_id"] for row in queue)
    if dict(actual_counts) != EXPECTED_QUEUE_COUNTS:
        raise ValueError(f"queue source counts mismatch: {dict(actual_counts)}")
    file_rows = load_files(args.files)

    harvard_index, harvard_summary = build_harvard_index(file_rows)
    mit_ordinals = [
        int(row["mother_source"]["source_unit_ordinal"])
        for row in queue
        if row["mother_source"]["source_id"] == MIT_SOURCE_ID
    ]
    mit_index, mit_summary = build_mit_index(file_rows, mit_ordinals)

    evidence = []
    for queue_row in queue:
        mother = queue_row["mother_source"]
        ordinal = int(mother["source_unit_ordinal"])
        if mother["source_id"] == HARVARD_SOURCE_ID:
            expected_tag, _ = harvard_slice_position(ordinal)
            atomic = harvard_index[ordinal]
            if atomic["topic_tag"] != expected_tag:
                raise ValueError(f"Harvard tag mismatch for ordinal {ordinal}")
            module = queue_row["module_slug"]
            if module == "differential_geometry" and expected_tag != "DG":
                raise ValueError(f"differential-geometry slot mapped to {expected_tag}")
            if module == "advanced_mathematics_topics" and expected_tag not in {"AT", "AG"}:
                raise ValueError(f"advanced-topic slot mapped to {expected_tag}")
            evidence.append(
                _evidence_row(
                    queue_row,
                    atomic,
                    HARVARD_ORDERING_CONTRACT,
                    "hash-pinned PDF; abbreviated top-level topic tag; deterministic manifest subset ordering",
                )
            )
        else:
            evidence.append(
                _evidence_row(
                    queue_row,
                    mit_index[ordinal],
                    MIT_ORDERING_CONTRACT,
                    "hash-pinned numbered problem-set PDF; numbered top-level marker; natural problem-set ordering",
                )
            )

    evidence.sort(key=lambda row: row["slot_id"])
    if len(evidence) != sum(EXPECTED_QUEUE_COUNTS.values()):
        raise ValueError(f"expected 61 evidence rows, found {len(evidence)}")
    if len({row["slot_id"] for row in evidence}) != len(evidence):
        raise ValueError("duplicate slot IDs in evidence")
    if len({(row["source_file_sha256"], row["document_problem_ordinal"]) for row in evidence}) != len(evidence):
        raise ValueError("duplicate physical source problem in selected evidence")
    metadata_only_guard(evidence)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    evidence_path = args.output_dir / "atomic_evidence.jsonl"
    atomic_write(evidence_path, "".join(canonical_json(row) + "\n" for row in evidence))
    selected_topics = Counter(row["topic_tag"] for row in evidence if row["source_id"] == HARVARD_SOURCE_ID)
    summary = {
        "schema_version": "1.0",
        "status": "PASS",
        "scope": "metadata-only atomic evidence for selected Harvard quals and MIT 18.700 queue slots",
        "selected_queue_count": len(evidence),
        "input_sha256": {
            "authoring_queue": queue_sha256,
            "advanced_c_files": files_sha256,
        },
        "source_counts": dict(sorted(actual_counts.items())),
        "resolution_counts": dict(sorted(Counter(row["resolution_level"] for row in evidence).items())),
        "module_counts": dict(sorted(Counter(row["module_slug"] for row in evidence).items())),
        "harvard": {
            **harvard_summary,
            "selected_topic_counts": dict(sorted(selected_topics.items())),
            "selected_queue_ordinals": sorted(
                row["source_unit_ordinal"] for row in evidence if row["source_id"] == HARVARD_SOURCE_ID
            ),
        },
        "mit_18_700": {
            **mit_summary,
            "selected_queue_ordinals": sorted(mit_ordinals),
        },
        "unresolved_selected_slot_count": 0,
        "contains_problem_text": False,
        "evidence_file": evidence_path.name,
        "evidence_sha256": sha256_file(evidence_path),
    }
    metadata_only_guard([summary])
    summary_path = args.output_dir / "summary.json"
    atomic_write(summary_path, json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    manifest = {
        "schema_version": "1.0",
        "contains_problem_text": False,
        "input_sha256": {
            "authoring_queue": queue_sha256,
            "advanced_c_files": files_sha256,
        },
        "files": [
            {"path": evidence_path.name, "sha256": sha256_file(evidence_path), "rows": len(evidence)},
            {"path": summary_path.name, "sha256": sha256_file(summary_path)},
        ],
    }
    atomic_write(
        args.output_dir / "manifest.json",
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    result.add_argument("--files", type=Path, default=DEFAULT_FILES)
    result.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return result


if __name__ == "__main__":
    raise SystemExit(run(parser().parse_args()))
