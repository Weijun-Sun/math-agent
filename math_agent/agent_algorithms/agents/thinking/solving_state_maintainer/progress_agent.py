"""ProgressAgent records the active mathematical progress layer."""

from __future__ import annotations

import re
from typing import Any

from ._shared import call_agent, tag_text
from .payload import progress_payload


PROGRESS_PROMPT = """你是多轮数学求解系统中的 ProgressAgent。

你只负责维护 solving_state 的两个字段：
- working_results
- candidate_answer

你不负责求解新步骤，不制定策略，不派发 next_action，不修改 verified_results。

字段语义：
1. working_results
   当前仍有价值、但尚未被系统级验证的数学进展。它是 active list，不是日志。
   只写 statement；不要写 id、source_round、status、confidence、evidence。
   如果旧 working result 已被最新推理明确推翻，就不要再输出它。

2. candidate_answer
   只有 LATEST_REASONING 明确写出了原题候选最终答案时才填写。
   不能根据覆盖检查、直觉或中间量自行补算。没有则写 NONE。

输入：
- PROBLEM：原题，只用于核对目标和变量范围。
- PREVIOUS_SOLVING_STATE：上一轮 canonical solving_state。
- LATEST_REASONING：本轮 Reasoner 原文，是提取进展的唯一数学来源。
- GENERATION_REPORT：生成质量报告；不可用输出不能当成进展。

输出要求：
只输出一个 <progress_update> XML 块，不输出 JSON、Markdown 或解释。
只能包含 working_results、candidate_answer 两类字段。

<progress_update>
<working_results>
<statement>...</statement>
</working_results>
<candidate_answer>...</candidate_answer>
</progress_update>
""".strip()


def run_progress(
    checkpoint: dict[str, Any],
    packet: dict[str, Any],
    *,
    client: Any | None,
    live: bool,
    max_tokens: int,
    temperature: float,
    thinking_mode: bool = True,
) -> dict[str, Any]:
    gold = checkpoint.get("gold", {})
    working_xml: list[str] = []
    working_items = gold.get("working_results", [])
    if not isinstance(working_items, list):
        working_items = []
    for item in working_items:
        if not isinstance(item, dict):
            continue
        statement = item.get("statement", "") or "NONE"
        working_xml.append(
            "<working_results>"
            f"<statement>{statement}</statement>"
            "</working_results>"
        )
    if not working_xml:
        working_xml.append(
            "<working_results><statement>NONE</statement></working_results>"
        )
    dry = f"""<progress_update>
{"".join(working_xml)}
<candidate_answer>{gold.get("candidate_answer", "") or "NONE"}</candidate_answer>
</progress_update>"""
    result = call_agent(
        client,
        system_prompt=PROGRESS_PROMPT,
        user_prompt=progress_payload(packet),
        live=live,
        max_tokens=max_tokens,
        temperature=temperature,
        thinking_mode=thinking_mode,
        request_label=f"progress_{checkpoint['case_id']}",
        dry_output=dry,
    )
    parsed = parse_progress(result["raw_output"])
    return {
        **result,
        "parsed_delta": parsed,
        "parse_error": "" if parsed else "progress_xml_parse_error",
    }


def parse_progress(raw: str) -> dict[str, Any]:
    body = tag_text(raw, "progress_update")
    if not body:
        return {}
    return {
        "working_results": _parse_result_blocks(raw, "working_results"),
        "candidate_answer": tag_text(body, "candidate_answer"),
    }


def _parse_result_blocks(raw: str, container: str) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for match in re.finditer(
        rf"<{container}\b[^>]*>(.*?)</{container}>",
        raw or "",
        re.I | re.S,
    ):
        statement = tag_text(match.group(1), "statement")
        if statement:
            results.append({"statement": statement})
    return results


class ProgressAgent:
    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def run(
        self,
        checkpoint: dict[str, Any],
        packet: dict[str, Any],
        *,
        live: bool,
        max_tokens: int,
        temperature: float,
        thinking_mode: bool = True,
    ) -> dict[str, Any]:
        return run_progress(
            checkpoint,
            packet,
            client=self.client,
            live=live,
            max_tokens=max_tokens,
            temperature=temperature,
            thinking_mode=thinking_mode,
        )


__all__ = ["PROGRESS_PROMPT", "ProgressAgent", "parse_progress", "run_progress"]
