"""多智能体数学求解系统中的推理产物总结者。"""

from __future__ import annotations

import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


SUMMARIZER_SYSTEM_PROMPT = """
你是多智能体数学求解系统中的“总结者（Summarizer）”。
你的输入是推理者（Reasoner）本轮产生的数学推理过程，你的输出会交给验证者（Verifier）审查，之后才可能进入共享引理库。
你的唯一职责是：从本轮推理中整理出可以在后续求解中复用的数学命题，并将它们作为待验证的引理候选输出。

要求：
1. 每条引理必须原子化、独立、可直接复用。
2. 提取推理中明确出现的公式、恒等式、估计、条件、局部结论和阶段性结论。
3. 局部结论、不完整结论或尚未确认正确的命题也要保留，交由验证者审查。
4. 不要重新求解，不要补充推理中没有出现的条件。
5. 你不负责判断命题是否正确，也不负责判断命题是否与已有引理重复。
6. 只有推理中完全没有可提取的数学命题时，才输出 [NONE]。
7. 除 [NONE] 外，只输出引理候选列表，每行一条。

职责边界：
- 推理者负责探索和推导，你不替代推理者继续求解。
- 验证者负责检查正确性、适用条件和重复性，你不提前否定候选。
- 你产生的候选引理交给验证者进行审查，审查通过才能成为已验证引理。

推理过程：
{reasoner_output}

引理候选：
- 
""".strip()


class SummarizerAgent:
    """多智能体求解链路中的阶段性推理总结者。"""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 8192,
        temperature: float = 0.1,
        thinking_mode: bool = False,
        max_input_chars: int = 60000,
    ) -> None:
        """初始化引理总结所需的 Client 和请求参数。"""

        self.client = client
        self.max_tokens = max(256, int(max_tokens))
        self.temperature = float(temperature)
        self.thinking_mode = bool(thinking_mode)
        self.max_input_chars = max(4000, int(max_input_chars))

    def summarize(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """整理推理者本轮产物，输出交给验证者的候选命题。"""

        fallback = build_fallback_summary(context)
        if not callable(getattr(self.client, "chat", None)):
            return fallback

        reasoner_output = _reasoner_output(context)[: self.max_input_chars]
        prompt = SUMMARIZER_SYSTEM_PROMPT.replace(
            "{reasoner_output}",
            reasoner_output,
        )
        try:
            response = normalize_model_response(
                self.client.chat(
                    messages=[{"role": "system", "content": prompt}],
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    thinking_mode=self.thinking_mode,
                )
            )
            candidates = parse_lemma_list(response.content or "")
            if candidates is None:
                fallback["model_error"] = "summarizer_lemma_parse_error"
                return fallback
            summary = normalize_summary(
                {"lemma_candidates": candidates}, fallback=fallback
            )
            summary["llm_response"] = str(response.content or "")
            return summary
        except Exception as exc:
            fallback["model_error"] = f"{type(exc).__name__}: {exc}"
            return fallback


def summarize_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    """总结待处理的推理产物并写入候选引理。"""

    solve_state = _solve_state(state)
    pending_ids = [
        str(item).strip()
        for item in list(solve_state.get("pending_reasoning_artifact_ids", []) or [])
        if str(item).strip()
    ]
    candidate_artifact_id = pending_ids[-1] if pending_ids else ""
    artifacts = solve_state.get("reasoning_artifacts", {})
    artifacts = artifacts if isinstance(artifacts, dict) else {}
    artifact_item = artifacts.get(candidate_artifact_id, {})
    artifact_item = artifact_item if isinstance(artifact_item, dict) else {}

    if not candidate_artifact_id or not artifact_item:
        return {
            "solve_state": {
                **solve_state,
                "lemma_next_decision": "finalize",
                "lemma_summary_requested": False,
            },
            "trace": [
                {
                    "stage": "summarize",
                "event_type": "lemma_candidates_skipped",
                    "content": {"reason": "no_pending_artifact"},
                }
            ],
        }

    context = {
        "problem": str(state.get("problem") or solve_state.get("problem") or ""),
        "reasoner_output": str(artifact_item.get("content") or ""),
    }
    summary = summarize_reasoning(agent, context)

    summary["artifact_id"] = candidate_artifact_id
    summary["verification_status"] = "pending"

    updated = {
        **solve_state,
        "pending_lemma_candidates": summary,
        "lemma_next_decision": "verify_reasoning",
        "lemma_summary_requested": True,
    }
    return {
        "solve_state": updated,
        "trace": [
            {
                "stage": "summarize",
                "event_type": "lemma_candidates_created",
                "content": {
                    "artifact_id": candidate_artifact_id,
                    "status": summary.get("status", "empty"),
                    "lemma_candidate_count": len(
                        summary.get("lemma_candidates", [])
                    ),
                    "lemma_candidates": list(
                        summary.get("lemma_candidates", [])
                    ),
                    "llm_response": str(summary.get("llm_response") or ""),
                    "source": (
                        "fallback"
                        if summary.get("model_error")
                        else "summarizer_llm"
                    ),
                },
            }
        ],
    }


def build_fallback_summary(context: Dict[str, Any]) -> Dict[str, Any]:
    """在模型总结失败时从显式结论生成候选引理。"""

    return normalize_summary(
        {
            "lemma_candidates": _fallback_lemmas(_reasoner_output(context)),
        }
    )


def summarize_reasoning(agent: Any, context: Dict[str, Any]) -> Dict[str, Any]:
    """调用总结者，从一轮推理中提取待验证的引理候选。"""

    return _summarizer(agent).summarize(context)


def parse_lemma_list(raw: str) -> list[str] | None:
    """解析总结模型返回的逐条引理列表。"""

    text = str(raw or "").strip()
    if not text:
        return []
    if text.upper() == "[NONE]":
        return []
    if text.startswith("```"):
        text = re.sub(
            r"^```(?:text|markdown)?\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"\s*```$", "", text).strip()

    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    item_pattern = re.compile(r"^\s*(?:[-*•]|\d+[.)、:：])\s*(.+?)\s*$")
    has_list_markers = any(item_pattern.match(line) for line in lines)

    lemmas: list[str] = []
    if has_list_markers:
        current: list[str] = []
        for line in lines:
            match = item_pattern.match(line)
            if match:
                if current:
                    lemmas.append("\n".join(current).strip())
                current = [match.group(1).strip()]
                continue
            item = line.strip()
            if item in {"引理", "引理：", "引理候选", "引理候选："}:
                continue
            if current:
                current.append(item)
        if current:
            lemmas.append("\n".join(current).strip())
    else:
        lemmas = [
            line.strip()
            for line in lines
            if line.strip() not in {"引理", "引理：", "引理候选", "引理候选："}
        ]
    if not lemmas and text:
        return None
    return lemmas[:12]


def normalize_summary(
    value: Dict[str, Any],
    *,
    fallback: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """规范化引理总结结果和状态字段。"""

    base = dict(fallback or {})
    candidates = _candidate_list(
        value.get("lemma_candidates"), base.get("lemma_candidates", [])
    )
    return {
        "lemma_candidates": candidates,
        "summary": "\n".join(f"- {item}" for item in candidates),
        "status": "success" if candidates else "empty",
    }


def _reasoner_output(context: Dict[str, Any]) -> str:
    """从总结上下文中读取推理正文。"""

    return str(
        context.get("reasoner_output")
        or context.get("summary")
        or ""
    ).strip()


def _fallback_lemmas(text: str) -> list[str]:
    """从带有结论标记的语句中提取兜底引理。"""

    lemmas: list[str] = []
    for line in str(text or "").splitlines():
        sentence = line.strip(" -*•\t")
        if not sentence:
            continue
        if any(
            marker in sentence
            for marker in ("因此", "结论", "可得", "所以", "therefore")
        ):
            lemmas.append(sentence)
    return list(dict.fromkeys(lemmas))[:12]


def _candidate_list(
    value: Any,
    fallback: Any = None,
    limit: int = 12,
    item_limit: int = 1600,
) -> list[str]:
    """规范化候选命题，但保留重复项交由验证者处理。"""

    source = value if isinstance(value, list) else fallback
    if not isinstance(source, list):
        source = [source] if source else []
    return [
        str(item).strip()[:item_limit]
        for item in source
        if str(item).strip()
    ][:limit]


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """从图状态中安全读取内部求解状态。"""

    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _summarizer(agent: Any) -> SummarizerAgent:
    """复用或创建当前 Agent 的引理总结器。"""

    value = getattr(agent, "summarizer_agent", None)
    if isinstance(value, SummarizerAgent):
        return value
    config = getattr(agent, "config", None)
    return SummarizerAgent(
        getattr(agent, "client", None),
        max_tokens=int(getattr(config, "summarizer_max_tokens", 8192)),
        temperature=float(getattr(config, "summarizer_temperature", 0.1)),
        thinking_mode=False,
    )


__all__ = [
    "SUMMARIZER_SYSTEM_PROMPT",
    "SummarizerAgent",
    "build_fallback_summary",
    "normalize_summary",
    "parse_lemma_list",
    "summarize_reasoning",
    "summarize_node",
]
