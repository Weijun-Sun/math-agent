"""Replay real truncated Reasoner prefixes through strict Thinking extraction."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.model_response import (  # noqa: E402
    normalize_model_response,
)
from math_agent.agent_algorithms.agents.thinking.macro_control import (  # noqa: E402
    MACRO_CONTROLLER_SYSTEM_PROMPT,
    _macro_input_payload,
    parse_macro_state,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


DEFAULT_SOURCE = (
    ROOT / "output" / "initial_modeling_full_workflow_ablation_20261009"
    / "modeling_first"
)
DEFAULT_OUTPUT = ROOT / "output" / "macro_state_thinking_length_eval_20261009"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def save(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def parse_saved_xml_state(raw: str) -> dict[str, Any] | None:
    """Read legacy XML artifacts used only as this experiment's baseline."""

    try:
        root = ElementTree.fromstring(str(raw or "").strip())
    except ElementTree.ParseError:
        return None
    fields = (
        "working_conclusions",
        "candidate_answer",
        "failed_routes",
        "unfinished",
        "core_bottleneck",
        "candidate_strategies",
    )
    if root.tag != "macro_state" or any(root.find(field) is None for field in fields):
        return None
    value: dict[str, Any] = {}
    for field in (
        "working_conclusions",
        "failed_routes",
        "unfinished",
        "candidate_strategies",
    ):
        parent = root.find(field)
        value[field] = [
            " ".join("".join(item.itertext()).split())
            for item in list(parent or [])
            if item.tag == "item"
            and " ".join("".join(item.itertext()).split()).upper() != "NONE"
        ]
    for field in ("candidate_answer", "core_bottleneck"):
        element = root.find(field)
        text = " ".join("".join(element.itertext()).split()) if element is not None else ""
        value[field] = text or "NONE"
    return value


def first_macro_pair(folder: Path) -> dict[str, Any]:
    requests = load_jsonl(folder / "requests.jsonl")
    responses = load_jsonl(folder / "responses.jsonl")
    request_row = next(
        row
        for row in requests
        if row.get("request", {}).get("request_label") == "macro_controller"
    )
    response_row = next(
        row for row in responses if row.get("number") == request_row.get("number")
    )
    raw_response = response_row.get("response") or {}
    choices = raw_response.get("choices") or []
    content = (
        choices[0].get("message", {}).get("content", "") if choices else ""
    )
    finish_reason = choices[0].get("finish_reason", "") if choices else ""
    old_user_input = request_row["request"]["messages"][1]["content"]
    previous_match = re.search(
        r"<previous_macro_state>\s*(<macro_state>.*?</macro_state>)\s*</previous_macro_state>",
        old_user_input,
        re.S,
    )
    thought_match = re.search(
        r"<truncated_history>(.*?)</truncated_history>", old_user_input, re.S
    )
    if previous_match is None or thought_match is None:
        raise ValueError(f"Cannot recover original macro input for {folder.name}")
    previous_state = parse_saved_xml_state(previous_match.group(1)) or {}
    latest_thought = thought_match.group(1)
    user_input = _macro_input_payload(
        previous_state=previous_state,
        truncated_history=latest_thought,
    )
    return {
        "case": folder.name,
        "source_request_number": request_row.get("number"),
        "user_input": user_input,
        "latest_thought": latest_thought,
        "previous_state": previous_state,
        "baseline": {
            "system_prompt": request_row["request"]["messages"][0]["content"],
            "thinking_mode": request_row["request"].get("thinking_mode"),
            "max_tokens": request_row["request"].get("max_tokens"),
            "finish_reason": finish_reason,
            "usage": raw_response.get("usage") or {},
            "content": content,
            "parsed": parse_saved_xml_state(content),
        },
    }


def text_units(parsed: dict[str, Any] | None) -> list[str]:
    if not parsed:
        return []
    units: list[str] = []
    for field, value in parsed.items():
        if isinstance(value, list):
            units.extend(str(item) for item in value)
        elif str(value).strip().upper() != "NONE":
            units.append(str(value))
    return units


def number_tokens(text: str) -> set[str]:
    return set(re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", str(text or "")))


def objective_metrics(user_input: str, content: str, parsed: dict[str, Any] | None) -> dict[str, Any]:
    output_numbers = number_tokens("\n".join(text_units(parsed)))
    input_numbers = number_tokens(user_input)
    return {
        "parse_success": parsed is not None,
        "content_chars": len(content),
        "state_item_count": len(text_units(parsed)),
        "candidate_answer": (parsed or {}).get("candidate_answer", ""),
        "output_numbers_not_in_input": sorted(output_numbers - input_numbers),
    }


def replay(
    case: dict[str, Any], output: Path, max_tokens: int, thinking_mode: bool
) -> dict[str, Any]:
    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
    )
    started = time.monotonic()
    error = ""
    content = ""
    finish_reason = ""
    usage: dict[str, Any] = {}
    try:
        response = normalize_model_response(
            client.chat(
                messages=[
                    {"role": "system", "content": MACRO_CONTROLLER_SYSTEM_PROMPT},
                    {"role": "user", "content": case["user_input"]},
                ],
                temperature=float(config.macro_controller_temperature),
                max_tokens=int(max_tokens),
                thinking_mode=bool(thinking_mode),
                request_label=f"macro_thinking_eval_{case['case']}",
            )
        )
        content = str(response.content or "")
        finish_reason = str(response.finish_reason or "")
        usage = dict(response.usage or {})
    except Exception as exc:  # noqa: BLE001 - preserve experiment failures.
        error = f"{type(exc).__name__}: {exc}"
    finally:
        client.client.close()
    parsed = parse_macro_state(content)
    result = {
        **case,
        "thinking": {
            "system_prompt": MACRO_CONTROLLER_SYSTEM_PROMPT,
            "thinking_mode": bool(thinking_mode),
            "max_tokens": int(max_tokens),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "finish_reason": finish_reason,
            "usage": usage,
            "error": error,
            "content": content,
            "parsed": parsed,
        },
    }
    result["baseline"]["metrics"] = objective_metrics(
        result["user_input"],
        result["baseline"]["content"],
        result["baseline"]["parsed"],
    )
    result["thinking"]["metrics"] = objective_metrics(
        result["user_input"], content, parsed
    )
    save(output / f"{case['case']}.json", result)
    return result


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    arms: dict[str, Any] = {}
    for name in ("baseline", "thinking"):
        rows = [row[name] for row in results]
        arms[name] = {
            "samples": len(rows),
            "parse_success": sum(row["metrics"]["parse_success"] for row in rows),
            "finish_stop": sum(row.get("finish_reason") == "stop" for row in rows),
            "finish_length": sum(
                row.get("finish_reason") in {"length", "token_limit"} for row in rows
            ),
            "errors": sum(bool(row.get("error")) for row in rows),
            "mean_content_chars": round(
                sum(row["metrics"]["content_chars"] for row in rows) / len(rows), 3
            ),
            "mean_state_items": round(
                sum(row["metrics"]["state_item_count"] for row in rows) / len(rows), 3
            ),
            "mean_elapsed_seconds": (
                round(sum(row["elapsed_seconds"] for row in rows) / len(rows), 3)
                if name == "thinking"
                else None
            ),
            "completion_tokens": sum(
                int(row.get("usage", {}).get("completion_tokens") or 0) for row in rows
            ),
            "unsupported_number_cases": sum(
                bool(row["metrics"]["output_numbers_not_in_input"]) for row in rows
            ),
        }
    return {"samples": len(results), "arms": arms}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--mode", choices=("fast", "thinking"), default="thinking")
    parser.add_argument("--ids", nargs="*")
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve()
    cases = [
        first_macro_pair(folder)
        for folder in sorted(source.iterdir())
        if folder.is_dir() and (not args.ids or folder.name in args.ids)
    ]
    save(
        output / "manifest.json",
        {
            "source": str(source),
            "system_prompt": MACRO_CONTROLLER_SYSTEM_PROMPT,
            "thinking_mode": args.mode == "thinking",
            "max_tokens": int(args.max_tokens),
            "sample_rule": "first real macro-controller call after length per case",
            "cases": [case["case"] for case in cases],
        },
    )
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = {
            executor.submit(
                replay,
                case,
                output,
                int(args.max_tokens),
                args.mode == "thinking",
            ): case
            for case in cases
        }
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(
                json.dumps(
                    {
                        "case": result["case"],
                        "finish": result["thinking"]["finish_reason"],
                        "parse": result["thinking"]["metrics"]["parse_success"],
                        "seconds": result["thinking"]["elapsed_seconds"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
    results.sort(key=lambda item: item["case"])
    report = {"summary": summarize(results), "results": results}
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
