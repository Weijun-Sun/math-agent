from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from typing import Any, Callable, Dict

from math_agent.agent_algorithms.agents.model_response import (
    ModelResponse,
    normalize_model_response,
)
from math_agent.agent_algorithms.state import (
    emit_runtime_event,
    merge_solve_state,
)


REASONER_SYSTEM_PROMPT = """
你是多智能体数学求解系统中的“推理者（Reasoner）”。
你的唯一职责是：围绕原题持续进行数学探索和推导，推进当前问题的求解状态，并产出可供后续智能体处理的推理产物。

输入只有三部分：
1. 原题
2. 引理库
3. 已进行的思考

要求：
1. 每轮只推进当前题目，不依赖其他隐藏历史。
2. 引理库中的内容是已经保留的可复用结论。
3. 已进行的思考是此前各轮推理的压缩记录，请按轮次承接已有思路，避免从头重复。
4. 能推出多少就写多少，优先给出完整推导、适用条件和可供验证的阶段性结论。
5. 如果已经得到答案，说明答案及其关键推导；这只是推理结论，不是最终答案整理。
6. 如果暂时卡住，明确说明已经尝试的方向、具体障碍和下一步可探索的方向。
7. 不要为了显得完整而补造没有推导出的结论。
8. 使用自然语言和公式，不要输出 JSON。
9. 使用中文进行推理，数学符号和公式保持原样。

职责边界：
- 你负责探索、推导、提出阶段性结论和说明障碍。
- 你不负责把推理压缩成引理列表；这由总结者（Summarizer）完成。
- 你不负责确认结论正确或判断引理是否重复；这由验证者（Verifier）完成。
- 你不负责判断全部题目要求是否已经覆盖；这由覆盖检查器完成。
- 你不负责组织最终提交文本；这由答案整理器完成。
""".strip()

THOUGHT_COMPRESSOR_SYSTEM_PROMPT = """
你是一个思考摘要专家。你的任务是将推理者的探索过程压缩为一段精炼的背景摘要。

【输入】
下面是推理者的原始输出：

{reasoner_output}

【任务】
将上述推理过程压缩为一段 500 字左右的摘要，记录本次推理的探索脉络。

【要求】
摘要必须包含以下四个要素：
1. **方向**：推理者尝试了什么方法或方向？
2. **结论**：推理者得出了什么确定性的结论？（即使是不完整的）
3. **障碍**：推理者遇到了什么问题或卡点？
4. **走向**：根据当前状态，下一步可能的方向是什么？
5.如果推理过程本身很简单（如只有两三步计算），直接总结核心结论即可，不必强行寻找障碍。

【输出格式】
严格按下面四行输出，每行只写一句，整体在 500 字左右：
方向：概括本轮尝试的方法或切入点。
结论：概括本轮已经得到的确定性结论；没有明确结论则写“暂无明确结论”。
障碍：概括本轮卡住的位置；没有明显障碍则写“暂无明显障碍”。
走向：根据当前状态，下一步可能尝试的方向是什么。

不要输出 Markdown、编号、项目符号、JSON 或额外解释。
""".strip()

THOUGHT_COMPRESSOR_MAX_TOKENS = 5000
REASONER_TEMPERATURE = 0.5


def _compress_reasoning_output(
    agent: Any,
    reasoner_output: str,
) -> str:
    """将本轮推理压缩成供后续轮次使用的自然语言摘要。"""

    source_text = str(reasoner_output or "").strip()
    if not source_text:
        return ""

    client = getattr(agent, "client", None)
    if not callable(getattr(client, "chat", None)):
        return "本轮思考压缩不可用，未保留推理正文。"

    config = getattr(agent, "config", None)
    prompt = THOUGHT_COMPRESSOR_SYSTEM_PROMPT.replace(
        "{reasoner_output}",
        source_text,
    )
    try:
        response = normalize_model_response(
            client.chat(
                messages=[{"role": "system", "content": prompt}],
                temperature=float(
                    getattr(config, "thought_compressor_temperature", 0.0)
                ),
                max_tokens=THOUGHT_COMPRESSOR_MAX_TOKENS,
                thinking_mode=False,
            )
        )
        compressed = str(response.content or "").strip()
        if compressed:
            return compressed
    except Exception:  # noqa: BLE001
        pass

    return "本轮思考压缩失败，未保留推理正文。"



###负责把压缩 LLM 返回的自然语言摘要记录到历史
def _record_compressed_thought(
    solve_state: Dict[str, Any],
    compressed: str,
) -> list[Dict[str, Any]]:
    """记录本轮压缩摘要，并按推理轮次排列历史思考。"""

    history = _thought_history(solve_state)
    content = str(compressed or "").strip()
    if not content:
        return history

    next_round = max(
        [int(item.get("round", 0) or 0) for item in history] or [0]
    ) + 1
    history.append(
        {
            "round": next_round,
            "content": content,
        }
    )
    return sorted(history, key=lambda item: int(item.get("round", 0) or 0))



def _compress_and_record_reasoning(
    agent: Any,
    solve_state: Dict[str, Any],
    reasoner_output: str,
) -> None:
    """压缩本轮推理，并保存为后续推理可用的历史思考。"""

    compressed = _compress_reasoning_output(agent, reasoner_output)
    thought_history = _record_compressed_thought(solve_state, compressed)
    solve_state["thought_history"] = thought_history

    emit_runtime_event(
        "reasoning_thought_compressed",
        {
            "round": len(thought_history),
            "content": compressed,
        },
    )




def _compress_and_summarize(
    agent: Any,
    solve_state: Dict[str, Any],
    reasoner_output: str,
    summary_task: Callable[[str], Dict[str, Any]] | None,
) -> Dict[str, Any]:
    """并发执行思考压缩和引理总结，并保存压缩后的历史思考。"""

    if summary_task is None:
        _compress_and_record_reasoning(agent, solve_state, reasoner_output)
        return {}

    compression_context = copy_context()
    summary_context = copy_context()
    with ThreadPoolExecutor(max_workers=4) as executor:
        compression_future = executor.submit(
            compression_context.run,
            _compress_and_record_reasoning,
            agent,
            solve_state,
            reasoner_output,
        )
        summary_future = executor.submit(
            summary_context.run,
            summary_task,
            reasoner_output,
        )
        compression_future.result()
        summary = summary_future.result()
    return summary if isinstance(summary, dict) else {}


# 发起请求并收集结果
def _call_reasoner(
    agent: Any,
    *,
    problem: str,
    solve_state: Dict[str, Any],
    summary_task: Callable[[str], Dict[str, Any]] | None = None,
) -> tuple[ModelResponse, str, Dict[str, Any]]:
    """请求推理者并提交本轮推理产物给后续处理模块。"""

    start = time.perf_counter()

    response = normalize_model_response(
        agent.client.chat(
            messages=[
                {"role": "system", "content": REASONER_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": _build_reasoner_context(problem, solve_state),
                },
            ],
            temperature=REASONER_TEMPERATURE,
            max_tokens=int(getattr(agent.config, "reason_max_tokens", 6144)),
            thinking_mode=bool(getattr(agent.config, "reason_thinking_mode", True)),
        )
    )
    reasoner_output = str(response.content or "").strip()
    reason_elapsed_seconds = time.perf_counter() - start
    lemma_summary = _compress_and_summarize(
        agent,
        solve_state,
        reasoner_output,
        summary_task,
    )

    return response, reasoner_output, {
        "truncated": response.was_truncated,
        "elapsed_seconds": round(reason_elapsed_seconds, 3),
        "lemma_summary": lemma_summary,
    }


def _build_reasoner_context(problem: str, solve_state: Dict[str, Any]) -> str:
    """装配原题、提供的引理和历史思考上下文。"""

    return json.dumps(
        {
            "原题": str(problem or "").strip(),
            "提供的引理": _lemma_library(solve_state),
            "已进行的思考": [
                {
                    "轮次": item["round"],
                    "内容": item["content"],
                }
                for item in _thought_history(solve_state)
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


def _lemma_library(solve_state: Dict[str, Any]) -> list[str]:
    """读取去重后的已验证引理库。"""

    return list(dict.fromkeys(_string_list(solve_state.get("verified_lemmas"))))[:24]




###存放思考历史的
def _thought_history(solve_state: Dict[str, Any]) -> list[Dict[str, Any]]:
    """读取并按轮次整理压缩思考历史。"""

    value = solve_state.get("thought_history", [])
    if not isinstance(value, list):
        return []

    history: list[Dict[str, Any]] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        try:
            round_number = max(1, int(item.get("round", index) or index))
        except (TypeError, ValueError):
            round_number = index
        history.append(
            {
                "round": round_number,
                "content": content,
            }
        )
    return sorted(history, key=lambda item: item["round"])


def _commit_reasoning_artifact(
    *,
    solve_state: Dict[str, Any],
    reasoner_output: str,
    used_rounds: int,
    action_request_error: str,
    reason_elapsed_seconds: float,
    summary_requested: bool,
) -> Dict[str, Any]:
    """保存本轮推理产物并更新推理预算。"""

    reasoning = str(reasoner_output or "").strip()
    artifacts = dict(solve_state.get("reasoning_artifacts", {}) or {})
    artifact_id = _new_artifact_id(artifacts)
    artifact = {
        "artifact_id": artifact_id,
        "artifact_type": "reasoner_output",
        "content": reasoning,
        "status": "candidate",
        "proof": {
            "reasoning": reasoning,
        },
        "verification": {"status": "pending"},
    }
    artifacts[artifact_id] = artifact

    return merge_solve_state(
        solve_state,
        current_phase="reasoning_pending_verification",
        pending_reasoning_artifact_ids=[artifact_id],
        reasoning_verification_status="pending",
        lemma_summary_requested=bool(summary_requested),
        reasoning_artifacts=artifacts,
        reasoning_elapsed_seconds=round(max(0.0, reason_elapsed_seconds), 3),
        action_request_error=action_request_error,
        used_reasoning_rounds=int(solve_state.get("used_reasoning_rounds", 0) or 0)
        + max(0, int(used_rounds)),
    )


def _new_artifact_id(artifacts: Dict[str, Any]) -> str:
    """生成未被使用的推理产物编号。"""

    index = 1
    while f"reasoning_artifact_{index}" in artifacts:
        index += 1
    return f"reasoning_artifact_{index}"


def _string_list(value: Any) -> list[str]:
    """将输入规范化为非空字符串列表。"""

    if not isinstance(value, list):
        value = [value] if value else []
    return [str(item).strip() for item in value if str(item).strip()]


__all__ = [
    "REASONER_SYSTEM_PROMPT",
]
