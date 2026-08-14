from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parent
JSONL_PATH = ROOT / "jsonl" / "formal_test_set.jsonl"
REPORT_PATH = ROOT / "jsonl" / "cleanup_report.json"
SOURCE_XLSX = (
    ROOT
    / "\u6d4b\u8bd5\u96c6"
    / "\u6c47\u603b"
    / "\u6d4b\u8bd5\u96c6_\u9898\u76ee\u6c47\u603b.xlsx"
)
EXPECTED_INPUT_COUNT = 1358
EXPECTED_FIELDS = {
    "idx",
    "subject",
    "subfield",
    "difficulty",
    "problem",
    "answer",
    "solution",
}


# Current JSONL index -> current JSONL index of the retained, cleaner record.
DUPLICATES = {
    7: 4,
    20: 1218,
    25: 12,
    34: 48,
    44: 1027,
    54: 1335,
    93: 207,
    126: 263,
    127: 83,
    128: 999,
    132: 1055,
    175: 174,
    218: 224,
    220: 186,
    239: 297,
    249: 137,
    262: 83,
    290: 293,
    312: 353,
    350: 303,
    354: 331,
    356: 325,
    357: 313,
    358: 303,
    359: 353,
    360: 351,
    371: 306,
    373: 326,
    418: 420,
    428: 414,
    464: 489,
    504: 506,
    511: 501,
    515: 554,
    523: 3,
    583: 573,
    600: 604,
    608: 627,
    613: 618,
    614: 623,
    624: 617,
    643: 1349,
    649: 657,
    659: 642,
    660: 628,
    661: 627,
    666: 671,
    667: 672,
    722: 758,
    750: 820,
    753: 696,
    777: 785,
    794: 721,
    804: 728,
    834: 836,
    837: 867,
    842: 862,
    843: 864,
    845: 848,
    846: 852,
    855: 857,
    871: 870,
    881: 927,
    886: 937,
    891: 921,
    893: 925,
    919: 946,
    924: 874,
    997: 1056,
    1002: 1050,
    1004: 1052,
    1005: 1058,
    1018: 1049,
    1051: 1007,
    1065: 1079,
    1097: 1154,
    1111: 1205,
    1168: 1170,
    1230: 1228,
    1269: 391,
    1272: 349,
    1309: 251,
}


# Records that repeat only part of another, more complete problem.
SUBSET_DUPLICATES = {
    170: 266,
    176: 142,
    471: 483,
    472: 484,
    474: 487,
    538: 546,
    539: 547,
    540: 548,
    542: 550,
    543: 551,
    544: 552,
    545: 553,
    584: 595,
    585: 596,
    586: 597,
    587: 598,
    588: 599,
    650: 656,
    680: 682,
    774: 817,
    775: 818,
    831: 832,
    835: 859,
    902: 941,
    926: 880,
    945: 946,
    947: 952,
    948: 953,
    949: 954,
    950: 955,
    959: 961,
    962: 964,
    969: 970,
    1035: 1034,
    1114: 1131,
    1143: 1318,
    1149: 1150,
    1164: 1175,
    1179: 1139,
    1181: 1182,
    1183: 1186,
    1215: 1222,
    1276: 1301,
    1278: 1302,
    1280: 1303,
    1282: 1304,
    1283: 1305,
    1284: 1306,
    1313: 1310,
}


INCOMPLETE = {
    253: "missing_tile_figure",
    473: "orphaned_subquestion_from_incomplete_multi_part_problem",
    485: "explicitly_omits_image_dependent_subproblem",
    488: "explicitly_omits_image_dependent_subproblem",
    541: "missing_direction_field_diagram",
    549: "missing_direction_field_diagram",
    1273: "undefined_external_equation_reference",
    1274: "missing_external_theorem_and_equation_context",
    1277: "missing_external_lemma_and_proposition_context",
    1300: "missing_external_theorem_and_equation_context",
}


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def source_ids_by_problem() -> dict[str, list[str]]:
    workbook = load_workbook(SOURCE_XLSX, read_only=True, data_only=True)
    sheet = workbook.active
    headers = [cell.value for cell in next(sheet.iter_rows(min_row=1, max_row=1))]
    id_col = headers.index("\u7edf\u4e00\u9898\u53f7")
    problem_col = headers.index("\u9898\u76ee")
    result: dict[str, list[str]] = defaultdict(list)
    for values in sheet.iter_rows(min_row=2, values_only=True):
        problem = values[problem_col]
        if problem is not None:
            result[str(problem)].append(str(values[id_col]))
    workbook.close()
    return dict(result)


def main() -> None:
    rows = read_jsonl(JSONL_PATH)
    if len(rows) != EXPECTED_INPUT_COUNT:
        raise RuntimeError(
            f"Expected {EXPECTED_INPUT_COUNT} input records, found {len(rows)}; "
            "refusing to apply index-based audit decisions."
        )
    if [row.get("idx") for row in rows] != list(range(len(rows))):
        raise RuntimeError("Input JSONL indices are not contiguous; refusing to clean.")
    if any(set(row) != EXPECTED_FIELDS for row in rows):
        raise RuntimeError("Input JSONL fields do not match the approved schema.")

    removal_indices = set(DUPLICATES) | set(SUBSET_DUPLICATES) | set(INCOMPLETE)
    overlap = (set(DUPLICATES) & set(SUBSET_DUPLICATES)) | (
        set(DUPLICATES) & set(INCOMPLETE)
    ) | (set(SUBSET_DUPLICATES) & set(INCOMPLETE))
    if overlap:
        raise RuntimeError(f"Removal rules overlap: {sorted(overlap)}")
    invalid = sorted(index for index in removal_indices if index >= len(rows))
    if invalid:
        raise RuntimeError(f"Removal rules reference missing indices: {invalid}")
    retained_targets = set(DUPLICATES.values()) | set(SUBSET_DUPLICATES.values())
    removed_targets = sorted(retained_targets & removal_indices)
    if removed_targets:
        raise RuntimeError(f"Retained records are also marked for removal: {removed_targets}")

    source_lookup = source_ids_by_problem()
    second_pass_removed = []
    for index in sorted(removal_indices):
        row = rows[index]
        entry = {
            "current_idx": index,
            "source_unified_ids": source_lookup.get(row["problem"], []),
            "problem_preview": row["problem"][:180],
        }
        if index in DUPLICATES:
            retained_index = DUPLICATES[index]
            retained = rows[retained_index]
            entry.update(
                {
                    "reason": "duplicate_question",
                    "retained_current_idx": retained_index,
                    "retained_source_unified_ids": source_lookup.get(
                        retained["problem"], []
                    ),
                }
            )
        elif index in SUBSET_DUPLICATES:
            retained_index = SUBSET_DUPLICATES[index]
            retained = rows[retained_index]
            entry.update(
                {
                    "reason": "subset_of_more_complete_question",
                    "retained_current_idx": retained_index,
                    "retained_source_unified_ids": source_lookup.get(
                        retained["problem"], []
                    ),
                }
            )
        else:
            entry.update(
                {
                    "reason": "incomplete_question",
                    "detail": INCOMPLETE[index],
                }
            )
        second_pass_removed.append(entry)

    kept = [row for row in rows if row["idx"] not in removal_indices]
    for new_index, row in enumerate(kept):
        row["idx"] = new_index

    tmp_jsonl = JSONL_PATH.with_suffix(".jsonl.tmp")
    with tmp_jsonl.open("w", encoding="utf-8", newline="\n") as stream:
        for row in kept:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
            stream.write("\n")
    tmp_jsonl.replace(JSONL_PATH)

    previous_report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    first_pass_removed = previous_report.get("removed_records", [])
    source_count = previous_report.get("source_record_count", 1556)
    report = {
        "source_record_count": source_count,
        "first_pass": {
            "input_count": source_count,
            "kept_count": len(rows),
            "removed_count": len(first_pass_removed),
            "removed_truncated_count": previous_report.get(
                "removed_truncated_count", 0
            ),
            "removed_duplicate_count": previous_report.get(
                "removed_duplicate_count", 0
            ),
            "removed_records": first_pass_removed,
        },
        "second_pass": {
            "input_count": len(rows),
            "kept_count": len(kept),
            "removed_count": len(second_pass_removed),
            "removed_duplicate_count": len(DUPLICATES),
            "removed_subset_duplicate_count": len(SUBSET_DUPLICATES),
            "removed_incomplete_count": len(INCOMPLETE),
            "removed_records": second_pass_removed,
        },
        "final_record_count": len(kept),
        "total_removed_count": source_count - len(kept),
        "active_jsonl_files": [str(JSONL_PATH.relative_to(ROOT))],
        "quality_checks": {
            "contiguous_idx": True,
            "approved_fields_only": True,
            "nonempty_problem_answer_solution": all(
                str(row[field]).strip()
                for row in kept
                for field in ("problem", "answer", "solution")
            ),
        },
    }
    tmp_report = REPORT_PATH.with_suffix(".json.tmp")
    tmp_report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp_report.replace(REPORT_PATH)

    print(f"input={len(rows)} removed={len(second_pass_removed)} kept={len(kept)}")


if __name__ == "__main__":
    main()
