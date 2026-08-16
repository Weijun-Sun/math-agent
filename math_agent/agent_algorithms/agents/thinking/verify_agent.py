"""多智能体数学求解系统中的候选引理验证者。"""

from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    refresh_remaining_budget,
)


LEMMA_VERIFIER_PROMPT = """
你是多智能体数学求解系统中的“验证者（Verifier）”。
你的输入包括三部分：原题、当前候选引理和已有已验证引理库。
其中，当前候选引理是本轮唯一需要审查的对象；已有已验证引理库只用于检查重复，不需要重新验证。
你的唯一职责是：审查候选引理是否重复，并通过反例攻击检查其数学正确性。只有不重复且没有找到反例的候选，才可以进入已验证引理库。


要求：
1. 先判断候选引理是否与已验证引理相同、等价或已被已有引理包含。若重复，只输出：[DUPLICATE]重复对应的已有引理[DUPLICATE]
2. 若不重复，再攻击候选引理，检查其前提、适用范围和结论，尝试寻找满足其适用条件、但使其结论不成立的具体反例。
3. 反例必须具体，能够直接代入或检查。
4. 如果找到反例，只输出：[COUNTEREXAMPLE]具体反例[COUNTEREXAMPLE]
5. 如果不重复且本次攻击没有找到反例，只输出：[COUNTEREXAMPLE]NONE[COUNTEREXAMPLE]
6. 除上述标记及其内容之外，不要输出任何其他内容。

职责边界：
- 推理者负责探索和推导，你不继续求解原题。
- 总结者负责提取候选命题，你不从推理正文中补充新引理。
- 你只能接收、判重或拒绝候选，不得修改候选内容，不得替候选补充缺失条件。
- 你不负责判断现有引理是否足以回答原题；这由覆盖检查器完成。
- 你不负责生成或整理最终答案。
""".strip()

LEMMA_VERIFIER_PARALLELISM = 3


def verify_reasoning_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """对候选引理执行重复审查和一次快速反例攻击。"""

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

    pending_candidates = _dict_value(solve_state.get("pending_lemma_candidates"))
    candidate_lemmas = _string_list(pending_candidates.get("lemma_candidates"))
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    accepted_lemmas: list[str] = []
    rejected_lemmas: list[str] = []
    duplicate_lemmas: list[str] = []
    verification_results: list[Dict[str, Any]] = []
    attack_trace: list[Dict[str, Any]] = []
    known_lemma_keys = {
        _lemma_key(lemma)
        for lemma in _string_list(solve_state.get("verified_lemmas"))
        if _lemma_key(lemma)
    }

    for candidate_index, lemma in enumerate(candidate_lemmas, start=1):
        lemma_key = _lemma_key(lemma)
        if lemma_key in known_lemma_keys:
            attempts = [
                {
                    "attempt": 0,
                    "result": "duplicate",
                    "counterexample": "",
                    "llm_response": "",
                    "error": "duplicate_text_match",
                }
            ]
        else:
            attempts = _parallel_attack_lemma(
                agent,
                problem=problem,
                lemma=lemma,
                existing_lemmas=_string_list(solve_state.get("verified_lemmas"))
                + accepted_lemmas,
            )

        decision = _decide_verifier_attempts(attempts)
        passed = decision.get("status") == "verified"
        is_duplicate = decision.get("status") == "duplicate"
        if passed:
            accepted_lemmas.append(lemma)
            if lemma_key:
                known_lemma_keys.add(lemma_key)
        elif is_duplicate:
            duplicate_lemmas.append(lemma)
            if lemma_key:
                known_lemma_keys.add(lemma_key)
        else:
            rejected_lemmas.append(lemma)
        record = {
            "candidate_index": candidate_index,
            "lemma": lemma,
            "status": "duplicate" if is_duplicate else "verified" if passed else "rejected",
            "decision": decision,
            "attack_attempts": attempts,
        }
        verification_results.append(record)
        attack_trace.append(
            {
                "stage": "verify_reasoning",
                "event_type": "lemma_counterexample_check_completed",
                "content": record,
            }
        )

    verified_lemmas = _renumber_lemmas(
        _string_list(solve_state.get("verified_lemmas")),
        accepted_lemmas,
    )
    verification_status = (
        "passed"
        if candidate_lemmas and not rejected_lemmas and not duplicate_lemmas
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
            "mode": "parallel_3_verifier_counterexample_check",
            "verifier_parallelism": LEMMA_VERIFIER_PARALLELISM,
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
                    "next": next_decision,
                    "candidate_lemma_count": len(candidate_lemmas),
                    "verifier_parallelism": LEMMA_VERIFIER_PARALLELISM,
                    "new_verified_lemma_count": len(accepted_lemmas),
                    "rejected_lemma_count": len(rejected_lemmas),
                    "rejected_lemmas": rejected_lemmas,
                    "duplicate_lemma_count": len(duplicate_lemmas),
                    "duplicate_lemmas": duplicate_lemmas,
                    "verified_lemma_count": len(verified_lemmas),
                    "verified_lemmas": list(verified_lemmas),
                    "elapsed_seconds": elapsed_seconds,
                },
            }
        ],
    }


def _parallel_attack_lemma(
    agent: Any,
    *,
    problem: str,
    lemma: str,
    existing_lemmas: list[str],
) -> list[Dict[str, Any]]:
    """并发启动 3 个验证者，对同一条候选引理做反例攻击。"""

    attempts: list[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=LEMMA_VERIFIER_PARALLELISM) as executor:
        futures = [
            executor.submit(
                _attack_lemma,
                agent,
                problem=problem,
                lemma=lemma,
                existing_lemmas=existing_lemmas,
                attempt=attempt,
            )
            for attempt in range(1, LEMMA_VERIFIER_PARALLELISM + 1)
        ]
        for future in as_completed(futures):
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                result = {
                    "attempt": 0,
                    "result": "error",
                    "counterexample": "",
                    "llm_response": "",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            attempts.append(result if isinstance(result, dict) else {})
    return sorted(attempts, key=lambda item: int(item.get("attempt", 0) or 0))


def _decide_verifier_attempts(attempts: list[Dict[str, Any]]) -> Dict[str, Any]:
    """汇总多个验证者的返回，按多数投票决定候选引理去留。"""

    results = [str(item.get("result") or "error") for item in attempts]
    vote_counts = {
        "no_counterexample": results.count("no_counterexample"),
        "counterexample": results.count("counterexample"),
        "duplicate": results.count("duplicate"),
        "error": results.count("error"),
    }
    if len(attempts) == 1 and vote_counts["duplicate"]:
        return {
            "status": "duplicate",
            "reason": "text_or_single_verifier_duplicate",
            "vote_counts": vote_counts,
        }
    if vote_counts["duplicate"] >= 2:
        return {
            "status": "duplicate",
            "reason": "duplicate_majority",
            "vote_counts": vote_counts,
        }
    if vote_counts["counterexample"] >= 2:
        return {
            "status": "rejected",
            "reason": "counterexample_majority",
            "vote_counts": vote_counts,
        }
    if vote_counts["no_counterexample"] >= 2:
        return {
            "status": "verified",
            "reason": "no_counterexample_majority",
            "vote_counts": vote_counts,
        }
    if vote_counts["counterexample"] and not vote_counts["no_counterexample"]:
        return {
            "status": "rejected",
            "reason": "only_counterexample_signal",
            "vote_counts": vote_counts,
        }
    if vote_counts["no_counterexample"] and not vote_counts["counterexample"]:
        return {
            "status": "verified",
            "reason": "only_no_counterexample_signal",
            "vote_counts": vote_counts,
        }
    return {
        "status": "rejected",
        "reason": "verifier_inconclusive",
        "vote_counts": vote_counts,
    }


def _attack_lemma(
    agent: Any,
    *,
    problem: str,
    lemma: str,
    existing_lemmas: list[str],
    attempt: int,
) -> Dict[str, Any]:
    """检查候选引理是否重复，并用反例攻击检查其正确性。"""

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
    context = {
        "原题": problem,
        "待验证引理": lemma,
        "已有已验证引理库": existing_lemmas,
    }
    try:
        response = normalize_model_response(
            client.chat(
                messages=[
                    {"role": "system", "content": LEMMA_VERIFIER_PROMPT},
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False, indent=2),
                    },
                ],
                temperature=float(
                    getattr(config, "lemma_verifier_temperature", 0.4)
                ),
                max_tokens=int(getattr(config, "lemma_verifier_max_tokens", 1024)),
                thinking_mode=False,
            )
        )
        raw_response = str(response.content or "").strip()
        duplicate = _parse_duplicate(raw_response)
        if duplicate is not None:
            return {
                "attempt": attempt,
                "result": "duplicate",
                "counterexample": "",
                "llm_response": raw_response,
                "duplicate_of": duplicate,
                "error": "",
            }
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
    """解析反例攻击器返回的标记内容。"""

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


def _parse_duplicate(raw: str) -> str | None:
    """解析验证器返回的重复引理标记。"""

    text = str(raw or "").strip()
    for pattern in (
        r"\[DUPLICATE\](.*?)\[DUPLICATE\]",
        r"\[DUPLICATE\](.*?)\[/DUPLICATE\]",
    ):
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            value = match.group(1).strip()
            return value or "重复引理"
    return None


def _lemma_key(value: str) -> str:
    """生成用于文本级重复检查的引理比较键。"""

    text = re.sub(
        r"^\s*(?:引理|lemma)\s*\d*\s*[:：.]?\s*",
        "",
        str(value or ""),
        flags=re.IGNORECASE,
    )
    return re.sub(r"[\W_]+", "", text, flags=re.UNICODE).casefold()


def after_reasoning_verification(agent: Any, state: Dict[str, Any]) -> str:
    """根据引理验证结果选择覆盖检查或结束节点。"""

    del agent
    decision = str(_solve_state(state).get("next_decision") or "").lower()
    return "check_coverage" if decision == "check_coverage" else "finalize"


def _reasoning_elapsed_seconds(solve_state: Dict[str, Any]) -> float:
    """计算当前题目累计推理耗时。"""

    started_at = solve_state.get("reasoning_started_at")
    if isinstance(started_at, (int, float)):
        return round(max(0.0, time.time() - float(started_at)), 3)
    return round(float(solve_state.get("reasoning_elapsed_seconds", 0.0) or 0.0), 3)


def _dict_value(value: Any) -> Dict[str, Any]:
    """将字典值安全规范化为空字典或原值。"""

    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    """将输入规范化为非空字符串列表。"""

    if not isinstance(value, list):
        value = [value] if value else []
    return [str(item).strip() for item in value if str(item).strip()]


def _renumber_lemmas(existing: list[str], incoming: list[str]) -> list[str]:
    """合并去重引理并重新生成连续编号。"""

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
    """从图状态中安全读取内部求解状态。"""

    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "after_reasoning_verification",
    "verify_reasoning_node",
]
