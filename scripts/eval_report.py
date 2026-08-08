"""评估报告生成脚本：比对 outputs 目录下的模型输出结果与原始输入 JSONL 中的标准答案，生成分科目的准确率报告。"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict

from math_agent.verification.answer_check import answers_match


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate output results against ground truth JSONL.")
    parser.add_argument("--input_file", required=True, help="Path to input JSONL containing ground truth.")
    parser.add_argument("--output_dir", required=True, help="Directory containing per-problem output JSONs.")
    parser.add_argument("--report_file", default="reports/evaluation_report.json", help="Path to save evaluation report.")
    return parser.parse_args()


def load_ground_truth(input_path: Path) -> Dict[Any, Dict[str, Any]]:
    gt_map = {}
    with input_path.open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if not line.strip():
                continue
            item = json.loads(line)
            key = item.get("idx", idx)
            gt_map[str(key)] = item
    return gt_map


def main() -> None:
    args = parse_args()
    input_path = Path(args.input_file)
    output_dir = Path(args.output_dir)
    report_path = Path(args.report_file)

    gt_map = load_ground_truth(input_path)
    print(f"Loaded {len(gt_map)} ground truth items from {input_path}")

    total_count = 0
    correct_count = 0
    missing_count = 0

    subject_stats = defaultdict(lambda: {"total": 0, "correct": 0})
    source_stats = defaultdict(lambda: {"total": 0, "correct": 0})

    for key, gt_item in gt_map.items():
        out_file = output_dir / f"{key}.json"
        subject = gt_item.get("subject", "未分类")
        source = gt_item.get("source", "未知来源")
        gold_answer = str(gt_item.get("answer", "")).strip()

        subject_stats[subject]["total"] += 1
        source_stats[source]["total"] += 1
        total_count += 1

        if not out_file.exists():
            missing_count += 1
            continue

        try:
            with out_file.open("r", encoding="utf-8") as f:
                res_data = json.load(f)
            
            pred_text = res_data.get("final_response", "")
            match_res = answers_match(pred_text, gold_answer)

            if match_res.gold_match:
                correct_count += 1
                subject_stats[subject]["correct"] += 1
                source_stats[source]["correct"] += 1
        except Exception as e:
            print(f"Error parsing {out_file}: {e}")

    acc = (correct_count / total_count * 100) if total_count > 0 else 0.0

    print("\n=================== 评测结果汇总 ===================")
    print(f"总测试题目数: {total_count}")
    print(f"已完成/未找到: {total_count - missing_count} / {missing_count}")
    print(f"答对题目数: {correct_count}")
    print(f"总体准确率 (Accuracy): {acc:.2f}%\n")

    print("--- 按【18大类学科】分类准确率 ---")
    subj_report = {}
    for subj, stat in sorted(subject_stats.items(), key=lambda x: x[1]["total"], reverse=True):
        tot = stat["total"]
        cor = stat["correct"]
        s_acc = (cor / tot * 100) if tot > 0 else 0.0
        subj_report[subj] = {"total": tot, "correct": cor, "accuracy": round(s_acc, 2)}
        print(f"  [{subj}]: {cor}/{tot} ({s_acc:.1f}%)")

    report_data = {
        "total_count": total_count,
        "correct_count": correct_count,
        "missing_count": missing_count,
        "accuracy_pct": round(acc, 2),
        "subject_breakdown": subj_report,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    print(f"\n详细报告已保存至: {report_path.resolve()}")


if __name__ == "__main__":
    main()
