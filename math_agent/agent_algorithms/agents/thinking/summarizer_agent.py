"""从推理产物中提取等待验证的引理候选。"""

from __future__ import annotations

import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


SUMMARIZER_SYSTEM_PROMPT = """
你是一个数学推理总结者。
任务：从推理过程中提取新出现且可能已被证明的核心结论，作为待验证的引理候选输出。

要求：
1. 每条引理必须原子化、独立、可直接复用。
2. 忽略试错、重复和不确定的内容。
3. 不要重新求解，不要补充推理中没有出现的条件。
4. 逐条对照已有引理库，不得输出语义相同、等价改写或已被已有引理包含的结论。
5. 如果没有新的可确认结论，只输出 [NONE]。
6. 除 [NONE] 外，只输出引理候选列表，每行一条。

已有引理库：
{verified_lemmas}

推理过程：
{reasoner_output}

引理候选：
- 
""".strip()


class SummarizerAgent:
    """从一轮推理中提取尚未进入引理库的候选引理。"""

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
        """从一轮推理中提取不重复的引理候选。"""

        fallback = build_fallback_summary(context)
        if not callable(getattr(self.client, "chat", None)):
            return fallback

        reasoner_output = _reasoner_output(context)[: self.max_input_chars]
        verified_lemmas = _string_list(
            context.get("verified_lemmas"),
            limit=24,
        )
        prompt = (
            SUMMARIZER_SYSTEM_PROMPT.replace(
                "{verified_lemmas}",
                _format_verified_lemmas(verified_lemmas),
            ).replace(
                "{reasoner_output}",
                reasoner_output,
            )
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
            candidates = _exclude_existing_lemmas(candidates, verified_lemmas)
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
        "verified_lemmas": solve_state.get("verified_lemmas", []),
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

    verified_lemmas = _string_list(
        context.get("verified_lemmas"),
        limit=24,
    )
    return normalize_summary(
        {
            "lemma_candidates": _exclude_existing_lemmas(
                _fallback_lemmas(_reasoner_output(context)),
                verified_lemmas,
            )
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
    return list(dict.fromkeys(lemmas))[:12]


def _format_verified_lemmas(lemmas: list[str]) -> str:
    """把已验证引理格式化为提示词文本。"""

    if not lemmas:
        return "（空）"
    return "\n".join(f"- {lemma}" for lemma in lemmas)


def _exclude_existing_lemmas(
    candidates: list[str],
    verified_lemmas: list[str],
) -> list[str]:
    """过滤与现有引理文本相同或仅有格式差异的候选项。"""

    existing = {_lemma_key(lemma) for lemma in verified_lemmas}
    filtered: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = _lemma_key(candidate)
        if not key or key in existing or key in seen:
            continue
        filtered.append(candidate)
        seen.add(key)
    return filtered


def _lemma_key(value: str) -> str:
    """生成忽略编号和格式差异的引理比较键。"""

    text = re.sub(
        r"^\s*(?:引理|lemma)\s*\d*\s*[:：.]?\s*",
        "",
        str(value or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"[\W_]+", "", text, flags=re.UNICODE).casefold()


def normalize_summary(
    value: Dict[str, Any],
    *,
    fallback: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """规范化引理总结结果和状态字段。"""

    base = dict(fallback or {})
    candidates = _string_list(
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


def _string_list(
    value: Any,
    fallback: Any = None,
    limit: int = 12,
    item_limit: int = 1600,
) -> list[str]:
    """规范化、去重并限制字符串列表长度。"""

    source = value if isinstance(value, list) else fallback
    if not isinstance(source, list):
        source = [source] if source else []
    return list(
        dict.fromkeys(
            str(item).strip()[:item_limit]
            for item in source
            if str(item).strip()
        )
    )[:limit]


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
