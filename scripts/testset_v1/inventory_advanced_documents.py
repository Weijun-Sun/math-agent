"""Hash and inventory advanced-course PDF sources without exporting PDF text.

Problem-marker counts are conservative discovery hints, never final question
counts.  Every selected statement still requires human boundary and formula
review before it becomes an authored candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_ROOT = ROOT / "tmp" / "testset_v1_sources"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_advanced_inventory"
STRICT_PROBLEM = re.compile(
    r"(?im)^\s*(?:problem|question|exercise|problem\s+set|题目|问题)\s*(?:[A-Z]?\d+|[IVX]+)?\s*[.：:)]?"
)
LOOSE_NUMBERED = re.compile(r"(?m)^\s*(?:\d{1,2}|[IVX]{1,5})\s*[.)：:]\s+\S")
SOLUTION_MARKER = re.compile(r"(?im)^\s*(?:solution|answer|solutions|answers|解答|答案)\s*(?:\d+)?\s*[.：:)]?")
SOLUTION_NAME = re.compile(r"(?i)(?:sol(?:ution)?s?|answers?|key)(?:\b|[_-])")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def inspect_pdf(path: Path, source_root: Path, max_text_pages: int) -> Dict[str, Any]:
    relative = relative_posix(path, source_root)
    result: Dict[str, Any] = {
        "relative_path": relative,
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "page_count": None,
        "text_scan_requested": max_text_pages > 0,
        "text_pages_scanned": 0,
        "text_character_count": 0,
        "strict_problem_markers": 0,
        "loose_numbered_markers": 0,
        "solution_markers": 0,
        "name_suggests_solution": bool(SOLUTION_NAME.search(path.stem)),
        "text_scan_truncated": False,
        "parse_status": "pending",
    }
    try:
        reader = PdfReader(str(path), strict=False)
        result["page_count"] = len(reader.pages)
        scan_count = min(len(reader.pages), max_text_pages)
        result["text_scan_truncated"] = len(reader.pages) > scan_count
        for page in reader.pages[:scan_count]:
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            result["text_pages_scanned"] += int(bool(text.strip()))
            result["text_character_count"] += len(text)
            result["strict_problem_markers"] += len(STRICT_PROBLEM.findall(text))
            result["loose_numbered_markers"] += len(LOOSE_NUMBERED.findall(text))
            result["solution_markers"] += len(SOLUTION_MARKER.findall(text))
        result["parse_status"] = "ok"
    except Exception as exc:
        result["parse_status"] = "error"
        result["error_code"] = type(exc).__name__
    return result


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_jsonl(rows: Iterable[Dict[str, Any]]) -> str:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    )


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def group_key(relative_path: str) -> str:
    parts = Path(relative_path).parts
    return "/".join(parts[:2]) if len(parts) >= 2 else parts[0]


def duplicate_groups(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_hash: Dict[str, List[str]] = defaultdict(list)
    for row in rows:
        by_hash[row["sha256"]].append(row["relative_path"])
    return [
        {
            "sha256": digest,
            "member_count": len(paths),
            "relative_paths": sorted(paths),
            "review_status": "exact_duplicate",
        }
        for digest, paths in sorted(by_hash.items())
        if len(paths) > 1
    ]


def summarize(rows: Sequence[Dict[str, Any]], duplicates: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    text_scan_enabled = any(row["text_scan_requested"] for row in rows)
    groups: Dict[str, Dict[str, Any]] = {}
    for key in sorted({group_key(row["relative_path"]) for row in rows}):
        members = [row for row in rows if group_key(row["relative_path"]) == key]
        groups[key] = {
            "pdf_count": len(members),
            "bytes": sum(row["bytes"] for row in members),
            "pages": sum(row["page_count"] or 0 for row in members),
            "parse_errors": sum(row["parse_status"] != "ok" for row in members),
            "strict_problem_markers": sum(row["strict_problem_markers"] for row in members),
            "loose_numbered_markers": sum(row["loose_numbered_markers"] for row in members),
            "solution_like_documents": sum(
                bool(row["name_suggests_solution"] or row["solution_markers"]) for row in members
            ),
        }
    return {
        "status": "document_inventory_not_final_question_count",
        "pdf_count": len(rows),
        "bytes": sum(row["bytes"] for row in rows),
        "pages": sum(row["page_count"] or 0 for row in rows),
        "parse_errors": sum(row["parse_status"] != "ok" for row in rows),
        "text_scan_enabled": text_scan_enabled,
        "textless_or_image_only": (
            sum(row["text_character_count"] == 0 for row in rows) if text_scan_enabled else None
        ),
        "strict_problem_markers": sum(row["strict_problem_markers"] for row in rows),
        "loose_numbered_markers": sum(row["loose_numbered_markers"] for row in rows),
        "exact_duplicate_document_groups": len(duplicates),
        "exact_duplicate_document_members": sum(row["member_count"] for row in duplicates),
        "groups": groups,
        "warning": "Marker counts are heuristic discovery signals and must not be reported as verified question counts.",
    }


def run(args: argparse.Namespace) -> int:
    roots = [args.source_root / name for name in args.include]
    pdfs = sorted(
        {path for root in roots if root.exists() for path in root.rglob("*.pdf")},
        key=lambda path: path.as_posix(),
    )
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        rows = list(executor.map(lambda path: inspect_pdf(path, args.source_root, args.max_text_pages), pdfs))
    rows.sort(key=lambda row: row["relative_path"])
    duplicates = duplicate_groups(rows)
    summary = summarize(rows, duplicates)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    document_path = args.output_dir / "documents.jsonl"
    duplicate_path = args.output_dir / "duplicate_documents.jsonl"
    summary_path = args.output_dir / "summary.json"
    atomic_write(document_path, render_jsonl(rows))
    atomic_write(duplicate_path, render_jsonl(duplicates))
    atomic_write(summary_path, render_json(summary))
    manifest = {
        "status": "complete",
        "files": [
            {
                "relative_path": path.name,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in (document_path, duplicate_path, summary_path)
        ],
    }
    atomic_write(args.output_dir / "run_manifest.json", render_json(manifest))
    print(render_json(summary), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--max-text-pages", type=int, default=120)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.include:
        args.include = ["Advanced-A", "Advanced-B", "Advanced-C"]
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
