import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.verification.answer_check import answers_match as check_answers


FINAL_ANSWER_PATTERNS = [
    r"FINAL_ANSWER\s*[:锛歖\s*(.+)",
    r"FINAL ANSWER\s*[:锛歖\s*(.+)",
    r"FINAL ANSWER\s+(?:IS|SEEMS TO BE)\s+(.+)",
    r"鏈€缁堢瓟妗圽s*[:锛氫负鏄痌?\s*(.+)",
    r"绛旀\s*[:锛氫负鏄痌?\s*(.+)",
]


def load_jsonl(path: Path) -> List[Dict]:
    items = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            items.append(item)
    return items


def load_output(output_dir: Path, idx: object) -> Optional[Dict]:
    path = output_dir / f"{idx}.json"
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def normalize_text(value: str) -> str:
    value = clean_markup(value)
    value = strip_latex_wrappers(value)
    value = value.replace("\\,", "")
    value = value.replace(",", "")
    value = value.replace("锛?, "")
    value = value.replace("銆?, "")
    value = value.replace(".", "")
    value = re.sub(r"\s+", "", value)
    return value.lower()


def strip_latex_wrappers(value: str) -> str:
    value = clean_markup(value)
    value = re.sub(r"^\$+|\$+$", "", value)
    value = re.sub(r"^\\\(|\\\)$", "", value)
    value = re.sub(r"^\\\[|\\\]$", "", value)
    return value.strip()


def clean_markup(value: str) -> str:
    value = value.strip()
    value = value.strip("`*_ \t")
    value = re.sub(r"\*\*(.*?)\*\*", r"\1", value)
    value = re.sub(r"__(.*?)__", r"\1", value)
    value = value.strip("`*_ \t")
    return value


def latex_frac_to_plain(value: str) -> str:
    def replace(match: re.Match) -> str:
        numerator = match.group(1).strip()
        denominator = match.group(2).strip()
        return f"{numerator}/{denominator}"

    return re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", replace, value)


def parse_number(value: str) -> Optional[Fraction]:
    value = clean_markup(value)
    value = strip_latex_wrappers(value)
    value = latex_frac_to_plain(value)
    value = value.replace(",", "")
    value = value.strip("`*_锛?锛?銆?;锛?锛?锛?")

    if not value:
        return None

    # Keep simple numeric answers only. This avoids treating an entire proof as a number.
    if not re.fullmatch(r"[+\-]?\s*(?:\(?\s*[+\-]?\d+(?:\.\d+)?\s*\)?\s*/\s*\(?\s*[+\-]?\d+(?:\.\d+)?\s*\)?|\d+(?:\.\d+)?)", value):
        return None

    value = value.replace(" ", "").replace("(", "").replace(")", "")
    try:
        if "/" in value:
            numerator, denominator = value.split("/", 1)
            return Fraction(Decimal(numerator)) / Fraction(Decimal(denominator))
        return Fraction(Decimal(value))
    except (InvalidOperation, ZeroDivisionError, ValueError):
        return None


def boxed_contents(text: str) -> Iterable[str]:
    for command in ("boxed", "fbox"):
        pattern = "\\" + command + "{"
        start = 0
        while True:
            pos = text.find(pattern, start)
            if pos == -1:
                break
            content_start = pos + len(pattern)
            depth = 1
            i = content_start
            while i < len(text) and depth:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            if depth == 0:
                yield text[content_start : i - 1]
            start = content_start


def trim_answer_fragment(value: str) -> str:
    value = clean_markup(value)
    value = re.split(r"[\n\r]", value, maxsplit=1)[0]
    numbers = numeric_fragments(value)
    if numbers:
        return normalize_number_text(numbers[-1])
    value = re.split(r"[銆傦紱;]", value, maxsplit=1)[0]
    value = value.strip()
    value = value.strip("`*_锛?锛?銆?;锛?锛?锛?")
    return strip_latex_wrappers(value)


def normalize_number_text(value: str) -> str:
    number = parse_number(value)
    if number is not None:
        return str(number)
    return strip_latex_wrappers(latex_frac_to_plain(clean_markup(value))).strip()


def numeric_fragments(text: str) -> List[str]:
    text = latex_frac_to_plain(strip_latex_wrappers(clean_markup(text)))
    return re.findall(r"[+\-]?\d+(?:\.\d+)?\s*/\s*[+\-]?\d+(?:\.\d+)?|[+\-]?\d+(?:\.\d+)?", text)


def answer_candidates(text: str) -> List[str]:
    candidates: List[str] = []

    for content in boxed_contents(text):
        candidates.append(trim_answer_fragment(content))

    for pattern in FINAL_ANSWER_PATTERNS:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            candidates.append(trim_answer_fragment(match.group(1)))

    non_empty_lines = [line.strip() for line in text.splitlines() if line.strip()]
    if non_empty_lines:
        candidates.append(trim_answer_fragment(non_empty_lines[-1]))

    numbers = numeric_fragments(text)
    if numbers:
        candidates.append(numbers[-1].strip())
        # Useful for long model answers where the final sentence still contains
        # surrounding prose. Structured markers above remain higher priority.
        candidates.extend(reversed(numbers))

    candidates.append(text.strip())

    unique = []
    seen = set()
    for candidate in candidates:
        if not candidate:
            continue
        key = candidate.strip()
        if key not in seen:
            unique.append(key)
            seen.add(key)
    return unique


def answers_match(predicted: str, expected: str) -> Tuple[bool, str, str]:
    expected_candidates = answer_candidates(expected)
    predicted_candidates = answer_candidates(predicted)

    for pred in predicted_candidates:
        for gold in expected_candidates:
            pred_number = parse_number(pred)
            gold_number = parse_number(gold)
            if pred_number is not None and gold_number is not None and pred_number == gold_number:
                return True, pred, "numeric"

            if normalize_text(pred) == normalize_text(gold):
                return True, pred, "text"

    return False, predicted_candidates[0] if predicted_candidates else "", "none"


def evaluate(input_file: Path, output_dir: Path, lenient: bool = False) -> Dict:
    items = load_jsonl(input_file)
    results = []
    counts = {
        "correct": 0,
        "wrong": 0,
        "missing": 0,
        "error": 0,
        "skipped_no_answer": 0,
    }
    by_subject: Dict[str, Dict[str, int]] = {}

    for item in items:
        idx = item["idx"]
        subject = item.get("subject", "unknown")
        subject_counts = by_subject.setdefault(
            subject,
            {
                "correct": 0,
                "wrong": 0,
                "missing": 0,
                "error": 0,
                "skipped_no_answer": 0,
            },
        )
        expected = item.get("answer")
        if expected is None:
            counts["skipped_no_answer"] += 1
            subject_counts["skipped_no_answer"] += 1
            results.append({"idx": idx, "subject": subject, "status": "skipped_no_answer"})
            continue

        output = load_output(output_dir, idx)
        if output is None:
            counts["missing"] += 1
            subject_counts["missing"] += 1
            results.append({"idx": idx, "subject": subject, "status": "missing", "expected": expected})
            continue

        if output.get("status") == "error":
            counts["error"] += 1
            subject_counts["error"] += 1
            results.append(
                {
                    "idx": idx,
                    "subject": subject,
                    "status": "error",
                    "expected": expected,
                    "message": output.get("error", {}).get("message", ""),
                }
            )
            continue

        final_response = output.get("final_response", "")
        check = check_answers(
            final_response,
            expected,
            options=item.get("options") or item.get("metadata", {}).get("options"),
            strict=not lenient,
        )
        status = "correct" if check.gold_match else "wrong"
        counts[status] += 1
        subject_counts[status] += 1
        results.append(
            {
                "idx": idx,
                "subject": subject,
                "status": status,
                "expected": expected,
                "extracted": check.extracted_answer,
                "normalized_prediction": check.normalized_prediction,
                "normalized_gold": check.normalized_gold,
                "method": check.match_type,
                "failure_type": check.failure_type,
            }
        )

    total_with_answer = sum(counts[key] for key in ("correct", "wrong", "missing", "error"))
    accuracy = counts["correct"] / total_with_answer if total_with_answer else 0.0
    subject_summary = {}
    for subject, subject_counts in sorted(by_subject.items()):
        subject_total = sum(subject_counts[key] for key in ("correct", "wrong", "missing", "error"))
        subject_summary[subject] = {
            **subject_counts,
            "total_with_answer": subject_total,
            "accuracy": subject_counts["correct"] / subject_total if subject_total else 0.0,
        }
    return {
        "input_file": str(input_file),
        "output_dir": str(output_dir),
        "counts": counts,
        "total_with_answer": total_with_answer,
        "accuracy": accuracy,
        "by_subject": subject_summary,
        "results": results,
    }


def print_report(report: Dict, show_correct: bool, lenient: bool = False) -> None:
    counts = report["counts"]
    mode_str = "lenient" if lenient else "strict"
    print(f"Input: {report['input_file']}")
    print(f"Outputs: {report['output_dir']}")
    print(f"Mode: {mode_str}")
    print(
        "Summary: "
        f"correct={counts['correct']}, wrong={counts['wrong']}, "
        f"missing={counts['missing']}, error={counts['error']}, "
        f"skipped_no_answer={counts['skipped_no_answer']}"
    )
    print(f"Accuracy: {report['accuracy']:.2%} ({counts['correct']}/{report['total_with_answer']})")
    if report.get("by_subject"):
        print("By subject:")
        for subject, subject_counts in report["by_subject"].items():
            subject_total = sum(subject_counts[key] for key in ("correct", "wrong", "missing", "error"))
            print(
                f"  {subject}: {subject_counts['accuracy']:.2%} "
                f"({subject_counts['correct']}/{subject_total}), "
                f"wrong={subject_counts['wrong']}, missing={subject_counts['missing']}, error={subject_counts['error']}"
            )

    for result in report["results"]:
        if result["status"] == "correct" and not show_correct:
            continue
        idx = result["idx"]
        status = result["status"]
        subject = result.get("subject", "unknown")
        if status == "correct":
            print(
                f"[{status}] idx={idx} subject={subject} expected={result['expected']!r} "
                f"extracted={result['extracted']!r} method={result['method']}"
            )
        elif status == "wrong":
            print(
                f"[{status}] idx={idx} subject={subject} expected={result['expected']!r} "
                f"extracted={result['extracted']!r} failure={result.get('failure_type', '')}"
            )
        elif status == "error":
            print(f"[{status}] idx={idx} subject={subject} expected={result['expected']!r} message={result['message']}")
        elif status == "missing":
            print(f"[{status}] idx={idx} subject={subject} expected={result['expected']!r}")
        else:
            print(f"[{status}] idx={idx} subject={subject}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate local sample outputs against JSONL answers.")
    parser.add_argument("--input_file", default="sample_data/dev.jsonl", help="Path to input JSONL with answer fields.")
    parser.add_argument("--output_dir", default="sample_outputs", help="Directory containing per-problem output JSON files.")
    parser.add_argument("--show_correct", action="store_true", help="Print correct rows as well as failures.")
    parser.add_argument("--json", action="store_true", help="Print the full report as JSON.")
    parser.add_argument("--lenient", action="store_true", help="Enable lenient mode for more permissive answer matching.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = evaluate(Path(args.input_file), Path(args.output_dir), lenient=args.lenient)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report, show_correct=args.show_correct, lenient=args.lenient)


if __name__ == "__main__":
    main()

