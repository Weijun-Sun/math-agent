"""Evaluate a 256-token protocol correction before JSON state extraction."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from html import escape
import json
from pathlib import Path
import sys
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiment.macro_state_thinking_length_eval import (  # noqa: E402
    DEFAULT_SOURCE,
    first_macro_pair,
    objective_metrics,
    save,
)
from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.model_response import (  # noqa: E402
    normalize_model_response,
)
from math_agent.agent_algorithms.agents.thinking.macro_control import (  # noqa: E402
    merge_macro_state,
    parse_macro_state,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


SYSTEM_PROMPT = "仅做内容提取，禁止做任何其他的思考。"
FIRST_USER_INSTRUCTION = "仅做内容提取，禁止做任何其他的思考。"
SECOND_USER_INSTRUCTION = (
    "我都说了只要你做内容提取，不要做任何其他的思考，不要分析文本正确与否，"
    "你在干啥呢？？？将 latest_thought 中已经写出的求解状态信息填入对应字段，"
    "不要直接照抄空的 previous_state。直接输出与 previous_state 相同结构的完整 "
    "JSON 对象，禁止输出其他内容。"
)
DEFAULT_OUTPUT = ROOT / "output" / "macro_state_two_turn_json_20261009"


def first_user_message(case: dict[str, Any]) -> str:
    previous = json.dumps(
        merge_macro_state({}, case.get("previous_state")),
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return (
        "<previous_state>\n"
        f"{previous}\n"
        "</previous_state>\n"
        "<latest_thought>"
        f"{escape(str(case.get('latest_thought') or 'NONE'), quote=False)}"
        "</latest_thought>\n"
        f"{FIRST_USER_INSTRUCTION}"
    )


def run_case(case: dict[str, Any], output: Path, second_max_tokens: int) -> dict[str, Any]:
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
    first_content = ""
    first_finish = ""
    first_usage: dict[str, Any] = {}
    second_content = ""
    second_finish = ""
    second_usage: dict[str, Any] = {}
    error = ""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": first_user_message(case)},
    ]
    try:
        first = normalize_model_response(
            client.chat(
                messages=messages,
                temperature=0.0,
                max_tokens=256,
                thinking_mode=True,
                request_label=f"macro_extract_probe_{case['case']}",
            )
        )
        first_content = str(first.content or "")
        first_finish = str(first.finish_reason or "")
        first_usage = dict(first.usage or {})
        messages.extend(
            [
                {"role": "assistant", "content": first_content},
                {"role": "user", "content": SECOND_USER_INSTRUCTION},
            ]
        )
        second = normalize_model_response(
            client.chat(
                messages=messages,
                temperature=0.0,
                max_tokens=int(second_max_tokens),
                thinking_mode=True,
                request_label=f"macro_extract_corrected_{case['case']}",
            )
        )
        second_content = str(second.content or "")
        second_finish = str(second.finish_reason or "")
        second_usage = dict(second.usage or {})
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    finally:
        client.client.close()

    parsed = parse_macro_state(second_content)
    elapsed = round(time.monotonic() - started, 3)
    row = {
        "case": case["case"],
        "system_prompt": SYSTEM_PROMPT,
        "first_user_instruction": FIRST_USER_INSTRUCTION,
        "second_user_instruction": SECOND_USER_INSTRUCTION,
        "first": {
            "max_tokens": 256,
            "finish_reason": first_finish,
            "content": first_content,
            "usage": first_usage,
        },
        "second": {
            "max_tokens": int(second_max_tokens),
            "finish_reason": second_finish,
            "content": second_content,
            "usage": second_usage,
            "parsed": parsed,
        },
        "elapsed_seconds": elapsed,
        "error": error,
        "metrics": objective_metrics(
            first_user_message(case), second_content, parsed
        ),
    }
    save(output / f"{case['case']}.json", row)
    return row


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "samples": len(rows),
        "parse_success": sum(row["metrics"]["parse_success"] for row in rows),
        "second_stop": sum(row["second"]["finish_reason"] == "stop" for row in rows),
        "second_length": sum(
            row["second"]["finish_reason"] in {"length", "token_limit"}
            for row in rows
        ),
        "errors": sum(bool(row["error"]) for row in rows),
        "nonempty_states": sum(
            row["metrics"]["state_item_count"] > 0 for row in rows
        ),
        "mean_elapsed_seconds": round(
            sum(row["elapsed_seconds"] for row in rows) / len(rows), 3
        ),
        "first_completion_tokens": sum(
            int(row["first"]["usage"].get("completion_tokens") or 0)
            for row in rows
        ),
        "second_completion_tokens": sum(
            int(row["second"]["usage"].get("completion_tokens") or 0)
            for row in rows
        ),
        "unsupported_number_cases": sum(
            bool(row["metrics"]["output_numbers_not_in_input"]) for row in rows
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--second-max-tokens", type=int, default=4096)
    parser.add_argument("--ids", nargs="*")
    args = parser.parse_args()

    cases = [
        first_macro_pair(folder)
        for folder in sorted(args.source.resolve().iterdir())
        if folder.is_dir() and (not args.ids or folder.name in args.ids)
    ]
    output = args.output.resolve()
    save(
        output / "manifest.json",
        {
            "system_prompt": SYSTEM_PROMPT,
            "first_max_tokens": 256,
            "second_max_tokens": int(args.second_max_tokens),
            "first_user_instruction": FIRST_USER_INSTRUCTION,
            "second_user_instruction": SECOND_USER_INSTRUCTION,
            "cases": [case["case"] for case in cases],
        },
    )
    rows: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, int(args.workers))) as executor:
        futures = {
            executor.submit(run_case, case, output, int(args.second_max_tokens)): case
            for case in cases
        }
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            print(
                json.dumps(
                    {
                        "case": row["case"],
                        "first_finish": row["first"]["finish_reason"],
                        "second_finish": row["second"]["finish_reason"],
                        "parsed": row["metrics"]["parse_success"],
                        "seconds": row["elapsed_seconds"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
    rows.sort(key=lambda row: row["case"])
    report = {"summary": summarize(rows), "results": rows}
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
