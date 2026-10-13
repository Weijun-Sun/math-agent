"""Offline grading only. Answer keys never enter the solving agent."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.build_math_heuristic_corpus_report import read_jsonl


def answer_content(text: str) -> str:
    text = str(text or "").strip()
    matches = list(re.finditer(r"\\boxed\s*\{|<answer[^>]*>", text))
    if matches:
        match = matches[-1]
        if match.group().startswith("<"):
            text = text[match.end():].split("</answer>", 1)[0]
        else:
            depth, end = 1, match.end()
            while end < len(text) and depth:
                depth += (text[end] == "{") - (text[end] == "}")
                end += 1
            if depth == 0:
                text = text[match.end():end - 1]
    text = unicodedata.normalize("NFKC", text).strip()
    for wrapper in ("$", "\\(", "\\)", "\\[", "\\]"):
        text = text.replace(wrapper, "")
    return text.strip().rstrip("。.;；")


def simple_grade(gold: str, candidate: str) -> tuple[bool | None, str]:
    gold, candidate = answer_content(gold), answer_content(candidate)
    if not candidate or candidate.upper() in {"UNKNOWN", "UNDETERMINED", "NONE"}:
        return False, "empty_answer"
    def literal_form(value: str) -> str:
        value = re.sub(r"\\(?:ldots|cdots|dots)(?![A-Za-z])", "...", value)
        value = value.replace("\u2026", "...")
        return re.sub(r"\s+", "", value)

    if literal_form(gold) == literal_form(candidate):
        return True, "exact"
    choices = r"[A-E](?:[ ,、，]*[A-E])*"
    if re.fullmatch(choices, gold) and re.fullmatch(choices, candidate):
        return set(re.findall("[A-E]", gold)) == set(re.findall("[A-E]", candidate)), "choice_set"
    truth = {"正确": True, "对": True, "是": True, "true": True, "错误": False,
             "错": False, "否": False, "false": False}
    if gold.casefold() in truth and candidate.casefold() in truth:
        return truth[gold.casefold()] == truth[candidate.casefold()], "boolean"
    if re.fullmatch(r"[+-]?\d+", gold) and re.fullmatch(r"[+-]?\d+", candidate):
        return int(gold) == int(candidate), "integer"
    return None, "requires_symbolic_check"


def _answer_parts(text: str) -> tuple[list[str], bool]:
    """Preserve complete lists; scalar extraction must not accept a subset."""
    value = answer_content(text).replace("，", ",").replace("、", ",")
    value = value.replace(r"\{", "{").replace(r"\}", "}")
    ordered = False
    if len(value) > 1 and (value[0], value[-1]) in {("{", "}"), ("(", ")"), ("[", "]")}:
        depth = 0
        closes_early = False
        for index, char in enumerate(value):
            if char == value[0]:
                depth += 1
            elif char == value[-1]:
                depth -= 1
                if depth == 0 and index < len(value) - 1:
                    closes_early = True
        if not closes_early and depth == 0:
            ordered = value[0] in "(["
            value = value[1:-1]
    depth, start, parts = 0, 0, []
    for index, char in enumerate(value):
        if char in "{([":
            depth += 1
        elif char in "})]":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(value[start:index].strip())
            start = index + 1
    parts.append(value[start:].strip())
    return parts, ordered


def symbolic_child(gold: str, candidate: str) -> dict:
    logging.disable(logging.CRITICAL)
    from math_verify import ExprExtractionConfig, LatexExtractionConfig, parse, verify
    configs = (LatexExtractionConfig(), ExprExtractionConfig())
    # Parent process supplies the hard timeout. Disabling the package's
    # Windows multiprocessing wrapper avoids nested unpicklable workers.
    expected_parts, ordered = _answer_parts(gold)
    submitted_parts, submitted_ordered = _answer_parts(candidate)
    if len(expected_parts) > 1 or len(submitted_parts) > 1:
        if len(expected_parts) != len(submitted_parts):
            return {"correct": False, "status": "answer_list_cardinality"}
        if len(expected_parts) > 12:
            return {"correct": False, "status": "needs_review"}
        edges = []
        for expected_part in expected_parts:
            matches = []
            for index, submitted_part in enumerate(submitted_parts):
                simple, _ = simple_grade(expected_part, submitted_part)
                same = simple if simple is not None else symbolic_child(expected_part, submitted_part)["correct"]
                if same:
                    matches.append(index)
            edges.append(matches)
        if ordered or submitted_ordered:
            correct = all(index in matches for index, matches in enumerate(edges))
        else:
            def match(index: int, used: set[int]) -> bool:
                if index == len(edges):
                    return True
                return any(match(index + 1, used | {candidate_index})
                           for candidate_index in edges[index] if candidate_index not in used)
            correct = match(0, set())
        return {"correct": correct, "status": "complete_answer_list"}
    expected = parse(gold, extraction_config=configs, parsing_timeout=None)
    submitted = parse(candidate, extraction_config=configs, parsing_timeout=None)
    usable = bool(expected and submitted and not all(isinstance(x, str) for x in expected)
                  and not all(isinstance(x, str) for x in submitted))
    return {"correct": bool(usable and verify(expected, submitted, timeout_seconds=None)),
            "status": "symbolic" if usable else "needs_review"}


def grade_answer(gold: str, candidate: str) -> dict:
    correct, status = simple_grade(gold, candidate)
    if correct is not None:
        return {"correct": correct, "status": status}
    try:
        child = subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--child"],
                               input=json.dumps({"gold": gold, "candidate": candidate}, ensure_ascii=False),
                               text=True, encoding="utf-8", capture_output=True, timeout=10)
        if child.returncode:
            return {"correct": False, "status": "needs_review", "error": child.stderr[-500:]}
        return json.loads(child.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError) as exc:
        return {"correct": False, "status": "needs_review", "error": type(exc).__name__}


def evaluate(input_path: Path, output_dir: Path) -> dict:
    records = []
    rows = read_jsonl(input_path)
    corpus_size = len(rows)
    manifest_path = output_dir / "manifest.json"
    if manifest_path.exists():
        selected = set(map(str, json.loads(manifest_path.read_text(encoding="utf-8"))["indices"]))
        rows = [row for row in rows if str(row["idx"]) in selected]
    review_path = output_dir / "manual_reviews.json"
    reviews = {}
    if review_path.exists():
        reviews = {str(row["idx"]): row for row in json.loads(review_path.read_text(encoding="utf-8"))["reviews"]}
    for row in rows:
        gold = row.get("ground_truth", row.get("answer"))
        if gold is None:
            raise ValueError(f"Missing evaluation answer for idx={row['idx']}")
        path = output_dir / f"{row['idx']}.json"
        result = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        graded = grade_answer(str(gold), str(result.get("final_response") or ""))
        review = reviews.get(str(row["idx"]))
        if review and result:
            import hashlib
            digest = hashlib.sha256(str(result.get("final_response") or "").encode("utf-8")).hexdigest()
            if review.get("candidate_sha256") != digest or not review.get("evidence"):
                raise ValueError(f"Manual review does not match the current answer: {row['idx']}")
            graded = {"correct": bool(review["correct"]), "status": "manual_review", "evidence": review["evidence"]}
        if not result:
            graded["status"] = "not_run"
        records.append({"idx": row["idx"], **graded, "expected": gold,
                        "submitted": result.get("final_response", ""), "elapsed_seconds": result.get("elapsed_seconds"),
                        "rounds": result.get("rounds"), "requests": result.get("request_budget", {}),
                        "routes": result.get("math_heuristics", {}).get("state", {}).get("routes", [])})
    correct = sum(row["correct"] for row in records)
    completed = sum(row["status"] != "not_run" for row in records)
    report = {"problem_count": len(rows), "corpus_size": corpus_size, "completed": completed, "correct": correct,
              "accuracy": correct / len(rows) if rows else 0,
              "completed_accuracy": correct / completed if completed else 0,
              "unreviewed": sum(row["status"] == "needs_review" for row in records),
              "passed_90_percent": bool(completed == len(rows) and rows and correct / len(rows) >= .9),
              "full_112_acceptance": bool(completed == len(rows) == corpus_size == 112 and correct >= 101),
              "note": "Unparseable answers count as unverified, never automatically correct. Static route scores are separate.",
              "records": records}
    (output_dir / "answer_eval.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("E:/挑战杯实验/problems_new.jsonl"))
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        payload = json.loads(sys.stdin.read())
        print(json.dumps(symbolic_child(**payload)))
        return
    if args.output_dir is None:
        parser.error("--output-dir is required")
    report = evaluate(args.input, args.output_dir)
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
