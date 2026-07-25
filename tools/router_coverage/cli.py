"""命令行入口：组装加载、分析、渲染流程�?

用法�?

    python -m tools.router_coverage <xlsx1> [xlsx2 ...] \
        [--markdown PATH] [--json PATH] [--threshold FLOAT] [--router MODULE]
"""

from __future__ import annotations

import argparse
import os
import sys

from tools.router_coverage.analyzer import analyze
from tools.router_coverage.loader import RouterIndex, load_knowledge_base
from tools.router_coverage.report import render_json, render_markdown

_DEFAULT_MD = os.path.join("outputs", "router_coverage", "report.md")
_DEFAULT_JSON = os.path.join("outputs", "router_coverage", "report.json")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tools.router_coverage",
        description="对比 Excel 分类知识库与 router 分类器，量化覆盖差距并生成报告�?,
    )
    parser.add_argument("xlsx", nargs="*", help="一个或多个知识�?xlsx 文件路径")
    parser.add_argument("--markdown", default=_DEFAULT_MD, help="Markdown 报告输出路径")
    parser.add_argument("--json", default=_DEFAULT_JSON, help="JSON 报告输出路径")
    parser.add_argument("--threshold", type=float, default=0.5, help="COVERED 判定阈值（默认 0.5�?)
    parser.add_argument(
        "--router",
        default="math_agent.knowledge.capabilities.router_taxonomy",
        help="router 规格模块名（默认 math_agent.knowledge.capabilities.router_taxonomy�?,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """程序入口，返回进程退出码�?""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.xlsx:
        parser.print_usage(sys.stderr)
        print("错误：至少提供一�?xlsx 路径�?, file=sys.stderr)
        return 2

    try:
        router = RouterIndex.load(args.router)
    except Exception as exc:  # noqa: BLE001 - 向用户暴露加载错�?
        print(f"错误：加�?router 模块 {args.router!r} 失败：{exc}", file=sys.stderr)
        return 1

    try:
        kb = load_knowledge_base(args.xlsx)
    except FileNotFoundError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    if not kb:
        print("错误：未从提供的 xlsx 中解析到任何小类规则�?, file=sys.stderr)
        return 1

    report = analyze(kb, router, threshold=args.threshold)

    md = render_markdown(report)
    js = render_json(report)

    md_path = os.path.abspath(args.markdown)
    js_path = os.path.abspath(args.json)
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    os.makedirs(os.path.dirname(js_path), exist_ok=True)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    with open(js_path, "w", encoding="utf-8") as f:
        f.write(js)

    o = report.overview
    print(f"已生�?Markdown 报告：{md_path}")
    print(f"已生�?JSON 报告：{js_path}")
    print(
        f"小类总数={o['total_subcategories']}  "
        f"COVERED={o['covered']} PARTIAL={o['partial']} GAP={o['gap']}  "
        f"整体覆盖�?{o['overall_coverage_pct']}%"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

