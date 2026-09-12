"基础的工具箱，调模型、XML 取值、状态字段读取"



from __future__ import annotations

import time
from typing import Any, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


def clean_text(value: Any) -> str:
    text = str(value or "").strip()
    return "" if text.upper() in {"NONE", "NULL", "N/A"} else text


"将<>xml</>标签包裹的文本提取出来，去掉前后空白"
def tag_text(raw: str, tag: str, *, none_as_empty: bool = True) -> str:
    import re

    escaped_tag = re.escape(str(tag))
    match = re.search(
        rf"<{escaped_tag}\s*>(.*?)</{escaped_tag}\s*>",
        str(raw or ""),
        re.I | re.S,
    )
    if not match:
        return ""
    text = str(match.group(1) or "").strip()
    return clean_text(text) if none_as_empty else text


def call_agent(
    client: Any | None,
    *,
    system_prompt: str,
    user_prompt: str,
    live: bool,
    max_tokens: int,
    temperature: float,
    thinking_mode: bool,
    request_label: str,
    dry_output: str,
) -> dict[str, Any]:
    started = time.perf_counter()
    if not live:
        return {
            "raw_output": dry_output,
            "finish_reason": "dry_run",
            "was_truncated": False,
            "elapsed_seconds": round(time.perf_counter() - started, 4),
            "input_tokens": token_count(system_prompt) + token_count(user_prompt),
            "output_tokens": token_count(dry_output),
            "parse_error": "",
        }
    if client is None:
        raise RuntimeError("live mode requires an Intern client")
    response = normalize_model_response(
        client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=float(temperature),
            max_tokens=max(128, int(max_tokens)),
            thinking_mode=bool(thinking_mode),
            request_label=request_label,
        )
    )
    raw = str(response.content or "")
    return {
        "raw_output": raw,
        "finish_reason": str(response.finish_reason or "stop"),
        "was_truncated": bool(response.was_truncated),
        "elapsed_seconds": round(time.perf_counter() - started, 3),
        "input_tokens": int(
            response.usage.get("prompt_tokens", 0)
            or token_count(system_prompt) + token_count(user_prompt)
        ),
        "output_tokens": int(response.usage.get("completion_tokens", 0) or token_count(raw)),
        "parse_error": "",
    }


def token_count(text: str) -> int:
    return len(str(text or "").split())


def select_avoid_restart(strategy_history: Any, limit: int = 2) -> list[str]:
    if not isinstance(strategy_history, list):
        return []
    exhausted = [
        str(item.get("failure_reason") or item.get("statement") or "").strip()
        for item in strategy_history
        if isinstance(item, Mapping)
        and str(item.get("failure_reason") or item.get("statement") or "").strip()
    ]
    return [item for item in exhausted if item][-limit:]


def current_strategy(solving_state: Mapping[str, Any]) -> Mapping[str, Any]:
    strategy = solving_state.get("strategy")
    return strategy if isinstance(strategy, Mapping) else {}


def next_action(solving_state: Mapping[str, Any], fallback: str = "") -> Mapping[str, Any]:
    del fallback
    action = solving_state.get("next_action")
    if isinstance(action, Mapping):
        return {
            "statement": str(action.get("statement") or "").strip(),
            "done_when": str(action.get("done_when") or "").strip(),
            "why": str(action.get("why") or "").strip(),
        }
    return {}
