#!/usr/bin/env python3
"""Score one solver batch and derive timing/macro-control telemetry."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
from typing import Any, Iterable


def normalize_answer(value: Any) -> str:
    """Conservatively normalize wrappers without claiming symbolic equality."""

    text = str(value or "").strip()
    boxed = _last_boxed_content(text)
    if boxed:
        text = boxed
    changed = True
    while changed:
        changed = False
        for left, right in (("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
            if text.startswith(left) and text.endswith(right):
                text = text[len(left) : len(text) - len(right)].strip()
                changed = True
    text = text.replace(r"\dfrac", r"\frac").replace(r"\tfrac", r"\frac")
    text = text.replace(r"\left", "").replace(r"\right", "")
    text = re.sub(r"\\text\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\operatorname\{([^{}]*)\}", r"\1", text)
    text = text.replace("，", ",").replace("；", ";")
    text = re.sub(r"[\s$]", "", text)
    text = text.strip(".;。")
    return text.casefold()


def score_batch(
    output_dir: Path,
    answer_path: Path,
    *,
    reasoning_budget_seconds: float = 960.0,
) -> dict[str, Any]:
    answers = {
        int(item["idx"]): str(item.get("answer") or "")
        for item in _read_jsonl(answer_path)
    }
    records = []
    for path in output_dir.glob("*.json"):
        if not path.stem.isdigit():
            continue
        records.append(json.loads(path.read_text(encoding="utf-8")))
    records.sort(key=lambda item: int(item.get("idx", -1)))

    items: list[dict[str, Any]] = []
    durations: list[float] = []
    route_ratios: list[float] = []
    overthink_ratios: list[float] = []
    for record in records:
        idx = int(record.get("idx", -1))
        observed = str(record.get("final_response") or "")
        expected = answers.get(idx, "")
        strict = observed.strip() == expected.strip()
        normalized = bool(expected) and normalize_answer(observed) == normalize_answer(expected)
        duration = _safe_float(record.get("elapsed_seconds"))
        if duration is not None:
            durations.append(duration)
        events = _read_events(output_dir / f"{idx}.events.jsonl")
        event_metrics = _event_metrics(events, reasoning_budget_seconds)
        if event_metrics["route_ratio"] is not None:
            route_ratios.append(event_metrics["route_ratio"])
        if event_metrics["overthink_ratio"] is not None:
            overthink_ratios.append(event_metrics["overthink_ratio"])
        items.append(
            {
                "idx": idx,
                "status": str(record.get("status") or ""),
                "observed": observed,
                "expected": expected,
                "strict_correct": strict,
                "normalized_correct": normalized,
                "elapsed_seconds": duration,
                **event_metrics,
            }
        )

    total = len(items)
    completed = sum(item["status"] in {"success", "submitted"} for item in items)
    timeouts = sum(bool(item["timed_out"]) for item in items)
    strict_count = sum(bool(item["strict_correct"]) for item in items)
    normalized_count = sum(bool(item["normalized_correct"]) for item in items)
    return {
        "output_dir": str(output_dir),
        "answer_file": str(answer_path),
        "total": total,
        "completed": completed,
        "completion_rate": _ratio(completed, total),
        "strict_correct": strict_count,
        "strict_accuracy": _ratio(strict_count, total),
        "normalized_correct": normalized_count,
        "normalized_accuracy": _ratio(normalized_count, total),
        "timeout_count": timeouts,
        "timeout_rate": _ratio(timeouts, total),
        "timing_seconds": {
            "t50": _quantile(durations, 0.50),
            "t90": _quantile(durations, 0.90),
            "t95": _quantile(durations, 0.95),
            "max": max(durations) if durations else None,
        },
        "macro_metrics": {
            "route_observed": len(route_ratios),
            "median_route_ratio": _quantile(route_ratios, 0.50),
            "route_ratio_le_0_35": _ratio(
                sum(value <= 0.35 for value in route_ratios), len(route_ratios)
            ),
            "overthink_observed": len(overthink_ratios),
            "median_overthink_ratio": _quantile(overthink_ratios, 0.50),
            "overthink_ratio_le_0_10": _ratio(
                sum(value <= 0.10 for value in overthink_ratios), len(overthink_ratios)
            ),
        },
        "items": items,
        "note": (
            "normalized_accuracy removes formatting wrappers only; mathematical equivalence "
            "and disputed reference answers still require blind semantic review"
        ),
    }


def _event_metrics(events: list[dict[str, Any]], budget: float) -> dict[str, Any]:
    if not events:
        return {
            "route_ratio": None,
            "overthink_ratio": None,
            "timed_out": False,
            "macro_stalled_count": 0,
            "complexity_growth_count": 0,
        }
    start = _first_timestamp(events, {"solve_started", "item_started", "problem_received"})
    submit = _first_timestamp(events, {"answer_finalized", "solve_finished", "item_finished"}, last=True)
    route = None
    sufficient = None
    stalled = 0
    growing = 0
    timed_out = False
    for event in events:
        event_type = str(event.get("event_type") or "")
        content = event.get("content", {})
        if not isinstance(content, dict):
            content = {}
        timestamp = _safe_float(event.get("timestamp"))
        if event_type == "macro_control_updated":
            representation = str(content.get("representation") or "").strip()
            if route is None and representation and representation.upper() != "NONE":
                route = timestamp
            stalled += str(content.get("progress") or "") == "stalled"
            growing += str(content.get("complexity") or "") == "growing"
            if sufficient is None and str(content.get("sufficiency") or "") == "ready":
                sufficient = timestamp
        if (
            event_type == "coverage_check_completed"
            and str(content.get("coverage_status") or "") == "sufficient"
            and sufficient is None
        ):
            sufficient = timestamp
        if "timeout" in event_type or event_type.startswith("deadline_reached"):
            timed_out = True

    route_ratio = None
    if start is not None and route is not None and budget > 0:
        route_ratio = max(0.0, (route - start) / budget)
    overthink_ratio = None
    if start is not None and sufficient is not None and submit is not None and submit > start:
        overthink_ratio = max(0.0, (submit - sufficient) / (submit - start))
    return {
        "route_ratio": _rounded(route_ratio),
        "overthink_ratio": _rounded(overthink_ratio),
        "timed_out": timed_out,
        "macro_stalled_count": stalled,
        "complexity_growth_count": growing,
    }


def _read_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def _read_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return list(_read_jsonl(path))


def _first_timestamp(
    events: list[dict[str, Any]],
    names: set[str],
    *,
    last: bool = False,
) -> float | None:
    values = [
        timestamp
        for event in events
        if str(event.get("event_type") or "") in names
        if (timestamp := _safe_float(event.get("timestamp"))) is not None
    ]
    if not values:
        return None
    return max(values) if last else min(values)


def _last_boxed_content(text: str) -> str:
    starts = list(re.finditer(r"\\boxed\s*\{", str(text or ""), re.I))
    if not starts:
        return ""
    start = starts[-1].end()
    depth = 1
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start:index].strip()
    return ""


def _safe_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _quantile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return _rounded(ordered[lower])
    weight = position - lower
    return _rounded(ordered[lower] * (1 - weight) + ordered[upper] * weight)


def _ratio(numerator: int, denominator: int) -> float | None:
    return _rounded(numerator / denominator) if denominator else None


def _rounded(value: float | None) -> float | None:
    return round(value, 6) if value is not None else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--reasoning-budget-seconds", type=float, default=960.0)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = score_batch(
        args.output_dir,
        args.answers,
        reasoning_budget_seconds=args.reasoning_budget_seconds,
    )
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
