"""Audit and enrich the AIME2025 evaluation set with its answer oracle.

The checked-in oracle includes an AoPS source URL for every answer.  The
script matches by normalized problem text rather than row number, so reordered
or renamed input records cannot silently receive the wrong answer.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path
from typing import Any


def _normalize_problem(value: Any) -> str:
    text = str(value or "").replace("$", "")
    text = re.sub(r"\\[A-Za-z]+", "", text)
    text = re.sub(r"[^a-z0-9]+", "", text.casefold())
    return text


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number} is not an object")
        rows.append(value)
    return rows


def _find_target(root: Path) -> Path:
    candidates = [
        path for path in root.glob("data/AIME2025*jsonl")
        if "6" not in path.name and path.name != "aime2025.jsonl"
    ]
    if not candidates:
        raise FileNotFoundError("AIME2025 target JSONL was not found")
    return max(candidates, key=lambda path: path.stat().st_size)


def _online_probe(urls: list[str], timeout: float) -> dict[str, Any]:
    checked = 0
    reachable = 0
    failures: list[dict[str, str]] = []
    for url in urls:
        checked += 1
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                reachable += 1
                if int(getattr(response, "status", 200)) >= 400:
                    failures.append({"url": url, "error": f"HTTP {response.status}"})
        except Exception as exc:  # network access is diagnostic only
            failures.append({"url": url, "error": f"{type(exc).__name__}: {exc}"})
    return {"checked": checked, "reachable": reachable, "failures": failures}


def audit(root: Path, *, online: bool = False, timeout: float = 10.0) -> dict[str, Any]:
    target = _find_target(root)
    oracle_path = root / "data/AIME2025/aime2025.jsonl"
    target_rows = _load_jsonl(target)
    oracle_rows = _load_jsonl(oracle_path)
    oracle: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    for row in oracle_rows:
        key = _normalize_problem(row.get("problem"))
        if not key:
            continue
        if key in oracle and str(oracle[key].get("answer")) != str(row.get("answer")):
            duplicates.append(key)
        oracle[key] = row

    enriched: list[dict[str, Any]] = []
    missing: list[Any] = []
    matched = 0
    for row in target_rows:
        item = dict(row)
        source = oracle.get(_normalize_problem(row.get("problem")))
        if source is None or str(source.get("answer") or "").strip() == "":
            missing.append(row.get("idx"))
            item["reference_answer"] = ""
            item["reference_source"] = "UNRESOLVED"
        else:
            matched += 1
            item["reference_answer"] = str(source["answer"]).strip()
            item["reference_source"] = str(source.get("source") or "").strip()
        enriched.append(item)

    urls = [str(row.get("reference_source") or "") for row in enriched if row.get("reference_source")]
    result: dict[str, Any] = {
        "target_path": str(target),
        "oracle_path": str(oracle_path),
        "target_count": len(target_rows),
        "oracle_count": len(oracle_rows),
        "matched_count": matched,
        "missing_indices": missing,
        "oracle_conflict_keys": duplicates,
        "all_answers_present": not missing and not duplicates and matched == len(target_rows),
        "source_urls_count": len(urls),
        "source_policy": "checked-in answer oracle with per-problem AoPS URLs; online probe is separate and never fills answers",
    }
    if online:
        result["online_probe"] = _online_probe(urls, timeout)
    output = root / "data/AIME2025_题目测试集_with_answers.jsonl"
    output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in enriched),
        encoding="utf-8",
    )
    result["enriched_path"] = str(output)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--online", action="store_true", help="Probe each recorded source URL")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    result = audit(root, online=args.online, timeout=args.timeout)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["all_answers_present"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
