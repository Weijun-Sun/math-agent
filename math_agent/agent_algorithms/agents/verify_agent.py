from __future__ import annotations

import json
import re
import time
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    refresh_remaining_budget,
)


COUNTEREXAMPLE_ATTACK_ATTEMPTS = 3

COUNTEREXAMPLE_ATTACK_PROMPT = """
你是数学引理的反例攻击器。

输入包括原题和一条待验证引理。你的唯一任务是攻击这条引理，尝试寻找一个满足其适用条件、但能使引理结论不成立的具体反例。

要求：
1. 不要证明引理，不要评价证明是否完整，只尝试寻找反例。
2. 反例必须具体，能够直接代入或检查。
3. 如果找到反例，只输出：[COUNTEREXAMPLE]具体反例[COUNTEREXAMPLE]
4. 如果本次攻击没有找到反例，只输出：[COUNTEREXAMPLE]NONE[COUNTEREXAMPLE]
5. 除这一对标记及其内容之外，不要输出任何其他内容。
""".strip()


def verify_reasoning_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Attack every candidate lemma three times before committing it."""

    solve_state = _solve_state(state)
    pending_ids = [
        str(item).strip()
        for item in list(solve_state.get("pending_reasoning_artifact_ids", []) or [])
        if str(item).strip()
    ]
    artifact_id = pending_ids[-1] if pending_ids else ""
    artifacts = dict(solve_state.get("reasoning_artifacts", {}) or {})
    artifact = artifacts.get(artifact_id)

    if not isinstance(artifact, dict):
        updated = merge_solve_state(
            solve_state,
            current_phase="reasoning_verification_failed",
            reasoning_verification_status="failed",
            next_decision="finalize",
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                {
                    "stage": "verify_reasoning",
                    "event_type": "reasoning_verification_failed",
                    "content": {"reason": "reasoning_artifact_missing"},
                }
            ],
        }

    reasoner_status = str(
        artifact.get("reasoner_status") or solve_state.get("reasoner_status") or "有进展"
    ).strip()

    pending_candidates = _dict_value(solve_state.get("pending_lemma_candidates"))
    candidate_lemmas = _string_list(pending_candidates.get("lemma_candidates"))
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    accepted_lemmas: list[str] = []
    rejected_lemmas: list[str] = []
    verification_results: list[Dict[str, Any]] = []
    attack_trace: list[Dict[str, Any]] = []

    for candidate_index, lemma in enumerate(candidate_lemmas, start=1):
        attempts = [
            _attack_lemma(agent, problem=problem, lemma=lemma, attempt=attempt)
            for attempt in range(1, COUNTEREXAMPLE_ATTACK_ATTEMPTS + 1)
        ]
        passed = all(
            attempt.get("result") == "no_counterexample" for attempt in attempts
        )
        if passed:
            accepted_lemmas.append(lemma)
        else:
            rejected_lemmas.append(lemma)
        record = {
            "candidate_index": candidate_index,
            "lemma": lemma,
            "status": "verified" if passed else "rejected",
            "attack_attempts": attempts,
        }
        verification_results.append(record)
        attack_trace.append(
            {
                "stage": "verify_reasoning",
                "event_type": "lemma_counterexample_attacks_completed",
                "content": record,
            }
        )

    verified_lemmas = _renumber_lemmas(
        _string_list(solve_state.get("verified_lemmas")),
        accepted_lemmas,
    )
    verification_status = (
        "passed"
        if candidate_lemmas and not rejected_lemmas
        else "partial"
        if accepted_lemmas
        else "failed"
    )

    artifact = {
        **artifact,
        "status": (
            "verified"
            if verification_status == "passed"
            else "partially_verified"
            if verification_status == "partial"
            else "rejected"
        ),
        "verification": {
            **dict(artifact.get("verification", {}) or {}),
            "status": verification_status,
            "mode": "three_counterexample_attacks",
            "lemma_results": verification_results,
        },
    }
    artifacts[artifact_id] = artifact

    next_decision = "check_coverage"

    verified_artifacts = dict(
        solve_state.get("verified_reasoning_artifacts", {}) or {}
    )
    if accepted_lemmas:
        accepted_content = "\n".join(accepted_lemmas)
        verified_artifacts[artifact_id] = {
            "artifact_id": artifact_id,
            "result": accepted_content,
            "content": accepted_content,
            "status": "verified",
            "reasoner_status": reasoner_status,
        }
    counterexamples = list(solve_state.get("counterexamples", []) or [])
    for result in verification_results:
        for attempt in result.get("attack_attempts", []):
            if attempt.get("result") == "counterexample":
                counterexamples.append(
                    {
                        "lemma": result.get("lemma", ""),
                        "counterexample": attempt.get("counterexample", ""),
                        "attempt": attempt.get("attempt", 0),
                    }
                )
    elapsed_seconds = _reasoning_elapsed_seconds(solve_state)
    updated = merge_solve_state(
        solve_state,
        current_phase=f"reasoning_verification_{verification_status}",
        pending_reasoning_artifact_ids=[],
        reasoning_verification_status=verification_status,
        next_decision=next_decision,
        verified_reasoning_artifacts=verified_artifacts,
        reasoning_artifacts=artifacts,
        verified_lemmas=verified_lemmas,
        lemma_verification_records={
            **dict(solve_state.get("lemma_verification_records", {}) or {}),
            artifact_id: verification_results,
        },
        counterexamples=counterexamples,
        pending_lemma_candidates={},
        lemma_summary_requested=False,
    )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [
            *attack_trace,
            {
                "stage": "verify_reasoning",
                "event_type": "lemma_verification_completed",
                "content": {
                    "artifact_id": artifact_id,
                    "accepted": bool(accepted_lemmas),
                    "verification_status": verification_status,
                    "reasoner_status": reasoner_status,
                    "next": next_decision,
                    "candidate_lemma_count": len(candidate_lemmas),
                    "new_verified_lemma_count": len(accepted_lemmas),
                    "rejected_lemma_count": len(rejected_lemmas),
                    "rejected_lemmas": rejected_lemmas,
                    "verified_lemma_count": len(verified_lemmas),
                    "verified_lemmas": list(verified_lemmas),
                    "elapsed_seconds": elapsed_seconds,
                },
            }
        ],
    }


def _attack_lemma(
    agent: Any,
    *,
    problem: str,
    lemma: str,
    attempt: int,
) -> Dict[str, Any]:
    client = getattr(agent, "client", None)
    if not callable(getattr(client, "chat", None)):
        return {
            "attempt": attempt,
            "result": "error",
            "counterexample": "",
            "llm_response": "",
            "error": "client_unavailable",
        }

    config = getattr(agent, "config", None)
    context = {"原题": problem, "待验证引理": lemma}
    try:
        response = normalize_model_response(
            client.chat(
                messages=[
                    {"role": "system", "content": COUNTEREXAMPLE_ATTACK_PROMPT},
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False, indent=2),
                    },
                ],
                temperature=float(
                    getattr(config, "lemma_verifier_temperature", 0.4)
                ),
                max_tokens=int(getattr(config, "lemma_verifier_max_tokens", 1024)),
                thinking_mode=bool(
                    getattr(config, "lemma_verifier_thinking_mode", False)
                ),
            )
        )
        raw_response = str(response.content or "").strip()
        counterexample = _parse_counterexample(raw_response)
        if counterexample is None:
            return {
                "attempt": attempt,
                "result": "error",
                "counterexample": "",
                "llm_response": raw_response,
                "error": "counterexample_parse_error",
            }
        return {
            "attempt": attempt,
            "result": (
                "no_counterexample"
                if counterexample.upper() == "NONE"
                else "counterexample"
            ),
            "counterexample": "" if counterexample.upper() == "NONE" else counterexample,
            "llm_response": raw_response,
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "attempt": attempt,
            "result": "error",
            "counterexample": "",
            "llm_response": "",
            "error": f"{type(exc).__name__}: {exc}",
        }


def _parse_counterexample(raw: str) -> str | None:
    text = str(raw or "").strip()
    same_marker = re.search(
        r"\[COUNTEREXAMPLE\](.*?)\[COUNTEREXAMPLE\]",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if same_marker:
        value = same_marker.group(1).strip()
        return value or None
    closing_marker = re.search(
        r"\[COUNTEREXAMPLE\](.*?)\[/COUNTEREXAMPLE\]",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if closing_marker:
        value = closing_marker.group(1).strip()
        return value or None
    return None


def after_reasoning_verification(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    decision = str(_solve_state(state).get("next_decision") or "").lower()
    return "check_coverage" if decision == "check_coverage" else "finalize"


def _reasoning_elapsed_seconds(solve_state: Dict[str, Any]) -> float:
    started_at = solve_state.get("reasoning_started_at")
    if isinstance(started_at, (int, float)):
        return round(max(0.0, time.time() - float(started_at)), 3)
    return round(float(solve_state.get("reasoning_elapsed_seconds", 0.0) or 0.0), 3)


def _dict_value(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        value = [value] if value else []
    return [str(item).strip() for item in value if str(item).strip()]


def _renumber_lemmas(existing: list[str], incoming: list[str]) -> list[str]:
    contents: list[str] = []
    seen: set[str] = set()
    for lemma in [*existing, *incoming]:
        content = re.sub(
            r"^\s*(?:(?:引理\s*)?\d+\s*[.)、:：-]\s*|[-*•]\s*)",
            "",
            str(lemma),
            count=1,
        ).strip()
        if not content or content in seen:
            continue
        seen.add(content)
        contents.append(content)
    contents = contents[-24:]
    return [f"引理 {index}：{content}" for index, content in enumerate(contents, start=1)]


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "after_reasoning_verification",
    "verify_reasoning_node",
]
