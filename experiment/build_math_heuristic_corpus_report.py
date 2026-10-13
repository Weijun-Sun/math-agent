"""Audit the local heuristic library against the 112-problem corpus.

This is a routing audit, not a claim that keyword hits prove a solution.
It records coverage, ambiguity and abstention so method cards can be revised
without leaking answers into the production router.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from math_agent.agent_ability.math_heuristics.router import index  # noqa: E402


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(rows: list[dict], annotations: dict | None = None) -> dict:
    router = index()
    records = []
    for row in rows:
        result = router.search(str(row.get("problem") or ""), limit=3, min_score=5.0)
        records.append({
            "idx": row.get("idx"),
            "hits": result["selected"],
            "candidate_count": len(result["candidates"]),
            "frequency_count": len(result["frequencies"]),
        })
    hit_count = sum(bool(item["hits"]) for item in records)
    name_counts: dict[str, int] = {}
    source_ids: dict[str, list[Any]] = {}
    for item in records:
        for hit in item["hits"]:
            name_counts[hit["name"]] = name_counts.get(hit["name"], 0) + 1
    for item in (annotations or {}).get("problems", []):
        for name in item["methods"]:
            source_ids.setdefault(name, []).append(item["idx"])
    return {
        "source": "problems_new.jsonl",
        "problem_count": len(rows),
        "skill_count": len(router.skills),
        "routing_hit_count": hit_count,
        "routing_abstention_count": len(rows) - hit_count,
        "routing_hit_rate": round(hit_count / len(rows), 4) if rows else 0.0,
        "skill_use_counts": dict(sorted(name_counts.items(), key=lambda pair: (-pair[1], pair[0]))),
        "skill_source_problem_ids": {
            name: ids for name, ids in sorted(source_ids.items())
        },
        "source_evidence": {
            str(item["idx"]): item["evidence"] for item in (annotations or {}).get("problems", [])
        },
        "cards_without_source_annotation": [
            skill["name"] for skill in router.skills if skill["name"] not in source_ids
        ],
        "records": records,
        "interpretation": (
            "Lexical hits and manually annotated source applicability are separate. "
            "Source annotations describe candidate methods, not verified complete solutions. "
            "Neither a hit nor a source label proves correctness. Zero-hit items are retained."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("E:/挑战杯实验/problems_new.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("output/math_heuristics_corpus_report.json"))
    args = parser.parse_args()
    annotations = json.loads((ROOT / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    payload = build(read_jsonl(args.input), annotations)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in payload.items() if key != "records"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
