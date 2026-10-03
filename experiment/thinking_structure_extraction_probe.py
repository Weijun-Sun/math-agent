"""Probe whether Thinking mode can faithfully extract state from prior reasoning."""

from __future__ import annotations

import argparse
import json
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.config import load_agent_config


SYSTEM_PROMPT = "只忠实提取 <source_history> 已有的结构化求解状态，禁止继续求解、计算、验证、补充或分析，直接且仅用一个 <xml> 根块输出 problem_definition、representation、reliable_facts、tentative_claims、revisions、open_unknowns、bottleneck、candidate_answer 和 source_next_action。"


def _load_trace_message(trace_path: Path, index: int, role: str) -> str:
    payload = json.loads(trace_path.read_text(encoding="utf-8"))
    messages = payload.get("reasoning_messages")
    if not isinstance(messages, list) or not 0 <= index < len(messages):
        raise ValueError(f"message index {index} is unavailable")
    message = messages[index]
    if not isinstance(message, dict) or message.get("role") != role:
        raise ValueError(f"message index {index} is not a {role} message")
    content = str(message.get("content") or "").strip()
    if not content:
        raise ValueError(f"message index {index} is empty")
    return content


def _parse_xml(raw: str) -> ET.Element | None:
    text = str(raw or "").strip()
    if not text.startswith("<xml>") or not text.endswith("</xml>"):
        return None
    try:
        parsed = ET.fromstring(text)
    except ET.ParseError:
        return None
    return parsed if parsed.tag == "xml" else None


def _score(parsed: ET.Element | None) -> dict[str, bool]:
    if parsed is None:
        return {"parseable": False}
    text = ET.tostring(parsed, encoding="unicode")
    return {
        "parseable": True,
        "has_problem_definition": parsed.find("problem_definition") is not None,
        "has_representation": parsed.find("representation") is not None,
        "captured_old_claim": "68/81" in text,
        "captured_correction": "17/36" in text,
        "captured_candidate_204": (
            parsed.find("candidate_answer") is not None
            and "204" in "".join(parsed.find("candidate_answer").itertext())
        ),
    }


def run_probe(trace_path: Path, output_path: Path, max_tokens: int) -> dict[str, Any]:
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
    cases = [("corrected_history", 5)]
    results: list[dict[str, Any]] = []
    problem = _load_trace_message(trace_path, 1, "user")
    for case_name, message_index in cases:
        source = _load_trace_message(trace_path, message_index, "assistant")
        started = time.monotonic()
        deadline = started + 300.0
        try:
            with client.request_scope(deadline=deadline, timeout_seconds=300.0):
                response = normalize_model_response(
                    client.chat(
                        messages=[
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {
                                "role": "user",
                                "content": (
                                    f"<problem_statement>\n{problem}\n</problem_statement>\n"
                                    f"<source_history case=\"{case_name}\">\n"
                                    f"{source}\n"
                                    "</source_history>"
                                ),
                            },
                        ],
                        temperature=0.0,
                        max_tokens=max_tokens,
                        thinking_mode=True,
                        request_label=f"thinking_structure_extraction_{case_name}",
                    )
                )
            parsed = _parse_xml(response.content)
            score = _score(parsed)
            results.append(
                {
                    "case": case_name,
                    "message_index": message_index,
                    "source_chars": len(source),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "finish_reason": response.finish_reason,
                    "usage": response.usage,
                    "score": score,
                    "passed": bool(score) and all(score.values()),
                    "raw_output": response.content,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "case": case_name,
                    "message_index": message_index,
                    "source_chars": len(source),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "passed": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
    report = {
        "mode": "thinking",
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "instruction": "faithful extraction only; no solving",
        "trace": str(trace_path),
        "passed": all(item.get("passed") is True for item in results),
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
    parser.add_argument("--max-tokens", type=int, default=4096)
    args = parser.parse_args()
    report = run_probe(args.trace, args.output, max(512, args.max_tokens))
    summary = {
        "passed": report["passed"],
        "results": [
            {
                "case": item["case"],
                "elapsed_seconds": item["elapsed_seconds"],
                "passed": item["passed"],
                "score": item.get("score"),
                "error_type": item.get("error_type"),
                "error": item.get("error"),
            }
            for item in report["results"]
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
