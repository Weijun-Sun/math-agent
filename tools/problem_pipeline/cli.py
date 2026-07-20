"""CLI 入口：python -m tools.problem_pipeline {collect|analyze|mine-rules|retrieve}。

四个子命令：
- collect: 导入 JSONL → 去重 → 校验 → 写出 imported.jsonl
- analyze: 读取题目+输出 → 12 类错误分类 → 写出 error_cases.jsonl + correct_cases.jsonl + suspected_errors.jsonl + 报告
- mine-rules: 读取 error_cases + correct_cases → 聚类 → 挖掘候选规则 → 写出 rule_candidates.jsonl
- retrieve: 按 problem_id 检索类比案例
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# 确保 repo root 在 sys.path 中
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """读取 JSONL 文件。"""
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """写出 JSONL 文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            data = record.to_dict() if hasattr(record, "to_dict") else record
            f.write(json.dumps(data, ensure_ascii=False) + "\n")


def _read_records_as_dicts(path: Path, target_class: type | None = None) -> list[Any]:
    """读取 JSONL 并转为指定 dataclass 列表。"""
    raw_records = _read_jsonl(path)
    if target_class is None:
        return raw_records
    from_dict = getattr(target_class, "from_dict", None)
    if from_dict is None:
        return raw_records
    return [from_dict(r) for r in raw_records]


def cmd_collect(args: argparse.Namespace) -> None:
    """collect 子命令：导入 JSONL → 去重 → 校验 → 写出。"""
    from tools.problem_pipeline.collectors.jsonl_collector import collect_jsonl

    input_path = Path(args.input)
    output_path = Path(args.output)

    summary = collect_jsonl(input_path, output_path)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def cmd_analyze(args: argparse.Namespace) -> None:
    """analyze 子命令：错误检测 + 正确案例提取 + 报告生成。"""
    from tools.evaluation.eval_sample import load_jsonl
    from tools.problem_pipeline.error_detector import (
        detect_errors,
        detect_route_mismatches,
        detect_suspected_errors,
        extract_correct_cases,
    )
    from tools.problem_pipeline.error_cluster import cluster_errors
    from tools.problem_pipeline.report import generate_report, write_report, write_jsonl
    from tools.problem_pipeline.schemas import ErrorCase, RouteMismatch

    problems_path = Path(args.problems)
    output_dir = Path(args.outputs)
    errors_path = Path(args.errors)

    # 可选输出路径
    correct_path = Path(args.correct) if args.correct else errors_path.parent / "correct_cases.jsonl"
    suspected_path = Path(args.suspected) if args.suspected else errors_path.parent / "suspected_errors.jsonl"
    report_path = Path(args.report) if args.report else errors_path.parent / "report.md"

    items = load_jsonl(problems_path)

    # 检测错误
    error_cases = detect_errors(items, output_dir)
    # 检测疑似错误
    suspected_errors = detect_suspected_errors(items, output_dir)
    # 提取正确案例
    correct_cases = extract_correct_cases(items, output_dir)
    # 聚类
    clusters = cluster_errors(error_cases)

    # 写出
    _write_jsonl(errors_path, error_cases)
    _write_jsonl(correct_path, correct_cases)
    write_jsonl(suspected_path, suspected_errors)

    # 检测「答案正确但 router 误路由」的信号（独立于错误检测，不改动既有语义）
    route_mismatches = detect_route_mismatches(items, output_dir)
    route_mismatches_path = Path(args.route_mismatches) if args.route_mismatches else errors_path.parent / "route_mismatches.jsonl"
    _write_jsonl(route_mismatches_path, route_mismatches)

    # 生成报告
    report_text = generate_report(
        error_cases, correct_cases, clusters, [], suspected_errors,
    )
    write_report(report_path, report_text)

    summary = {
        "total": len(items),
        "errors": len(error_cases),
        "correct": len(correct_cases),
        "suspected": len(suspected_errors),
        "route_mismatches": len(route_mismatches),
        "clusters": len(clusters),
        "error_cases_path": str(errors_path),
        "correct_cases_path": str(correct_path),
        "suspected_errors_path": str(suspected_path),
        "route_mismatches_path": str(route_mismatches_path),
        "report_path": str(report_path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def cmd_mine_rules(args: argparse.Namespace) -> None:
    """mine-rules 子命令：聚类 + 候选规则挖掘。"""
    from tools.problem_pipeline.rule_miner import mine_rules
    from tools.problem_pipeline.error_cluster import cluster_errors
    from tools.problem_pipeline.report import generate_report, write_report
    from tools.problem_pipeline.schemas import CorrectCase, ErrorCase, RouteMismatch

    errors_path = Path(args.errors)
    output_path = Path(args.output)

    # 正确案例路径（可选）
    correct_path = Path(args.correct) if args.correct else errors_path.parent / "correct_cases.jsonl"

    error_cases = _read_records_as_dicts(errors_path, ErrorCase)
    correct_cases: list = []
    if correct_path.exists():
        correct_cases = _read_records_as_dicts(correct_path, CorrectCase)

    # 读取 route mismatch 信号（可选）
    route_mismatches: list[RouteMismatch] | None = None
    if args.route_mismatches:
        route_mismatches_path = Path(args.route_mismatches)
        if route_mismatches_path.exists():
            route_mismatches = _read_records_as_dicts(route_mismatches_path, RouteMismatch)

    # 挖掘候选规则
    rule_candidates = mine_rules(error_cases, correct_cases, route_mismatches=route_mismatches)

    # 聚类（用于报告）
    clusters = cluster_errors(error_cases)

    # 写出候选规则
    _write_jsonl(output_path, rule_candidates)

    # 生成报告
    report_path = output_path.parent / "rule_report.md"
    report_text = generate_report(error_cases, correct_cases, clusters, rule_candidates)
    write_report(report_path, report_text)

    summary = {
        "error_cases": len(error_cases),
        "correct_cases": len(correct_cases),
        "clusters": len(clusters),
        "rule_candidates": len(rule_candidates),
        "route_mismatch_rules": sum(1 for r in rule_candidates if r.failure_type == "route_mismatch"),
        "output_path": str(output_path),
        "report_path": str(report_path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def cmd_retrieve(args: argparse.Namespace) -> None:
    """retrieve 子命令：类比检索。"""
    from tools.evaluation.eval_sample import load_jsonl, load_output
    from tools.problem_pipeline.analogy import retrieve_similar
    from tools.problem_pipeline.schemas import CorrectCase, ErrorCase
    from tools.evaluation.build_ledger import trace_events, trace_content

    problem_id = str(args.problem_id)
    top_k = args.top_k

    # 读取历史案例
    errors_path = Path(args.errors) if args.errors else Path("data/knowledge/error_cases.jsonl")
    correct_path = Path(args.correct) if args.correct else Path("data/knowledge/correct_cases.jsonl")

    error_cases: list[ErrorCase] = []
    if errors_path.exists():
        error_cases = _read_records_as_dicts(errors_path, ErrorCase)

    correct_cases: list[CorrectCase] = []
    if correct_path.exists():
        correct_cases = _read_records_as_dicts(correct_path, CorrectCase)

    # 获取查询题目的题面文本
    problem_text = ""
    if args.problems and args.outputs:
        problems_path = Path(args.problems)
        output_dir = Path(args.outputs)
        items = load_jsonl(problems_path)
        for item in items:
            if str(item.get("idx", "")) == problem_id or str(item.get("id", "")) == problem_id:
                problem_text = item.get("problem", "")
                break

    if not problem_text:
        # 尝试从 error_cases 中获取题面
        for ec in error_cases:
            if ec.problem_id == problem_id:
                problem_text = ec.evidence.get("matched_keywords", [])
                if isinstance(problem_text, list):
                    problem_text = " ".join(str(k) for k in problem_text)
                break

    if not problem_text:
        # 题面未找到时使用空字符串，retrieve_similar 仍可基于 error_cases 检索
        problem_text = problem_id

    results = retrieve_similar(
        problem_id, problem_text, error_cases, correct_cases, top_k,
    )

    output_data = [r.to_dict() for r in results]
    print(json.dumps({
        "query_problem_id": problem_id,
        "top_k": top_k,
        "results": output_data,
    }, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    """构建 CLI 参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="python -m tools.problem_pipeline",
        description="Problem Pipeline 离线题目研发工具",
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # collect
    collect_parser = subparsers.add_parser("collect", help="导入 JSONL → 去重 → 校验")
    collect_parser.add_argument("--input", required=True, help="输入 JSONL 文件路径")
    collect_parser.add_argument("--output", required=True, help="输出 JSONL 文件路径")
    collect_parser.set_defaults(func=cmd_collect)

    # analyze
    analyze_parser = subparsers.add_parser("analyze", help="错误检测 + 分类 + 报告")
    analyze_parser.add_argument("--problems", required=True, help="题目 JSONL 文件路径")
    analyze_parser.add_argument("--outputs", required=True, help="输出目录路径（含 {idx}.json）")
    analyze_parser.add_argument("--errors", required=True, help="错误案例输出路径")
    analyze_parser.add_argument("--correct", default=None, help="正确案例输出路径（默认同 errors 目录）")
    analyze_parser.add_argument("--suspected", default=None, help="疑似错误输出路径")
    analyze_parser.add_argument("--report", default=None, help="报告输出路径")
    analyze_parser.add_argument(
        "--route-mismatches", default="data/knowledge/route_mismatches.jsonl",
        help="「答案正确但路由错」信号输出路径（独立于错误检测）",
    )
    analyze_parser.set_defaults(func=cmd_analyze)

    # mine-rules
    mine_parser = subparsers.add_parser("mine-rules", help="聚类 + 候选规则挖掘")
    mine_parser.add_argument("--errors", required=True, help="错误案例 JSONL 路径")
    mine_parser.add_argument("--output", required=True, help="候选规则输出路径")
    mine_parser.add_argument("--correct", default=None, help="正确案例 JSONL 路径")
    mine_parser.add_argument(
        "--route-mismatches", default=None,
        help="「答案正确但路由错」信号 JSONL 路径（可选，用于产出 router 改进候选规则）",
    )
    mine_parser.set_defaults(func=cmd_mine_rules)

    # retrieve
    retrieve_parser = subparsers.add_parser("retrieve", help="类比检索")
    retrieve_parser.add_argument("--problem-id", required=True, help="查询题目 ID")
    retrieve_parser.add_argument("--top-k", type=int, default=5, help="返回结果数量")
    retrieve_parser.add_argument("--errors", default=None, help="错误案例 JSONL 路径")
    retrieve_parser.add_argument("--correct", default=None, help="正确案例 JSONL 路径")
    retrieve_parser.add_argument("--problems", default=None, help="题目 JSONL 路径（用于获取题面）")
    retrieve_parser.add_argument("--outputs", default=None, help="输出目录路径（用于获取题面）")
    retrieve_parser.set_defaults(func=cmd_retrieve)

    return parser


def main(argv: list[str] | None = None) -> None:
    """CLI 主入口。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not hasattr(args, "func"):
        parser.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()
