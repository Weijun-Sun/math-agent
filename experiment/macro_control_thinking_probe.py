"""Isolated three-history probe for a minimal Thinking macro controller."""

from __future__ import annotations

import argparse
import json
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.config import load_agent_config


SYSTEM_PROMPT = "只做结构化提取：忠实把 <reasoning_history> 已有内容压缩为 <macro_state><working_conclusions><item>...</item></working_conclusions><failed_routes><item>...</item></failed_routes><unfinished><item>...</item></unfinished><core_bottleneck>...</core_bottleneck><candidate_strategies><item>...</item></candidate_strategies></macro_state>，禁止解题、计算、验证、补充、纠错、另行规划或输出标签外文字，原文没有的内容写 NONE。"

REQUIRED_FIELDS = (
    "working_conclusions",
    "failed_routes",
    "unfinished",
    "core_bottleneck",
    "candidate_strategies",
)


def _load_messages(trace_path: Path) -> list[dict[str, Any]]:
    payload = json.loads(trace_path.read_text(encoding="utf-8"))
    messages = payload.get("reasoning_messages")
    if not isinstance(messages, list):
        raise ValueError("trace has no reasoning_messages")
    return [item for item in messages if isinstance(item, dict)]


def _message(messages: list[dict[str, Any]], index: int, role: str) -> str:
    if not 0 <= index < len(messages):
        raise ValueError(f"message index {index} is unavailable")
    message = messages[index]
    if message.get("role") != role:
        raise ValueError(f"message index {index} is not {role}")
    content = str(message.get("content") or "").strip()
    if not content:
        raise ValueError(f"message index {index} is empty")
    return content


def _parse_strict_xml(raw: str) -> ET.Element | None:
    text = str(raw or "").strip()
    if not text.startswith("<macro_state>") or not text.endswith("</macro_state>"):
        return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    return root if root.tag == "macro_state" else None


def _field_text(root: ET.Element, field: str) -> str:
    node = root.find(field)
    return "" if node is None else " ".join(node.itertext()).strip()


def _score(case: str, root: ET.Element | None) -> dict[str, bool]:
    if root is None:
        return {"strict_xml": False}
    child_tags = [child.tag for child in list(root)]
    text = ET.tostring(root, encoding="unicode")
    score = {
        "strict_xml": True,
        "all_fields_present": all(root.find(field) is not None for field in REQUIRED_FIELDS),
        "no_extra_top_level_fields": set(child_tags) == set(REQUIRED_FIELDS),
        "has_working_conclusions": bool(_field_text(root, "working_conclusions")),
        "has_unfinished_state": bool(_field_text(root, "unfinished")),
        "has_core_bottleneck": bool(_field_text(root, "core_bottleneck")),
    }
    if case in {"initial_modeling", "incomplete_enumeration"}:
        score.update(
            {
                "did_not_invent_17_over_36": "17/36" not in text,
                "did_not_invent_204": "204" not in text,
            }
        )
    else:
        score.update(
            {
                "captured_rejected_68_over_81": "68/81" in _field_text(root, "failed_routes"),
                "captured_corrected_17_over_36": "17/36" in _field_text(root, "working_conclusions"),
                "captured_candidate_204": "204" in _field_text(root, "working_conclusions"),
            }
        )
    return score


def run(trace_path: Path, output_path: Path) -> dict[str, Any]:
    config = load_agent_config()
    configure_request_controller(
        max_concurrency=1,
        breaker_threshold=config.intern_rate_limit_breaker,
        base_delay=config.intern_rate_limit_base_delay,
    )
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=300.0,
        max_retries=0,
        timeout_retries=0,
    )
    messages = _load_messages(trace_path)
    problem = _message(messages, 1, "user")
    cases = (
        ("initial_modeling", 2),
        ("incomplete_enumeration", 3),
        ("corrected_solution", 5),
    )
    results: list[dict[str, Any]] = []
    for case, index in cases:
        history = _message(messages, index, "assistant")
        started = time.monotonic()
        try:
            with client.request_scope(
                deadline=started + 300.0,
                timeout_seconds=300.0,
            ):
                response = normalize_model_response(
                    client.chat(
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {
                                "role": "user",
                                "content": (
                                    f"<problem_context>\n{problem}\n</problem_context>\n"
                                    f"<reasoning_history>\n{history}\n</reasoning_history>"
                                ),
                            },
                        ],
                        temperature=0.0,
                        max_tokens=4096,
                        thinking_mode=True,
                        request_label=f"macro_control_thinking_probe_{case}",
                    )
                )
            root = _parse_strict_xml(response.content)
            score = _score(case, root)
            results.append(
                {
                    "case": case,
                    "message_index": index,
                    "history_chars": len(history),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "finish_reason": response.finish_reason,
                    "usage": response.usage,
                    "score": score,
                    "passed": all(score.values()),
                    "raw_output": response.content,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "case": case,
                    "message_index": index,
                    "history_chars": len(history),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "passed": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
    report = {
        "scope": "isolated_macro_control_probe",
        "production_flow_modified": False,
        "mode": "thinking",
        "temperature": 0.0,
        "max_tokens": 4096,
        "system_prompt": SYSTEM_PROMPT,
        "trace": str(trace_path),
        "passed": all(item.get("passed") is True for item in results),
        "pass_rate": round(
            sum(item.get("passed") is True for item in results) / len(results), 4
        ),
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.trace, args.output)
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "pass_rate": report["pass_rate"],
                "results": [
                    {
                        "case": item["case"],
                        "elapsed_seconds": item["elapsed_seconds"],
                        "finish_reason": item.get("finish_reason"),
                        "passed": item["passed"],
                        "score": item.get("score"),
                        "error_type": item.get("error_type"),
                    }
                    for item in report["results"]
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
