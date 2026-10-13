"""Validate proposed structural filters without changing the frozen solver."""

from copy import deepcopy
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.build_math_heuristic_corpus_report import read_jsonl
from math_agent.agent_ability.math_heuristics.router import KeywordIndex, index


def candidate_index() -> KeywordIndex:
    cards = deepcopy(index().skills)
    by_name = {card["name"]: card for card in cards}
    for change in json.loads((ROOT / "experiment/math_heuristic_followup_candidates.json").read_text(encoding="utf-8"))["overrides"]:
        by_name[change["name"]].update(change)
    card = by_name["functional-equation-probes"]
    card["requires"] = [
        ["function", "functional equation", "函数", "值域", "特殊代入"],
        ["satisfies", "satisfying", "satisfy", "for all", "for any", "functional equation", "函数方程", "值域", "特殊代入"],
    ]
    by_name["analytic-transform-structure"]["requires"] = [[
        "fourier", "integral transform", "complex", "contour", "residue theorem", "pole",
        "围道", "支路", "留数", "复分析", "积分变换",
    ]]
    by_name["adversarial-pairing"]["requires"] = [[
        "game", "strategy", "take turns", "play optimally", "alternate turns", "alternately",
        "轮流", "博弈", "对手", "必胜",
    ]]
    by_name["boundary-connectivity-state"]["requires"].append([
        "hamiltonian", "frontier", "grid", "strip", "lattice", "cylinder", "permutation",
        "x_{i+1}", "y_{i+1}", "边界状态", "网格", "连通性",
    ])
    by_name["digit-prefix-state"]["requires"] = [[
        "restricted", "allowed", "leading", "representation", "divisible", "sum of",
        "deleting", "delete", "removing", "contains", "formed", "zero", "digits of",
        "set", "smallest", "largest", "most", "at least", "数位", "前导零", "数位和",
    ]]
    return KeywordIndex(cards)


def mathematical_query(text: str) -> str:
    # Remove only clauses that explicitly describe unrelated background.
    text = re.sub(r"\b(?:the )?title mentions\b[^.;\n]*?(?=\bbut\b|[.;\n]|$)", " ", text, flags=re.I)
    text = re.sub(r"\b(?:it is|this is|that is) unrelated to\b[^.;\n]*", " ", text, flags=re.I)
    return text


def evaluate() -> dict:
    router = candidate_index()
    annotations = json.loads((ROOT / "experiment/math_heuristic_annotations.json").read_text(encoding="utf-8"))
    labels = {row["idx"]: row["methods"] for row in annotations["problems"]}
    groups = {
        "original_112": [{"text": row["problem"], "acceptable": labels[row["idx"]], "idx": row["idx"]}
                         for row in read_jsonl(Path("E:/挑战杯实验/problems_new.jsonl"))],
        "additional_48": json.loads((ROOT / "experiment/math_heuristic_transfer_cases.json").read_text(encoding="utf-8"))["cases"],
    }
    reports = {}
    for name, cases in groups.items():
        records = []
        for row in cases:
            route = router.search(mathematical_query(row["text"]))
            selected = [item["name"] for item in route["selected"]]
            correct = bool(selected and set(selected) <= set(row["acceptable"])) if row["acceptable"] else not selected
            records.append({**row, "selected": selected, "correct": correct})
        matched = sum(bool(row["selected"]) for row in records)
        relevant = sum(row["correct"] for row in records if row["selected"])
        reports[name] = {"count": len(records), "correct": sum(row["correct"] for row in records),
                         "accuracy": sum(row["correct"] for row in records) / len(records),
                         "precision": relevant / matched if matched else 0, "records": records}
    return {"scope": "Offline proposed filters, tuned development cases, not production or solver accuracy.", **reports}


if __name__ == "__main__":
    report = evaluate()
    (ROOT / "output/math_heuristic_candidate_routing_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: {k: v for k, v in value.items() if k != "records"} if isinstance(value, dict) else value
                      for key, value in report.items()}, ensure_ascii=False, indent=2))
    for name in ("original_112", "additional_48"):
        print(name, "mismatches:", [(row.get("idx", row.get("subject")), row["selected"])
                                     for row in report[name]["records"] if not row["correct"]])
