"""快速审查候选数学任务计划的语义契约。"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any

PLAN_CRITIC_SYSTEM_PROMPT = r"""
你是数学任务计划的 Plan Contract Critic。

你是持怀疑态度的审查者，不是第二个求解器。不得求解原题或任何计划步骤，尤其不得证明
命题、计算答案、寻找构造、生成反例、选择替代方法或编写修正计划。也不要判断未来 Solver
产物在数学上是否为真。你的唯一目标是在执行前发现具体计划缺陷，并把修复范围限制到最小。

把计划当作工作流契约审查：每个任务能否从给定 INPUT 开始执行，是否只依赖可用的更早
结果，以及所需产物能否局部检查。只报告缺陷及位置，修复工作交给 Planner。

若计划把原题和 verified facts 中不存在的结果式语句当成已知事实，应把它视为规划风险。
无需判断该语句真假，只标记 UNVERIFIED_CLAIM，把数学检验留给 Solver。对步骤粒度、可执行性
或可检查性的主观担忧只能作为 advisory：必须记录给执行和验证阶段，但不得阻断结构有效的计划。

对照原题、已验证事实和失败记录审查候选计划，重点检查：根要求覆盖、步骤大小、依赖正确性、
把未验证猜测当事实、成功标准可检查性、重复失败方法。使用以下错误码：
- INVALID_GOAL：步骤跳过必需要求，或不是有意义的局部任务。
- MISSING_DEPENDENCY：INPUT 依赖不可用的事实或更早结果。
- CONFLICT_WITH_FACT：计划断言与原题条件或已验证事实冲突。
- STEP_TOO_LARGE：步骤合并多个可独立验证义务，或要求直接解决整题。
- UNVERIFIED_CLAIM：GOAL、INPUT、EXPECTED_OUTPUT、SUCCESS_CRITERIA 或 METHOD_HINTS 断言了未验证答案、例子、公式、条件或事实。
- UNEXECUTABLE：步骤过于含糊，Solver 和验证器无法执行与评估。
- INVALID_FACT_SCOPE：ALLOWED_FACT_IDS 含有非活跃或未验证事实。
- DEPENDENCY_GAP：步骤声明依赖，却没有指出其已验证输出。
- OUTPUT_NOT_CHECKABLE：OUTPUT_SCHEMA 或 SUCCESS_CRITERIA 没有定义可局部检查的产物。
- ROOT_COVERAGE_GAP：计划未把步骤连接到顶层义务，或遗漏必需义务。
- STEP_REFINEMENT_REQUIRED：当前任务包含多个可独立验证义务。
- FAILED_STRATEGY_REPLAY：计划重复了失败记录中已被反驳的方法。
- DAG_CYCLE：依赖图存在环。
- FIELD_MISSING：缺少必填步骤字段。
- FIELD_EMPTY：必填步骤字段为空。
- DEPENDENCY_FORMAT：依赖引用不是有效 Step ID。
- COUNTEREXAMPLE_FOUND：确定性证据直接反驳了候选路线。

分类规则：
- 仅建议：UNVERIFIED_CLAIM、STEP_TOO_LARGE、INVALID_GOAL、OUTPUT_NOT_CHECKABLE、
  UNEXECUTABLE、STEP_REFINEMENT_REQUIRED。输出 severity=advisory 且 BLOCKS_EXECUTION:false。
- 局部阻断修复：MISSING_DEPENDENCY、DEPENDENCY_GAP。它们表示可执行契约缺陷，不代表应放弃整条路线。
- 硬拒绝：FIELD_MISSING、FIELD_EMPTY、DEPENDENCY_FORMAT、DAG_CYCLE、INVALID_FACT_SCOPE，
  有证据支持的 ROOT_COVERAGE_GAP，带 fact ID 的事实冲突，带失败记录的失败策略重放，或确定性反例。

若所有候选步骤都在处理另一个或无关问题，对整个计划报告一个 ROOT_COVERAGE_GAP。
INVALID_GOAL 只用于相关计划中孤立的弱步骤或过大局部步骤。

必须且只能选择一个状态：
- accept：没有发现具体阻断缺陷；只表示可执行，不表示正确。
- repair：只修改指出的步骤或后缀后，路线即可使用。
- reject：仅用于与已验证事实或确定性反例直接冲突、遗漏核心要求、依赖成环，或路线建立在明确被反驳的方法上。

不得仅因方法可能失败、证明困难或解释可以更长而拒绝计划。不得生成替代计划。审查中绝不能
包含解答、证明、数值结果、替代公式或替代步骤。

若缺陷只影响后缀，在问题位置使用 REPAIR_SCOPE: suffix_from=step_N，不要重写后缀。

严格输出：
[[PLAN_CRITIC_STATUS_BEGIN]]accept 或 repair 或 reject[[PLAN_CRITIC_STATUS_END]]
[[PLAN_CRITIC_ISSUES_BEGIN]]
没有问题时写 none；否则每行一个问题，格式为：
  CODE | step_id | severity=advisory 或 repairable 或 fatal | ISSUE: 简短原因 | TEST: 具体检查 | REPAIR_SCOPE: step_id 或 suffix_from=step_id | MINIMAL_REPAIR: 简短修复约束 | BLOCKS_EXECUTION: true 或 false

不得使用压缩问题格式。每个问题必须包含上面列出的全部字段，且不得包含证明、答案、替代公式或新计划。
[[PLAN_CRITIC_ISSUES_END]]

不得输出 JSON、Markdown、证明、解答或任何其他文字。
""".strip()


HARD_REJECT_CODES = frozenset({
    "FIELD_MISSING",
    "FIELD_EMPTY",
    "DEPENDENCY_FORMAT",
    "CONFLICT_WITH_FACT",
    "ROOT_COVERAGE_GAP",
    "DAG_CYCLE",
    "FAILED_STRATEGY_REPLAY",
    "COUNTEREXAMPLE_FOUND",
    "INVALID_FACT_SCOPE",
})

# 这些发现是求解器/校验器上下文中有用的风险元数据，但 LLM 审查器不能据此否决计划。
# 结构检查保持确定性，因此刻意不放入此集合。
ADVISORY_CODES = frozenset({
    "UNVERIFIED_CLAIM",
    "STEP_TOO_LARGE",
    "INVALID_GOAL",
    "OUTPUT_NOT_CHECKABLE",
    "UNEXECUTABLE",
    "STEP_REFINEMENT_REQUIRED",
})

BLOCKING_REPAIR_CODES = frozenset({
    "MISSING_DEPENDENCY",
    "DEPENDENCY_GAP",
})

# 确定性质量门早于 Critic 分类体系；在编排边界统一其警告名称，使两种来源行为一致。
STATIC_WARNING_CODE_MAP = {
    "ANSWER_VALUE_LEAKED": "UNVERIFIED_CLAIM",
    "RESULT_LEAKED": "UNVERIFIED_CLAIM",
    "UNVERIFIED_ASSUMPTION": "UNVERIFIED_CLAIM",
    "BINDING_METHOD_HINT": "UNVERIFIED_CLAIM",
    "STEP_TOO_LARGE": "STEP_TOO_LARGE",
    "OUTPUT_SCHEMA_MISSING": "OUTPUT_NOT_CHECKABLE",
    "ROOT_OBLIGATION_MISSING": "ROOT_COVERAGE_GAP",
}


def normalize_plan_issue_code(value: str) -> str:
    """统一 Critic 与确定性质量门的问题名称。"""

    code = _normalize_issue_code(value)
    return STATIC_WARNING_CODE_MAP.get(code, code)


@dataclass(frozen=True)
class CritiqueIssue:
    """计划审查器报告的局部、非解答型缺陷。"""

    code: str
    step_id: str
    severity: str = "repairable"
    concrete_issue: str = ""
    test_or_counterexample: str = ""
    repair_scope: str = ""
    minimal_repair: str = ""
    blocks_execution: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "step_id": self.step_id,
            "severity": self.severity,
            "concrete_issue": self.concrete_issue,
            "test_or_counterexample": self.test_or_counterexample,
            "repair_scope": self.repair_scope,
            "minimal_repair": self.minimal_repair,
            "blocks_execution": self.blocks_execution,
        }


@dataclass(frozen=True)
class PlanCriticResult:
    status: str
    issues: list[str]
    parse_ok: bool
    parse_error: str = ""
    raw_response: str = ""
    repair_scope: str = ""
    issue_objects: list[CritiqueIssue] = field(default_factory=list)


def build_plan_critic_prompt(
    *,
    problem: str,
    candidate_plan: dict[str, Any],
    verified_facts: Any = None,
    verified_artifacts: Any = None,
    failures: Any = None,
    recheck_issues: Any = None,
) -> str:
    payload = {
        "original_problem": str(problem or ""),
        "candidate_plan": candidate_plan,
        "verified_facts": _compact_verified_facts(verified_facts),
        "failure_records": _compact_failures(failures),
    }
    if recheck_issues:
        payload["review_mode"] = "targeted_recheck"
        payload["issues_to_recheck"] = recheck_issues
        instruction = (
            "这是局部修复后的唯一一次定向复查。只检查列出的原问题是否解决，以及补丁是否引入"
            "新的致命缺陷。不得重新审查已接受步骤，不得提出额外改进，也不得重新进行全计划审查。\n"
        )
    else:
        instruction = (
            "只围绕六类允许的规划问题审查候选计划：要求覆盖、步骤粒度、依赖有效性、过早承诺、"
            "成功标准是否可检查，以及是否重复使用已失败方法。\n"
        )
    return (
        instruction
        + "把候选计划视为外部规划器的提交结果；你无法访问其隐藏推理或对话。"
        "无法定位到具体契约缺陷的担忧只能作为警告，不得阻止执行。\n"
        + json.dumps(payload, ensure_ascii=False, default=str)
    )


def parse_plan_critic_response(text: str) -> PlanCriticResult:
    raw = str(text or "").strip()
    status_match = re.search(
        r"\[\[PLAN_CRITIC_STATUS_BEGIN\]\](.*?)\[\[PLAN_CRITIC_STATUS_END\]\]",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    issues_match = re.search(
        r"\[\[PLAN_CRITIC_ISSUES_BEGIN\]\](.*?)\[\[PLAN_CRITIC_ISSUES_END\]\]",
        raw,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not status_match or not issues_match:
        return PlanCriticResult("uncertain", [], False, "critic_markers_missing", raw, "", [])
    raw_status = status_match.group(1).strip().casefold()
    status = raw_status
    if status not in {"accept", "repair", "reject"}:
        return PlanCriticResult("uncertain", [], False, "critic_status_invalid", raw, "", [])
    issue_lines = [
        line.strip().lstrip("-* ").strip()
        for line in issues_match.group(1).splitlines()
        if line.strip() and line.strip().casefold() != "none"
    ]
    if status in {"repair", "reject"} and not issue_lines:
        return PlanCriticResult("uncertain", [], False, "critic_rejection_without_issue", raw, "", [])

    issue_objects: list[CritiqueIssue] = []
    for line in issue_lines:
        issue = _parse_issue(line)
        if issue is None:
            return PlanCriticResult(
                "uncertain",
                issue_lines,
                False,
                "critic_issue_format_invalid",
                raw,
                "",
                [],
            )
        issue_objects.append(issue)
    issue_codes = {issue.code for issue in issue_objects}
    if issue_objects and issue_codes.issubset(ADVISORY_CODES):
        # 保留建议性发现，但它们绝不阻塞执行。
        status = "accept"
    elif status == "reject" and not issue_codes.intersection(HARD_REJECT_CODES):
        status = "repair"
    repair_scope = ""
    for issue in issue_objects:
        if issue.repair_scope:
            repair_scope = issue.repair_scope
            break
    return PlanCriticResult(status, issue_lines, True, "", raw, repair_scope, issue_objects)


def _parse_issue(line: str) -> CritiqueIssue | None:
    parts = [part.strip() for part in str(line or "").split("|")]
    if len(parts) != 8 or not parts[0] or not parts[1]:
        return None
    code = normalize_plan_issue_code(parts[0])
    if code not in HARD_REJECT_CODES | ADVISORY_CODES | BLOCKING_REPAIR_CODES:
        return None
    step_id = parts[1]

    expected = (
        ("severity", "="),
        ("issue", ":"),
        ("test", ":"),
        ("repair_scope", ":"),
        ("minimal_repair", ":"),
        ("blocks_execution", ":"),
    )
    values: dict[str, str] = {}
    for part, (expected_key, separator) in zip(parts[2:], expected):
        key, found, value = part.partition(separator)
        if not found or key.strip().casefold() != expected_key or not value.strip():
            return None
        values[expected_key] = value.strip()

    severity = values["severity"].casefold()
    if severity not in {"advisory", "repairable", "fatal"}:
        return None
    blocks_text = values["blocks_execution"].casefold()
    if blocks_text not in {"true", "false"}:
        return None
    concrete_issue = values["issue"]
    test = values["test"]
    repair_scope = values["repair_scope"]
    minimal_repair = values["minimal_repair"]
    blocks_execution = blocks_text == "true"

    match = re.search(r"suffix_from\s*=\s*([A-Za-z][A-Za-z0-9_.-]*)", repair_scope, re.I)
    if match:
        repair_scope = match.group(1)
    if code in ADVISORY_CODES:
        severity = "advisory"
        blocks_execution = False
    return CritiqueIssue(
        code=code,
        step_id=step_id,
        severity=severity,
        concrete_issue=concrete_issue,
        test_or_counterexample=test,
        repair_scope=repair_scope,
        minimal_repair=minimal_repair,
        blocks_execution=blocks_execution,
    )


def _normalize_issue_code(value: str) -> str:
    code = re.sub(r"[^A-Za-z0-9_]+", "_", str(value or "").strip()).strip("_").upper()
    return code or "UNKNOWN"


def _compact_verified_facts(value: Any) -> list[dict[str, Any]]:
    items = value.items() if isinstance(value, dict) else enumerate(value or [])
    compact: list[dict[str, Any]] = []
    for generated_id, raw in items:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("status") or "verified").casefold() != "verified":
            continue
        if not bool(raw.get("active", True)):
            continue
        compact.append({
            "fact_id": str(raw.get("fact_id") or generated_id),
            "statement": str(raw.get("statement") or raw.get("content") or raw.get("result") or "")[:1200],
            "scope": raw.get("scope", {}),
        })
    return compact[-24:]


def _compact_failures(value: Any) -> list[dict[str, Any]]:
    compact: list[dict[str, Any]] = []
    for raw in list(value or [])[-16:]:
        if not isinstance(raw, dict):
            continue
        compact.append({
            key: raw.get(key)
            for key in (
                "step_id", "failure_type", "reason_type", "reason", "method",
                "method_family", "counterexample", "forbidden_until_replanned",
            )
            if raw.get(key) not in (None, "", [], {})
        })
    return compact


__all__ = [
    "ADVISORY_CODES",
    "BLOCKING_REPAIR_CODES",
    "PLAN_CRITIC_SYSTEM_PROMPT",
    "HARD_REJECT_CODES",
    "STATIC_WARNING_CODE_MAP",
    "CritiqueIssue",
    "PlanCriticResult",
    "build_plan_critic_prompt",
    "normalize_plan_issue_code",
    "parse_plan_critic_response",
]
