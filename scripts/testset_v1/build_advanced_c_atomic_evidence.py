#!/usr/bin/env python3
"""Build atomic, problem-text-free locator evidence for three Advanced-C sources.

The Advanced-C manifest records aggregate counts, while the authoring queue uses
source-level ordinals.  This helper binds the selected ordinals for MIT 6.262,
MIT 18.445, and MIT 6.436J to a concrete PDF SHA-256 and a document-local
problem ordinal.  It deliberately does not copy or emit any problem statement.

The ordering contracts are explicit because files.csv is sorted by hashed file
name and mixes question and solution PDFs; its row order is not a defensible
course/problem order.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
ADVANCED_C_ROOT = ROOT / "tmp" / "testset_v1_sources" / "Advanced-C"
DEFAULT_QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
DEFAULT_MANIFEST = ADVANCED_C_ROOT / "manifest.json"
DEFAULT_FILES = ADVANCED_C_ROOT / "files.csv"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_advanced_c_atomic_evidence"

EXPECTED_QUEUE_SHA256 = "e0aa875ea089fd947478af3122108ca5b13b5b864bbb7ffce385ac602ffe4bee"
EXPECTED_MANIFEST_SHA256 = "9fe45783d80292b88717f7c76d204f9ad20a4af2ea71fba4a7136dcf2f578201"
EXPECTED_FILES_SHA256 = "6dc477a8b4ce956dd55bf7e0ccf321f4c5a0077bf832989bec0c07cda4487152"
TARGET_SELECTED_COUNTS = {
    "mit_6_262_s11": 83,
    "mit_18_445_s15": 32,
    "mit_6_436j_f18": 99,
}
EXPECTED_MANIFEST_COUNTS = {
    "mit_6_262_s11": 83,
    "mit_18_445_s15": 37,
    "mit_6_436j_f18": 111,
}
AUDITABLE_COUNTS = {
    "mit_6_262_s11": 83,
    "mit_18_445_s15": 37,
    "mit_6_436j_f18": 99,
}


def seq(count: int) -> Tuple[str, ...]:
    return tuple(str(index) for index in range(1, count + 1))


@dataclass(frozen=True)
class DocumentPlan:
    label: str
    filename_suffix: str
    unit_labels: Tuple[str, ...]
    marker_kind: str
    expected_role: str
    review_flags: Mapping[str, str] = field(default_factory=dict)


SOURCE_ORDERING_BASIS = {
    "mit_6_262_s11": (
        "numbered assignments 01-12 in ascending order, then exams in "
        "chronological order: midterm 2009, final 2009, midterm 2010, "
        "midterm 2011, final 2011"
    ),
    "mit_18_445_s15": (
        "homework 1-5 in ascending order; homework 1-3 use official solution "
        "PDFs that embed the assigned statements; homework 4-5 use question PDFs"
    ),
    "mit_6_436j_f18": (
        "homework 1-12 in ascending order using the exact files.csv/pdftotext "
        "recognized exercise labels (including non-contiguous labels), then "
        "midterm Exercise 1-5 and final Exercise 1-7"
    ),
}


PLANS: Dict[str, Tuple[DocumentPlan, ...]] = {
    "mit_6_262_s11": (
        DocumentPlan("assignment_01", "MIT6_262S11_assn01.pdf", seq(5), "paren_exercise", "question"),
        DocumentPlan(
            "assignment_02",
            "MIT6_262S11_assn02.pdf",
            ("1", "3", "4", "5", "6", "7"),
            "paren_exercise",
            "question",
        ),
        DocumentPlan("assignment_03", "MIT6_262S11_assn03.pdf", seq(6), "paren_exercise", "question"),
        DocumentPlan(
            "assignment_04",
            "MIT6_262S11_assn04.pdf",
            ("1", "2", "3", "5", "6", "7"),
            "paren_exercise",
            "question",
        ),
        DocumentPlan("assignment_05", "MIT6_262S11_assn05.pdf", seq(6), "paren_exercise", "question"),
        DocumentPlan(
            "assignment_06",
            "MIT6_262S11_assn06.pdf",
            ("2", "3", "4", "5"),
            "paren_exercise",
            "question",
        ),
        DocumentPlan("assignment_07", "MIT6_262S11_assn07.pdf", seq(6), "paren_exercise", "question"),
        DocumentPlan("assignment_08", "MIT6_262S11_assn08.pdf", seq(4), "paren_exercise", "question"),
        DocumentPlan("assignment_09", "MIT6_262S11_assn09.pdf", seq(6), "paren_exercise", "question"),
        DocumentPlan("assignment_10", "MIT6_262S11_assn10.pdf", seq(4), "paren_exercise", "question"),
        DocumentPlan("assignment_11", "MIT6_262S11_assn11.pdf", seq(7), "paren_exercise", "question"),
        DocumentPlan(
            "assignment_12",
            "MIT6_262S11_assn12.pdf",
            ("1", "1", "3", "4", "5"),
            "paren_exercise",
            "question",
        ),
        DocumentPlan("midterm_2009", "MIT6_262S11_mid09.pdf", ("I", "II", "III"), "roman", "question"),
        DocumentPlan("final_2009", "MIT6_262S11_final09.pdf", seq(3), "question", "question"),
        DocumentPlan("midterm_2010", "MIT6_262S11_mid10.pdf", seq(5), "problem", "question"),
        DocumentPlan("midterm_2011", "MIT6_262S11_mid11.pdf", seq(3), "problem", "question"),
        DocumentPlan("final_2011", "MIT6_262S11_final11.pdf", seq(4), "problem", "question"),
    ),
    "mit_18_445_s15": (
        DocumentPlan(
            "homework_1",
            "MIT18_445S15_homework1_sol.pdf",
            ("1.2", "1.3", "1.4", "1.11", "2.10"),
            "exercise_label",
            "solution",
        ),
        DocumentPlan(
            "homework_2",
            "MIT18_445S15_homework2_sol.pdf",
            ("4.2", "4.3", "4.4", "5.1", "5.3", "6.2", "6.6", "7.1", "7.2"),
            "exercise_label",
            "solution",
        ),
        DocumentPlan(
            "homework_3",
            "MIT18_445S15_homework3_sol.pdf",
            ("9.2", "9.4", "9.5", "9.6", "10.1", "10.3", "10.4", "21.1", "21.2", "21.5", "21.8"),
            "exercise_label",
            "solution",
        ),
        DocumentPlan("homework_4", "MIT18_445S15_homework4.pdf", seq(6), "exercise_label", "question"),
        DocumentPlan("homework_5", "MIT18_445S15_homework5.pdf", seq(6), "exercise_label", "question"),
    ),
    "mit_6_436j_f18": (
        DocumentPlan(
            "homework_1",
            "MIT6_436JF18_hw1.pdf",
            seq(6),
            "exercise_label",
            "question",
            {"6": "optional_not_graded"},
        ),
        DocumentPlan(
            "homework_2",
            "MIT6_436JF18_hw2.pdf",
            seq(8),
            "exercise_label",
            "question",
            {"7": "optional_not_graded", "8": "optional_not_graded"},
        ),
        DocumentPlan("homework_3", "MIT6_436JF18_hw3.pdf", seq(7), "exercise_label", "question"),
        DocumentPlan(
            "homework_4",
            "MIT6_436JF18_hw4.pdf",
            seq(7),
            "exercise_label",
            "question",
            {"7": "optional_not_graded"},
        ),
        # The non-contiguous labels are intentional.  They reproduce the
        # files.csv generator's recognized headings; silently replacing them
        # with 1-6 would change the queue ordinal contract.
        DocumentPlan(
            "homework_5",
            "MIT6_436JF18_hw5.pdf",
            ("1", "2", "3", "4", "5", "7"),
            "exercise_label",
            "question",
        ),
        DocumentPlan("homework_6", "MIT6_436JF18_hw6.pdf", seq(6), "exercise_label", "question"),
        DocumentPlan("homework_7", "MIT6_436JF18_hw7.pdf", seq(7), "exercise_label", "question"),
        DocumentPlan(
            "homework_8",
            "MIT6_436JF18_hw8.pdf",
            ("1", "2", "3", "4", "5", "6", "8", "9"),
            "exercise_label",
            "question",
            {"8": "optional_not_for_grade", "9": "optional_not_for_grade"},
        ),
        DocumentPlan(
            "homework_9",
            "MIT6_436JF18_hw9.pdf",
            seq(7),
            "exercise_label",
            "question",
            {"7": "optional_not_graded"},
        ),
        DocumentPlan(
            "homework_10",
            "MIT6_436JF18_hw10.pdf",
            seq(9),
            "exercise_label",
            "question",
            {"9": "practice_problem_not_for_grade"},
        ),
        DocumentPlan("homework_11", "MIT6_436JF18_hw11.pdf", seq(7), "exercise_label", "question"),
        DocumentPlan(
            "homework_12",
            "MIT6_436JF18_hw12.pdf",
            seq(9),
            "exercise_label",
            "question",
            {str(index): "source_document_marked_optional" for index in range(1, 10)},
        ),
        DocumentPlan("midterm", "MIT6_436JF18_midterm.pdf", seq(5), "exercise_label", "question"),
        DocumentPlan("final", "MIT6_436JF18_final.pdf", seq(7), "exercise_label", "question"),
    ),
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


def workspace_relative(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def parse_optional_int(value: Any) -> Optional[int]:
    if value in (None, ""):
        return None
    return int(value)


def assert_hash(path: Path, expected: str, label: str) -> str:
    actual = sha256_file(path)
    if actual != expected:
        raise ValueError(f"{label} SHA-256 mismatch: expected {expected}, got {actual}")
    return actual


def find_unique_file_row(
    rows: Sequence[Mapping[str, str]], source_id: str, suffix: str
) -> Mapping[str, str]:
    matches = [
        row
        for row in rows
        if row["source_id"] == source_id and Path(row["relative_path"]).name.endswith(suffix)
    ]
    if len(matches) != 1:
        raise ValueError(f"expected one files.csv row for {source_id}/{suffix}, got {len(matches)}")
    return matches[0]


def heading_page(page_texts: Sequence[str], marker_kind: str, label: str) -> Optional[int]:
    """Locate a numbered heading without returning any source text."""

    for page_number, text in enumerate(page_texts, start=1):
        compact = re.sub(r"\s+", "", text.replace("\x00", ""))
        escaped = re.escape(label)
        if marker_kind == "paren_exercise":
            pattern = rf"{escaped}\)Exercise"
            matched = re.search(pattern, compact, re.I)
        elif marker_kind == "exercise_label":
            # Some MIT PDFs concatenate the point value immediately after the
            # exercise number (for example, the token sequence corresponding
            # to "Exercise 2 (15 pts)").  The explicit per-document ordered
            # label contract prevents a shorter-label ambiguity here.
            pattern = rf"Exercise{escaped}"
            matched = re.search(pattern, compact, re.I)
        elif marker_kind == "problem":
            pattern = rf"Problem{escaped}(?![0-9])"
            matched = re.search(pattern, compact, re.I)
        elif marker_kind == "question":
            pattern = rf"Question{escaped}(?![0-9])"
            matched = re.search(pattern, compact, re.I)
        elif marker_kind == "roman":
            matched = re.search(rf"(?m)^\s*{escaped}\.\s", text)
        else:
            raise ValueError(f"unknown marker kind: {marker_kind}")
        if matched:
            return page_number
    return None


def ordered_parenthesized_exercise_headings(
    page_texts: Sequence[str],
) -> List[Tuple[str, int]]:
    """Return displayed assignment enumerators in PDF reading order."""

    headings: List[Tuple[str, int]] = []
    for page_number, text in enumerate(page_texts, start=1):
        for match in re.finditer(r"(?m)^\s*(\d+)\)\s+Exercise", text, re.I):
            headings.append((match.group(1), page_number))
    return headings


def expected_locator_hash(source_id: str, ordinal: int) -> str:
    return sha256_text(f"advanced_c|{source_id}||{ordinal}")


def source_manifest_records(manifest: Mapping[str, Any]) -> Dict[str, Mapping[str, Any]]:
    records = {record["id"]: record for record in manifest["sources"]}
    for source_id, expected_count in EXPECTED_MANIFEST_COUNTS.items():
        if source_id not in records:
            raise ValueError(f"source missing from Advanced-C manifest: {source_id}")
        actual = int(records[source_id]["problem_count"]["value"])
        if actual != expected_count:
            raise ValueError(
                f"unexpected manifest count for {source_id}: expected {expected_count}, got {actual}"
            )
    return records


def build_document_and_unit_evidence(
    file_rows: Sequence[Mapping[str, str]],
) -> Tuple[
    Dict[str, List[Dict[str, Any]]],
    Dict[str, Dict[int, Dict[str, Any]]],
    Dict[str, str],
]:
    documents_by_source: Dict[str, List[Dict[str, Any]]] = {}
    units_by_source: Dict[str, Dict[int, Dict[str, Any]]] = {}
    contract_hashes: Dict[str, str] = {}

    for source_id, plans in PLANS.items():
        document_rows: List[Dict[str, Any]] = []
        unit_rows: Dict[int, Dict[str, Any]] = {}
        source_ordinal = 0

        for document_index, plan in enumerate(plans, start=1):
            csv_row = find_unique_file_row(file_rows, source_id, plan.filename_suffix)
            if csv_row["role"] != plan.expected_role:
                raise ValueError(
                    f"unexpected role for {source_id}/{plan.label}: "
                    f"expected {plan.expected_role}, got {csv_row['role']}"
                )
            source_path = (ADVANCED_C_ROOT / csv_row["relative_path"]).resolve()
            source_path.relative_to(ADVANCED_C_ROOT.resolve())
            if not source_path.is_file():
                raise FileNotFoundError(source_path)
            actual_sha256 = sha256_file(source_path)
            if actual_sha256 != csv_row["sha256"]:
                raise ValueError(f"PDF SHA-256 mismatch: {source_path}")
            actual_bytes = source_path.stat().st_size
            if actual_bytes != int(csv_row["bytes"]):
                raise ValueError(f"PDF byte-count mismatch: {source_path}")

            reader = PdfReader(str(source_path))
            actual_pages = len(reader.pages)
            if actual_pages != int(csv_row["pages"]):
                raise ValueError(f"PDF page-count mismatch: {source_path}")
            page_texts = [page.extract_text() or "" for page in reader.pages]
            if plan.marker_kind == "paren_exercise":
                ordered_headings = ordered_parenthesized_exercise_headings(page_texts)
                observed_labels = tuple(label for label, _page in ordered_headings)
                if observed_labels != plan.unit_labels:
                    raise ValueError(
                        f"ordered assignment headings changed for {source_id}/{plan.label}: "
                        f"expected {plan.unit_labels}, got {observed_labels}"
                    )
                page_hints = [page for _label, page in ordered_headings]
            else:
                page_hints = []
                for printed_label in plan.unit_labels:
                    page = heading_page(page_texts, plan.marker_kind, printed_label)
                    if page is None:
                        raise ValueError(
                            f"numbered heading not found for {source_id}/{plan.label}/{printed_label}"
                        )
                    page_hints.append(page)

            files_csv_count = parse_optional_int(csv_row["question_count_in_document"])
            if files_csv_count is not None and files_csv_count != len(plan.unit_labels):
                raise ValueError(
                    f"files.csv count disagrees with ordering contract for {source_id}/{plan.label}: "
                    f"{files_csv_count} != {len(plan.unit_labels)}"
                )

            document_record = {
                "source_id": source_id,
                "source_document_index": document_index,
                "source_document_label": plan.label,
                "source_file_path": workspace_relative(source_path),
                "source_file_sha256": actual_sha256,
                "source_file_role": csv_row["role"],
                "source_file_bytes": actual_bytes,
                "source_file_pages": actual_pages,
                "files_csv_question_count": files_csv_count,
                "ordering_contract_unit_count": len(plan.unit_labels),
                "ordered_printed_problem_labels": list(plan.unit_labels),
                "heading_evidence_status": "PASS",
                "heading_evidence_method": plan.marker_kind,
                "contains_problem_text": False,
            }
            document_rows.append(document_record)

            for selected_unit_ordinal, (printed_label, page_hint) in enumerate(
                zip(plan.unit_labels, page_hints), start=1
            ):
                source_ordinal += 1
                try:
                    document_problem_ordinal = int(printed_label)
                except ValueError:
                    document_problem_ordinal = selected_unit_ordinal
                if source_id != "mit_6_436j_f18":
                    # For textbook exercise references and the duplicated
                    # displayed "1)" in 6.262 assignment 12, the stable
                    # document ordinal is position in the PDF's ordered list.
                    document_problem_ordinal = selected_unit_ordinal
                review_reason = plan.review_flags.get(printed_label)
                unit_rows[source_ordinal] = {
                    "source_id": source_id,
                    "source_unit_ordinal": source_ordinal,
                    "source_document_index": document_index,
                    "source_document_label": plan.label,
                    "source_file_path": document_record["source_file_path"],
                    "source_file_sha256": actual_sha256,
                    "source_file_role": csv_row["role"],
                    "document_selected_unit_ordinal": selected_unit_ordinal,
                    "document_problem_ordinal": document_problem_ordinal,
                    "printed_problem_label": printed_label,
                    "pdf_page_hint": page_hint,
                    "heading_evidence_status": "PASS",
                    "downstream_optional_practice_review_required": review_reason is not None,
                    "downstream_optional_practice_review_reason": review_reason,
                    "contains_problem_text": False,
                }

        if source_ordinal != AUDITABLE_COUNTS[source_id]:
            raise ValueError(
                f"auditable ordering count mismatch for {source_id}: "
                f"expected {AUDITABLE_COUNTS[source_id]}, got {source_ordinal}"
            )

        contract_payload = {
            "contract_version": "advanced_c_atomic_ordering_v1",
            "source_id": source_id,
            "ordering_basis": SOURCE_ORDERING_BASIS[source_id],
            "auditable_problem_count": AUDITABLE_COUNTS[source_id],
            "documents": [
                {
                    "source_document_index": row["source_document_index"],
                    "source_document_label": row["source_document_label"],
                    "source_file_path": row["source_file_path"],
                    "source_file_sha256": row["source_file_sha256"],
                    "ordered_printed_problem_labels": row["ordered_printed_problem_labels"],
                }
                for row in document_rows
            ],
        }
        contract_hash = canonical_sha256(contract_payload)
        for row in document_rows:
            row["ordering_contract_sha256"] = contract_hash
        for row in unit_rows.values():
            row["ordering_contract_sha256"] = contract_hash

        documents_by_source[source_id] = document_rows
        units_by_source[source_id] = unit_rows
        contract_hashes[source_id] = contract_hash

    return documents_by_source, units_by_source, contract_hashes


def validate_6436_manifest_defect(
    manifest_records: Mapping[str, Mapping[str, Any]],
    document_rows: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    homework_rows = [row for row in document_rows if str(row["source_document_label"]).startswith("homework_")]
    exam_rows = [row for row in document_rows if row["source_document_label"] in {"midterm", "final"}]
    homework_count = sum(int(row["ordering_contract_unit_count"]) for row in homework_rows)
    exam_count = sum(int(row["ordering_contract_unit_count"]) for row in exam_rows)
    declared = int(manifest_records["mit_6_436j_f18"]["problem_count"]["value"])
    auditable = homework_count + exam_count
    if homework_count != 87 or exam_count != 12 or auditable != 99 or declared != 111:
        raise ValueError(
            "MIT 6.436J defect audit changed: "
            f"homework={homework_count}, exam={exam_count}, auditable={auditable}, declared={declared}"
        )
    return {
        "source_id": "mit_6_436j_f18",
        "status": "CONFIRMED_SOURCE_METADATA_DEFECT",
        "manifest_declared_problem_count": declared,
        "manifest_basis_claimed_homework_count": 87,
        "manifest_basis_claimed_exam_count": 24,
        "auditable_homework_count": homework_count,
        "auditable_exam_top_level_count": exam_count,
        "auditable_problem_count": auditable,
        "manifest_overstatement": declared - auditable,
        "evidence_basis": (
            "files.csv-recognized homework heading partition plus numbered PDF headings "
            "Exercise 1-5 in the midterm and Exercise 1-7 in the final"
        ),
        "contains_problem_text": False,
    }


def build_slot_evidence(
    queue_rows: Sequence[Mapping[str, Any]],
    units_by_source: Mapping[str, Mapping[int, Mapping[str, Any]]],
    manifest_sha256: str,
) -> List[Dict[str, Any]]:
    selected = [
        row
        for row in queue_rows
        if row.get("mother_source", {}).get("mother_group") == "advanced_c"
        and row.get("mother_source", {}).get("source_id") in TARGET_SELECTED_COUNTS
    ]
    by_source: Dict[str, List[Mapping[str, Any]]] = {source_id: [] for source_id in TARGET_SELECTED_COUNTS}
    for row in selected:
        by_source[row["mother_source"]["source_id"]].append(row)

    output: List[Dict[str, Any]] = []
    for source_id, expected_count in TARGET_SELECTED_COUNTS.items():
        rows = sorted(by_source[source_id], key=lambda row: int(row["mother_source"]["source_unit_ordinal"]))
        ordinals = [int(row["mother_source"]["source_unit_ordinal"]) for row in rows]
        if ordinals != list(range(1, expected_count + 1)):
            raise ValueError(f"queue ordinals are not exactly 1-{expected_count} for {source_id}")
        for queue_row, ordinal in zip(rows, ordinals):
            mother = queue_row["mother_source"]
            if mother.get("manifest_sha256") != manifest_sha256:
                raise ValueError(f"queue manifest SHA mismatch in slot {queue_row['slot_id']}")
            expected_locator = expected_locator_hash(source_id, ordinal)
            if mother.get("source_locator_hash") != expected_locator:
                raise ValueError(f"queue locator hash mismatch in slot {queue_row['slot_id']}")
            if ordinal not in units_by_source[source_id]:
                raise ValueError(f"no atomic unit for {source_id} ordinal {ordinal}")
            unit = dict(units_by_source[source_id][ordinal])
            output.append(
                {
                    "slot_id": queue_row["slot_id"],
                    "module_slug": queue_row["module_slug"],
                    "mother_group": "advanced_c",
                    "source_id": source_id,
                    "source_unit_ordinal": ordinal,
                    "source_locator_hash": mother["source_locator_hash"],
                    "source_file_path": unit["source_file_path"],
                    "source_file_sha256": unit["source_file_sha256"],
                    "source_file_role": unit["source_file_role"],
                    "source_document_index": unit["source_document_index"],
                    "source_document_label": unit["source_document_label"],
                    "document_selected_unit_ordinal": unit["document_selected_unit_ordinal"],
                    "document_problem_ordinal": unit["document_problem_ordinal"],
                    "printed_problem_label": unit["printed_problem_label"],
                    "pdf_page_hint": unit["pdf_page_hint"],
                    "ordering_contract_sha256": unit["ordering_contract_sha256"],
                    "resolution_status": "exact_pdf_and_document_problem_ordinal",
                    "resolution_level": "atomic_with_page_hint",
                    "source_file_integrity_status": "PASS",
                    "heading_evidence_status": unit["heading_evidence_status"],
                    "downstream_optional_practice_review_required": unit[
                        "downstream_optional_practice_review_required"
                    ],
                    "downstream_optional_practice_review_reason": unit[
                        "downstream_optional_practice_review_reason"
                    ],
                    "contains_problem_text": False,
                }
            )
    return output


def jsonl_content(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)


def run(queue_path: Path, manifest_path: Path, files_path: Path, output_dir: Path) -> Dict[str, Any]:
    # Bind the evidence package to the current authoritative full-queue
    # snapshot in addition to the semantic source/ordinal checks below.
    queue_sha256 = assert_hash(queue_path, EXPECTED_QUEUE_SHA256, "authoring queue")
    manifest_sha256 = assert_hash(manifest_path, EXPECTED_MANIFEST_SHA256, "Advanced-C manifest")
    files_sha256 = assert_hash(files_path, EXPECTED_FILES_SHA256, "Advanced-C files.csv")

    manifest = load_json(manifest_path)
    manifest_records = source_manifest_records(manifest)
    with files_path.open("r", encoding="utf-8-sig", newline="") as handle:
        file_rows = list(csv.DictReader(handle))
    queue_rows = load_jsonl(queue_path)

    documents_by_source, units_by_source, contract_hashes = build_document_and_unit_evidence(file_rows)
    defect = validate_6436_manifest_defect(
        manifest_records, documents_by_source["mit_6_436j_f18"]
    )
    slot_rows = build_slot_evidence(queue_rows, units_by_source, manifest_sha256)
    document_rows = [
        row
        for source_id in TARGET_SELECTED_COUNTS
        for row in documents_by_source[source_id]
    ]

    source_slot_counts = {
        source_id: sum(row["source_id"] == source_id for row in slot_rows)
        for source_id in TARGET_SELECTED_COUNTS
    }
    if source_slot_counts != TARGET_SELECTED_COUNTS:
        raise ValueError(f"selected slot count mismatch: {source_slot_counts}")
    if len(slot_rows) != 214:
        raise ValueError(f"expected 214 selected slots, got {len(slot_rows)}")

    flagged_count = sum(
        bool(row["downstream_optional_practice_review_required"]) for row in slot_rows
    )
    summary = {
        "status": "PASS",
        "selected_slot_count": len(slot_rows),
        "resolved_slot_count": len(slot_rows),
        "unresolved_slot_count": 0,
        "source_selected_slot_counts": source_slot_counts,
        "source_auditable_problem_counts": AUDITABLE_COUNTS,
        "source_manifest_declared_problem_counts": EXPECTED_MANIFEST_COUNTS,
        "source_ordering_contract_sha256": contract_hashes,
        "selected_document_count": len(document_rows),
        "optional_practice_review_slot_count": flagged_count,
        "manifest_defects": [defect],
        "input_sha256": {
            "authoring_queue": queue_sha256,
            "advanced_c_manifest": manifest_sha256,
            "advanced_c_files": files_sha256,
        },
        "contains_problem_text": False,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    slot_path = output_dir / "slot_evidence.jsonl"
    document_path = output_dir / "document_evidence.jsonl"
    summary_path = output_dir / "summary.json"
    atomic_write(slot_path, jsonl_content(slot_rows))
    atomic_write(document_path, jsonl_content(document_rows))
    atomic_write(summary_path, json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n")

    run_manifest = {
        "generator": workspace_relative(Path(__file__)),
        "generator_sha256": sha256_file(Path(__file__)),
        "input_sha256": summary["input_sha256"],
        "output_sha256": {
            "slot_evidence": sha256_file(slot_path),
            "document_evidence": sha256_file(document_path),
            "summary": sha256_file(summary_path),
        },
        "selected_slot_count": len(slot_rows),
        "contains_problem_text": False,
    }
    atomic_write(
        output_dir / "run_manifest.json",
        json.dumps(run_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--files", type=Path, default=DEFAULT_FILES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = run(args.queue, args.manifest, args.files, args.output)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
