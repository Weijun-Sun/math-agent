from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader


DEFAULT_PDF = Path("chinese-mathematical-olympiads.pdf")
DEFAULT_OUTPUT = Path("data/sample_data/chinese_math_olympiads_non_geometry.jsonl")

CHAPTER_PAGES = range(4, 72)  # PDF pages 5..72, the CMO chapter.
YEAR_RE = re.compile(r"(19\d{2}|20\d{2})\s*年.*数学奥林匹克")
PROBLEM_START_RE = re.compile(r"^\s*(\d+)\.\s*(.*)$")
CMO_HEADER_RE = re.compile(r"\s*\d+\s+1\s+全国中学生数学奥林匹克竞赛\s*\(CMO\)\s*$")
SOLUTION_LINE_RE = re.compile(r"^\s*(?:证明\s*\d|证明[.。]|解[.。]|答[.。])")

GEOMETRY_KEYWORDS = (
    "△",
    "∠",
    "三角形",
    "四边形",
    "多边形",
    "正方形",
    "矩形",
    "菱形",
    "圆",
    "圆周",
    "圆心",
    "半径",
    "直径",
    "弦",
    "切线",
    "相切",
    "内切",
    "外接",
    "角平分线",
    "垂直",
    "平行",
    "线段",
    "直线",
    "射线",
    "边长",
    "边上",
    "顶点",
    "中点",
    "面积",
    "周长",
    "体积",
    "平面",
    "空间",
    "球",
    "四面体",
    "多面体",
    "棱",
    "凸",
)

TRIANGLE_INEQUALITY_PHRASES = (
    "某个三角形的三条边长",
    "三条边长",
)


def _clean_line(line: str) -> str:
    line = line.replace("\x00", " ").strip()
    line = CMO_HEADER_RE.sub("", line).strip()
    return line


def _normalize_problem_text(lines: list[str]) -> str:
    text = " ".join(part.strip() for part in lines if part.strip())
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:?!，。；：？！])", r"\1", text)
    text = CMO_HEADER_RE.sub("", text).strip()
    return text


def _is_chapter_or_year_header(line: str) -> bool:
    if YEAR_RE.search(line):
        return True
    return "全国中学生数学奥林匹克竞赛" in line or line.startswith("第一章")


def _looks_like_geometry(problem: str) -> bool:
    hits = [keyword for keyword in GEOMETRY_KEYWORDS if keyword in problem]
    if not hits:
        return False
    if set(hits).issubset({"三角形", "边长"}) and any(
        phrase in problem for phrase in TRIANGLE_INEQUALITY_PHRASES
    ):
        return False
    return True


def _classify_subject(problem: str) -> str:
    if any(term in problem for term in ("复数", "复根", "复平面")):
        return "复分析"
    if any(term in problem for term in ("整数", "整除", "同余", "素数", "质数", "约数", "因数", "最大公约数", "平方因子")):
        return "数论"
    if any(term in problem for term in ("染色", "排列", "组合", "子集", "集合", "选手", "比赛", "配对", "图", "航线", "机场", "路径")):
        return "组合概率"
    if any(term in problem for term in ("群", "环", "域")):
        return "抽象代数"
    if any(term in problem for term in ("导数", "积分", "极限")):
        return "微积分"
    return "其他"


def _problem_type(problem: str) -> str:
    return "proof" if any(term in problem for term in ("求证", "证明", "试证", "请证明")) else "general"


def extract_cmo_problems(pdf_path: Path) -> list[dict[str, object]]:
    reader = PdfReader(str(pdf_path))
    records: list[dict[str, object]] = []
    current_year: str | None = None
    current: dict[str, object] | None = None

    def commit_current() -> None:
        nonlocal current
        if current is None:
            return
        problem = _normalize_problem_text(current["lines"])  # type: ignore[arg-type]
        if problem:
            current["problem"] = problem
            records.append(current)
        current = None

    for page_index in CHAPTER_PAGES:
        page_text = (reader.pages[page_index].extract_text() or "").replace("\x00", " ")
        for raw_line in page_text.splitlines():
            line = _clean_line(raw_line)
            if not line:
                continue

            year_match = YEAR_RE.search(line)
            if year_match:
                current_year = year_match.group(1)
                continue
            if _is_chapter_or_year_header(line):
                continue

            start_match = PROBLEM_START_RE.match(line)
            if start_match:
                commit_current()
                current = {
                    "year": int(current_year) if current_year else None,
                    "problem_no": int(start_match.group(1)),
                    "lines": [start_match.group(2).strip()],
                }
                continue

            if current is None:
                continue

            if SOLUTION_LINE_RE.match(line) and len(current["lines"]) > 1:  # type: ignore[arg-type]
                commit_current()
                continue

            current["lines"].append(line)  # type: ignore[index, union-attr]

    commit_current()
    return records


def build_dataset(pdf_path: Path) -> list[dict[str, object]]:
    raw_problems = extract_cmo_problems(pdf_path)
    dataset: list[dict[str, object]] = []
    for item in raw_problems:
        problem = str(item["problem"])
        if _looks_like_geometry(problem):
            continue

        year = item["year"]
        problem_no = item["problem_no"]
        problem_id = f"CMO-{year}-{int(problem_no):02d}"
        problem_type = _problem_type(problem)
        dataset.append(
            {
                "idx": problem_id,
                "problem": problem,
                "answer": "待补充",
                "subject": _classify_subject(problem),
                "subfield": "中国数学奥林匹克非几何题",
                "source": "chinese-mathematical-olympiads.pdf",
                "year": year,
                "problem_no": problem_no,
                "competition": "全国中学生数学奥林匹克竞赛(CMO)",
                "problem_type": problem_type,
                "tags": ["CMO", "non_geometry", "answer_pending"],
            }
        )
    return dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="Build CMO non-geometry JSONL from the local PDF.")
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    dataset = build_dataset(args.pdf)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        for item in dataset:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(f"wrote {len(dataset)} records to {args.output}")


if __name__ == "__main__":
    main()
