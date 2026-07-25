from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.knowledge.taxonomy import router_taxonomy




#涓撻棬娴嬭瘯棰樺瀷鍒嗙被鍣?router_taxonomy.py 鍑嗕笉鍑嗐€?
def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            rows.append(item)
    return rows


def normalize_gold_subject(item: dict[str, Any]) -> str:
    raw = str(item.get("subject") or item.get("metadata", {}).get("subject") or "")
    if not raw:
        return "unknown"
    normalized = router_taxonomy.normalize_problem_type(raw)
    return normalized if normalized != "general" else raw


def benchmark(input_file: Path) -> dict[str, Any]:
    rows = load_jsonl(input_file)
    records = []
    predicted_counts: Counter[str] = Counter()
    gold_counts: Counter[str] = Counter()
    mismatch_counts: Counter[str] = Counter()

    for item in rows:
        problem = str(item.get("problem", ""))
        predicted = router_taxonomy.classify_subject(problem)
        gold = normalize_gold_subject(item)
        predicted_counts[predicted] += 1
        gold_counts[gold] += 1
        ok = gold in {"unknown", predicted} or router_taxonomy.normalize_problem_type(gold) == predicted
        if not ok:
            mismatch_counts[f"{gold}->{predicted}"] += 1
        records.append(
            {
                "idx": item.get("idx"),
                "gold_subject": gold,
                "predicted_subject": predicted,
                "ok": ok,
                "problem_preview": problem[:120],
            }
        )

    total = len(records)
    known = [row for row in records if row["gold_subject"] != "unknown"]
    correct = sum(1 for row in known if row["ok"])
    return {
        "input_file": str(input_file),
        "total": total,
        "known_subject_total": len(known),
        "known_subject_accuracy": correct / len(known) if known else None,
        "taxonomy_subjects": router_taxonomy.subject_ids(),
        "predicted_counts": dict(predicted_counts),
        "gold_counts": dict(gold_counts),
        "mismatch_counts": dict(mismatch_counts),
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark router taxonomy coverage on a JSONL dataset.")
    parser.add_argument("--input_file", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    report = benchmark(Path(args.input_file))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    accuracy = report["known_subject_accuracy"]
    accuracy_text = "n/a" if accuracy is None else f"{accuracy:.2%}"
    print(f"Input: {report['input_file']}")
    print(f"Total: {report['total']}")
    print(f"Known-subject accuracy: {accuracy_text} ({report['known_subject_total']} labeled)")
    print("Predicted counts:")
    for subject, count in sorted(report["predicted_counts"].items()):
        print(f"  {subject}: {count}")
    if report["mismatch_counts"]:
        print("Mismatches:")
        for pair, count in sorted(report["mismatch_counts"].items()):
            print(f"  {pair}: {count}")


if __name__ == "__main__":
    main()

