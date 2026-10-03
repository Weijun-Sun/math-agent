"""Build a deterministic representative set from the 112-problem corpus.

The source JSONL has ``idx``, ``problem`` and ``ground_truth`` but no subject
label.  Categories in this module are therefore keyword-based heuristics, not
claims about the source annotation.  The output records the matched keywords
and score so the sample can be audited or replaced with human labels later.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


DEFAULT_INPUTS = (
    Path("E:/挑战杯实验/problems_new.jsonl"),
    Path("E:/挑战杯实验/problems/_new/.jsonl"),
    Path("E:/挑战杯实验/problems/_new.jsonl"),
)


CATEGORY_PATTERNS: dict[str, tuple[str, ...]] = {
    "functional_equation": (
        "functional equation", "f(x", "g(x", "real function", "for all x", "函数方程",
    ),
    "geometry": (
        "triangle", "circle", "circum", "incircle", "angle", "polygon", "parallel", "tangent", "几何",
    ),
    "probability_statistics": (
        "probability", "random", "expected", "expectation", "variance", "distribution", "dice", "概率", "随机",
    ),
    "number_theory": (
        "prime", "divis", "congru", "modulo", "gcd", "lcm", "integer", "diophantine", "素数", "整除",
    ),
    "graph_theory": (
        "graph", "vertex", "vertices", "edge", "path", "hamilton", "tree", "cycle", "matching", "图论",
    ),
    "combinatorics": (
        "permutation", "combination", "subset", "arrangement", "coloring", "count the number", "ways", "排列", "组合",
    ),
    "sequence_recurrence": (
        "sequence", "recurrence", "recursive", "fibonacci", "a_n", "subsequence", "arithmetic progression", "数列", "递推",
    ),
    "inequality": (
        "inequality", "prove that", "maximum value", "minimum value", "am-gm", "\u2265", "\u2264", "不等式", "最大值", "最小值",
    ),
    "algebra_polynomial": (
        "polynomial", "matrix", "determinant", "eigenvalue", "root of", "coefficient", "algebra", "多项式", "矩阵",
    ),
    "optimization_game": (
        "game", "strategy", "winning", "maximize", "minimize", "optimal", "player", "博弈", "策略", "最优",
    ),
}


def _read_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at {path}:{line_number}") from exc
            if isinstance(value, dict) and str(value.get("problem") or "").strip():
                rows.append(value)
    return rows


def _matches(problem: str, patterns: tuple[str, ...]) -> list[str]:
    text = str(problem or "").casefold()
    return [pattern for pattern in patterns if pattern.casefold() in text]


def classify(row: dict[str, Any]) -> list[dict[str, Any]]:
    problem = str(row.get("problem") or "")
    result: list[dict[str, Any]] = []
    for category, patterns in CATEGORY_PATTERNS.items():
        matched = _matches(problem, patterns)
        if matched:
            result.append({"category": category, "score": len(matched), "matched_keywords": matched})
    return sorted(result, key=lambda item: (-int(item["score"]), str(item["category"])))


def build(rows: list[dict[str, Any]]) -> dict[str, Any]:
    classified = []
    for row in rows:
        classified.append(
            {
                "idx": row.get("idx"),
                "problem": row.get("problem"),
                "ground_truth": row.get("ground_truth"),
                "categories": classify(row),
            }
        )

    selected: list[dict[str, Any]] = []
    used: set[str] = set()
    for category in CATEGORY_PATTERNS:
        candidates = [
            item
            for item in classified
            if any(entry["category"] == category for entry in item["categories"])
            and str(item["idx"]) not in used
        ]
        candidates.sort(
            key=lambda item: (
                -next(entry["score"] for entry in item["categories"] if entry["category"] == category),
                int(item["idx"]) if str(item["idx"]).isdigit() else 10**9,
            )
        )
        if not candidates:
            continue
        item = candidates[0]
        used.add(str(item["idx"]))
        selected.append(
            {
                "category": category,
                "idx": item["idx"],
                "problem": item["problem"],
                "ground_truth": item["ground_truth"],
                "matched_keywords": next(
                    entry["matched_keywords"]
                    for entry in item["categories"]
                    if entry["category"] == category
                ),
                "classification": "heuristic_keyword_match",
            }
        )

    return {
        "source_row_count": len(rows),
        "category_count": len(CATEGORY_PATTERNS),
        "classification_note": (
            "The source JSONL has no subject field. Categories are deterministic "
            "keyword heuristics and must not be treated as authoritative labels."
        ),
        "category_distribution": {
            category: sum(
                any(entry["category"] == category for entry in item["categories"])
                for item in classified
            )
            for category in CATEGORY_PATTERNS
        },
        "selected": selected,
        "unclassified_count": sum(not item["categories"] for item in classified),
    }


def resolve_input(value: str | None) -> Path:
    if value:
        path = Path(value)
        if path.exists():
            return path
        raise FileNotFoundError(path)
    for path in DEFAULT_INPUTS:
        if path.exists():
            return path
    raise FileNotFoundError("No supported problems JSONL path exists")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str)
    parser.add_argument("--output", type=Path, default=Path("output/reasoning_process_representative_set.json"))
    args = parser.parse_args()
    path = resolve_input(args.input)
    payload = build(_read_rows(path))
    payload["source_path"] = str(path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
