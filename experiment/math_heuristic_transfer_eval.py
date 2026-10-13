"""Evaluate additional method routing without introducing solver answer keys."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from math_agent.agent_ability.math_heuristics.router import index


def evaluate() -> dict:
    dataset = json.loads((ROOT / "experiment/math_heuristic_transfer_cases.json").read_text(encoding="utf-8"))
    records = []
    known = {card["name"] for card in index().skills}
    for row in dataset["cases"]:
        if set(row["acceptable"]) - known:
            raise ValueError(f"Unknown applicability label: {row['acceptable']}")
        route = index().search(row["text"])
        selected = [item["name"] for item in route["selected"]]
        correct = bool(selected and set(selected) <= set(row["acceptable"])) if row["acceptable"] else not selected
        records.append({**row, "selected": selected, "correct": correct, "route": route})
    relevant = sum(row["correct"] for row in records if row["selected"])
    matched = sum(bool(row["selected"]) for row in records)
    correct = sum(row["correct"] for row in records)
    return {"case_count": len(records), "correct": correct, "accuracy": correct / len(records),
            "matched": matched, "precision": relevant / matched if matched else 0,
            "scope": dataset["scope"], "records": records}


if __name__ == "__main__":
    report = evaluate()
    (ROOT / "output/math_heuristic_transfer_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, ensure_ascii=False, indent=2))
    print("mismatches:", [(row["subject"], row["selected"], row["text"]) for row in report["records"] if not row["correct"]])
