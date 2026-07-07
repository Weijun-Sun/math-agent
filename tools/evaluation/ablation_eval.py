from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.evaluation.eval_sample import evaluate



#消融实验对比脚本。
#对比多个不同版本/不同设置跑出来的输出目录，看哪个准确率更高。
def parse_run(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("--run must use name=output_dir format")
    name, output_dir = value.split("=", 1)
    name = name.strip()
    if not name:
        raise argparse.ArgumentTypeError("run name cannot be empty")
    return name, Path(output_dir)


def build_report(input_file: Path, runs: list[tuple[str, Path]]) -> dict:
    reports = []
    for name, output_dir in runs:
        report = evaluate(input_file, output_dir)
        reports.append(
            {
                "name": name,
                "output_dir": str(output_dir),
                "counts": report["counts"],
                "total_with_answer": report["total_with_answer"],
                "accuracy": report["accuracy"],
                "by_subject": report.get("by_subject", {}),
            }
        )
    return {
        "input_file": str(input_file),
        "runs": reports,
    }


def print_report(report: dict) -> None:
    print(f"Input: {report['input_file']}")
    print("Runs:")
    for run in report["runs"]:
        counts = run["counts"]
        print(
            f"- {run['name']}: {run['accuracy']:.2%} "
            f"({counts['correct']}/{run['total_with_answer']}), "
            f"wrong={counts['wrong']}, missing={counts['missing']}, error={counts['error']}"
        )
        for subject, subject_counts in run.get("by_subject", {}).items():
            print(
                f"    {subject}: {subject_counts['accuracy']:.2%} "
                f"({subject_counts['correct']}/{subject_counts['total_with_answer']})"
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare multiple local output directories as ablation runs.")
    parser.add_argument("--input_file", required=True, type=Path, help="Input JSONL with answer fields.")
    parser.add_argument("--run", action="append", required=True, type=parse_run, help="Ablation run in name=output_dir format.")
    parser.add_argument("--json", action="store_true", help="Print JSON report.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = build_report(args.input_file, args.run)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report)


if __name__ == "__main__":
    main()
