"""从推理产物中提取等待验证的引理候选。"""

from __future__ import annotations

import re
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


SUMMARIZER_SYSTEM_PROMPT = """
你是一个数学推理总结者。
任务：从推理过程中提取可能已被证明的核心结论，作为待验证的引理候选输出。

要求：
1. 每条引理必须原子化、独立、可直接复用。
2. 忽略试错、重复和不确定的内容。
3. 不要重新求解，不要补充推理中没有出现的条件。
4. 如果没有可确认的结论，输出空列表。
5. 只输出引理候选列表，每行一条。

推理过程：
{reasoner_output}

引理候选：
- 
""".strip()


class SummarizerAgent:
    """Extract lemma candidates from one reasoning artifact."""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 8192,
        temperature: float = 0.1,
        thinking_mode: bool = False,
        max_input_chars: int = 24000,
    ) -> None:
        self.client = client
        self.max_tokens = max(256, int(max_tokens))
        self.temperature = float(temperature)
        self.thinking_mode = bool(thinking_mode)
        self.max_input_chars = max(4000, int(max_input_chars))

    def summarize(self, context: Dict[str, Any]) -> Dict[str, Any]:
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
    summary = _summarizer(agent).summarize(context)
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
    return normalize_summary(
        {"lemma_candidates": _fallback_lemmas(_reasoner_output(context))}
    )


def parse_lemma_list(raw: str) -> list[str] | None:
    text = str(raw or "").strip()
    if not text:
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


def normalize_summary(
    value: Dict[str, Any],
    *,
    fallback: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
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
    return str(
        context.get("reasoner_output")
        or context.get("summary")
        or ""
    ).strip()


def _fallback_lemmas(text: str) -> list[str]:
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
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _summarizer(agent: Any) -> SummarizerAgent:
    value = getattr(agent, "summarizer_agent", None)
    if isinstance(value, SummarizerAgent):
        return value
    config = getattr(agent, "config", None)
    return SummarizerAgent(
        getattr(agent, "client", None),
        max_tokens=int(getattr(config, "summarizer_max_tokens", 8192)),
        temperature=float(getattr(config, "summarizer_temperature", 0.1)),
        thinking_mode=bool(getattr(config, "summarizer_thinking_mode", False)),
    )


__all__ = [
    "SUMMARIZER_SYSTEM_PROMPT",
    "SummarizerAgent",
    "build_fallback_summary",
    "normalize_summary",
    "parse_lemma_list",
    "summarize_node",
]
