"""独立的动态步骤规划器。

本模块刻意不导入或调用求解工作流，只把原题和当前进度转换成可解析的小型计划，供后续
求解器逐步执行。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any, Iterable

from .plan_models import STEP_TASK_TYPES


STEP_PLANNER_SYSTEM_PROMPT = r"""
你是数学解题规划器。请建立一条能给下游 Solver 足够方向的有效求解路线。

把目标拆成有序、可执行的步骤路径。为使路线清晰，可以推荐具体方法、有用引理、候选公式、
构造、不变量、递推或小规模检验，但必须把它们标为等待 Solver 检验的规划假设，而不是
Verified Fact。

每个 Step 必须包含：
- GOAL：本步骤要完成的数学任务。
- INPUT：原题条件、已验证的依赖结果，以及本步骤要检验且已明确标注的候选假设。
- EXPECTED_OUTPUT：Solver 应产出的结果或产物类型；必要时可以写候选形式。
- SUCCESS_CRITERIA：能够观察并判断本步骤完成的证据。
- DEPENDENCIES：本步骤依赖的更早 Step ID；没有依赖时写 none。

可选字段包括 TASK_TYPE、OUTPUT_SCHEMA、METHOD_HINTS、RISK_TAGS、
ROOT_OBLIGATION_ID、REQUIRED、ALLOWED_FACT_IDS、EXPECTED_EVIDENCE、
CLOSURE_TARGETS、METHOD_HYPOTHESES、GOAL_CLAIM、OBLIGATION_TYPE、
LOCAL_ASSUMPTIONS、AVAILABLE_FACT_IDS、BRANCH_ID 和 VERIFIER_PROFILE。

规划规则：
1. 只规划路线，不写完整证明或完整计算。
2. 可以给出候选结论和具体公式，但只能作为待验证目标，不能冒充已验证事实。
3. 优先使用聚焦步骤；只有紧密相关的工作合并后更连贯时才合并，独立要求必须拆开。
4. 不添加仪式化复述或重复验证步骤。
5. 后续 Step 可以使用已验证的依赖结果；未验证候选必须与已验证前提清楚区分。
6. 不得重用失败记录中明确禁止或已失败的方法。
7. DEPENDENCIES 只能引用更早的 Step。
8. 最后一个 Step 必须对应原题最终数学任务，依赖它实际使用的所有更早必需 Step，产出完整
   根答案，并在 CLOSURE_TARGETS 中列出全部剩余根义务。最终整理器只调整表达，不会补做
   缺失的数学推导。

每个 Step 输出一行，格式如下：

Step 1: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | SUCCESS_CRITERIA: ... | DEPENDENCIES: none | TASK_TYPE: prove | OUTPUT_SCHEMA: proof or derivation | RISK_TAGS: quantifier | METHOD_HINTS: ...
Step 2: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | SUCCESS_CRITERIA: ... | DEPENDENCIES: step_1 | TASK_TYPE: derive | OUTPUT_SCHEMA: local result | RISK_TAGS: boundary | METHOD_HINTS: ...

只返回 Step 行。不得输出 JSON、Markdown、审查意见，也不得在 Step 字段之外写完整解答。
""".strip()

@dataclass(frozen=True)
class PlanStep:
    """规划模型生成的一个可执行局部目标。"""

    step_id: str
    goal: str
    root_obligation_id: str = ""
    required: bool = True
    task_type: str = "unknown"
    input: str = ""
    expected_output: str = ""
    output_schema: str = ""
    success_criteria: str = ""
    expected_evidence: list[str] = field(default_factory=list)
    closure_targets: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    method_hints: list[str] = field(default_factory=list)
    method_hypotheses: list[dict[str, Any]] = field(default_factory=list)
    goal_claim: str = ""
    obligation_type: str = ""
    local_assumptions: list[str] = field(default_factory=list)
    available_fact_ids: list[str] = field(default_factory=list)
    allowed_fact_ids: list[str] = field(default_factory=list)
    branch_id: str = ""
    risk_tags: list[str] = field(default_factory=list)
    verifier_profile: str = "llm_judge"
    status: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "goal": self.goal,
            "root_obligation_id": self.root_obligation_id,
            "required": self.required,
            "task_type": self.task_type,
            "input": self.input,
            "expected_output": self.expected_output,
            "output_schema": self.output_schema,
            "success_criteria": self.success_criteria,
            "expected_evidence": list(self.expected_evidence),
            "closure_targets": list(self.closure_targets),
            "dependencies": list(self.dependencies),
            "method_hints": list(self.method_hints),
            "method_hypotheses": list(self.method_hypotheses),
            "goal_claim": self.goal_claim,
            "obligation_type": self.obligation_type,
            "local_assumptions": list(self.local_assumptions),
            "available_fact_ids": list(self.available_fact_ids),
            "allowed_fact_ids": list(self.allowed_fact_ids),
            "branch_id": self.branch_id,
            "risk_tags": list(self.risk_tags),
            "verifier_profile": self.verifier_profile,
            "status": self.status,
        }


@dataclass(frozen=True)
class StepPlan:
    """解析后的规划结果与协议诊断。"""

    steps: list[PlanStep]
    parse_ok: bool
    parse_error: str = ""
    raw_response: str = ""
    mode: str = "initial"
    quality_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "steps": [step.to_dict() for step in self.steps],
            "parse_ok": self.parse_ok,
            "parse_error": self.parse_error,
            "raw_response": self.raw_response,
            "mode": self.mode,
            "quality_warnings": list(self.quality_warnings),
        }


def build_step_planner_prompt(
    *,
    problem: str,
    problem_spec: Any = None,
    completed_steps: Iterable[Any] = (),
    failed_steps: Iterable[Any] = (),
    replan_reason: str = "",
    mode: str = "initial",
) -> str:
    """只组装规划输入，刻意省略执行轨迹。"""

    completed = [_compact_step(item) for item in completed_steps or ()]
    failed = [_compact_failure(item) for item in failed_steps or ()]
    spec = _jsonable(problem_spec or {})
    return (
        f"规划模式：{mode}。\n\n"
        "原始题目：\n"
        f"{str(problem or '').strip()}\n\n"
        "题目规格 ProblemSpec：\n"
        f"{json.dumps(spec, ensure_ascii=False, default=str)}\n\n"
        "已完成且可复用的步骤：\n"
        f"{json.dumps(completed, ensure_ascii=False, default=str)}\n\n"
        "失败或受阻步骤：\n"
        f"{json.dumps(failed, ensure_ascii=False, default=str)}\n\n"
        "重新规划原因：\n"
        f"{str(replan_reason or '').strip() or 'none'}\n\n"
        "严格遵守规划器系统协议。每个步骤输出一行 Step N，各字段用竖线分隔，必须包含 "
        "GOAL、INPUT、EXPECTED_OUTPUT、SUCCESS_CRITERIA、DEPENDENCIES，可选写 "
        "METHOD_HINTS；证明相关可选字段沿用相同标签。条件允许时还应提供 "
        "ROOT_OBLIGATION_ID、TASK_TYPE、ALLOWED_FACT_IDS、OUTPUT_SCHEMA、RISK_TAGS "
        "和 VERIFIER_PROFILE。每个 INPUT 都要为其局部任务提供足够的自包含信息，包括所需定义、"
        "变量、范围、原题条件和已验证依赖结果。不得使用含糊任务描述，也不得输出其他文字。"
        "最终检查：从第一个未解决目标开始，不要复述已给定义；每个 GOAL 保持原子性；不要指定"
        "方法、定理、表示或工具；引用依赖结果时写“step_N 的已验证结果”，不得预言其内容；"
        "EXPECTED_OUTPUT 只写不泄露答案的产物类型，SUCCESS_CRITERIA 只写不泄露答案的验收条件。"
    )


def planner_quality_feedback(error: str) -> str:
    """把规划错误码转换成明确的重新生成指令。"""

    code = str(error or "")
    corrections: list[str] = []
    if "definition_as_step" in code:
        corrections.append(
            "删除所有定义、改写或复述题目已给对象与条件的步骤。把已知事实放入 INPUT，"
            "并从第一个尚未解决的数学目标开始。"
        )
    if (
        "result_leaked" in code
        or "answer_value_leaked" in code
        or "expected_output_reveals_result" in code
    ):
        corrections.append(
            "把每个 EXPECTED_OUTPUT 改写为不泄露答案的产物类型，把每个 SUCCESS_CRITERIA "
            "改写为不泄露答案的验收测试。不得包含具体数值、公式、关系、例子、候选性质，"
            "也不得使用“确定为”等提前给出结果的措辞。"
        )
    if "method_selected" in code or "method_prescribed" in code or "tool_selected" in code:
        corrections.append(
            "从全部字段中删除指定的方法、定理、算法、表示和工具。只陈述局部数学义务，"
            "由求解器自行选择完成方式。"
        )
    if "dependency_input_missing" in code:
        corrections.append(
            "对于每个依赖 step_N，INPUT 必须明确写“step_N 的已验证结果”。不得预言或"
            "转述该未来结果的内容。"
        )
    if "multiple_actions" in code:
        corrections.append(
            "把包含多个操作的 GOAL 拆成独立原子步骤，并用 DEPENDENCIES 连接。"
        )
    if "goal_too_coarse" in code:
        corrections.append(
            "把宽泛目标拆成更小的未解决义务；必要时分离候选发现、局部检查、一般性论证和推论。"
        )
    if "step_too_large" in code or "STEP_TOO_LARGE" in code:
        corrections.append(
            "把标记出的章节级任务拆成每步一个义务，并分离候选发现、局部检查、一般证明和推论。"
        )
    if "unverified_assumption" in code or "UNVERIFIED_CLAIM" in code:
        corrections.append(
            "从 GOAL、INPUT 和 SUCCESS_CRITERIA 中删除所有未验证性质，改成检验或建立该性质的中性任务。"
        )
    if "output_schema_missing" in code:
        corrections.append(
            "补充 OUTPUT_SCHEMA，只描述产物类型和必需字段，绝不能写预期数学值。"
        )
    if "binding_method_hint" in code:
        corrections.append(
            "把 METHOD_HINTS 改写为可选探索建议，删除强制性措辞以及所有具体公式或候选结果。"
        )
    if "expected_output_not_typed" in code:
        corrections.append(
            "把每个 EXPECTED_OUTPUT 改写成清楚的产物类型，例如证明、精确表达式、界、构造、"
            "反例、刻画、模型或验证；不要写出产物的具体内容。"
        )
    if "INVALID_GOAL" in code:
        corrections.append(
            "把标记出的 GOAL 改成一个局部数学义务，必须指出对象和所需操作，但不能直接求完整题目。"
        )
    if "MISSING_DEPENDENCY" in code or "dependency" in code.casefold():
        corrections.append(
            "修复所有标记出的依赖，只列更早的 Step ID，并让 INPUT 明确引用每个依赖的已验证结果；"
            "不得依赖未声明结果。"
        )
    if "CONFLICT_WITH_FACT" in code:
        corrections.append(
            "删除或改写所有与原题条件或已验证事实冲突的断言。不得在 INPUT、EXPECTED_OUTPUT、"
            "SUCCESS_CRITERIA 或 METHOD_HINTS 中直接断言新事实。"
        )
    if "STEP_TOO_LARGE" in code or "multiple obligations" in code.casefold():
        corrections.append(
            "把每个标记步骤拆成更小且可独立检查的义务；构造或发现、局部验证、一般证明和最终推论"
            "彼此独立时必须分开。"
        )
    if "UNVERIFIED_CLAIM" in code:
        corrections.append(
            "删除所有未验证数值、例子、公式或性质断言，只描述产物类型和验收条件，数学内容由求解器产生。"
        )
    if "UNEXECUTABLE" in code:
        corrections.append(
            "明确具体对象、输入条件、局部操作和可独立检查的输出，使标记步骤真正可执行。"
        )
    if "critic_markers_missing" in code or "critic_status_invalid" in code:
        corrections.append(
            "规划审查结果无法解析。只重新生成候选计划，不要添加解释或审查文字。"
        )
    if not corrections:
        corrections.append(
            "重新检查全部必填字段，并严格按照规划协议生成完整的原子步骤计划。"
        )
    return " ".join(corrections)


def parse_step_plan(text: str, *, mode: str = "initial", problem: str = "") -> StepPlan:
    """解析当前步骤行协议并执行规划边界。"""

    raw = str(text or "").strip()
    if not raw:
        return StepPlan([], False, "empty_response", raw, mode)
    line_plan = _parse_simple_steps(raw, mode=mode)
    if line_plan is not None:
        return _apply_plan_quality_gate(line_plan, problem=problem)
    return StepPlan([], False, "planner_protocol_missing", raw, mode)


def _apply_plan_quality_gate(plan: StepPlan, *, problem: str = "") -> StepPlan:
    if not plan.parse_ok:
        return plan
    quality_parts = []
    contract_warnings = validate_plan_contract(plan.steps)
    if contract_warnings:
        quality_parts.extend(contract_warnings)
    quality_error = validate_step_plan_quality(plan.steps, problem=problem)
    if quality_error:
        quality_parts.extend(item for item in quality_error.split(";") if item)
    if not quality_parts:
        return plan
    # 保持抽取与语义审查分离。这些警告会附加到候选计划，供计划审查器检查；
    # 它们不会静默丢弃结构上可解析的候选项。
    return StepPlan(
        plan.steps,
        True,
        "",
        plan.raw_response,
        plan.mode,
        quality_warnings=list(dict.fromkeys(quality_parts)),
    )


def _canonical_step_field(label: str) -> str:
    """规范化当前步骤行协议中的精确字段标签。"""

    normalized = re.sub(r"[^A-Za-z]", "", str(label or "").upper())
    aliases = {
        "STEPID": "STEP_ID",
        "ROOTOBLIGATIONID": "ROOT_OBLIGATION_ID",
        "REQUIRED": "REQUIRED",
        "TASKTYPE": "TASK_TYPE",
        "GOAL": "GOAL",
        "INPUT": "INPUT",
        "EXPECTEDOUTPUT": "EXPECTED_OUTPUT",
        "SUCCESSCRITERIA": "SUCCESS_CRITERIA",
        "EXPECTEDEVIDENCE": "EXPECTED_EVIDENCE",
        "CLOSURETARGETS": "CLOSURE_TARGETS",
        "METHODHYPOTHESES": "METHOD_HYPOTHESES",
        "DEPENDENCIES": "DEPENDENCIES",
        "METHODHINTS": "METHOD_HINTS",
        "GOALCLAIM": "GOAL_CLAIM",
        "OBLIGATIONTYPE": "OBLIGATION_TYPE",
        "LOCALASSUMPTIONS": "LOCAL_ASSUMPTIONS",
        "AVAILABLEFACTIDS": "AVAILABLE_FACT_IDS",
        "ALLOWEDFACTIDS": "ALLOWED_FACT_IDS",
        "BRANCHID": "BRANCH_ID",
        "OUTPUTSCHEMA": "OUTPUT_SCHEMA",
        "RISKTAGS": "RISK_TAGS",
        "VERIFIERPROFILE": "VERIFIER_PROFILE",
    }
    return aliases.get(normalized, "")


def _parse_method_hints(value: str) -> list[str]:
    text = str(value or "").strip()
    if not text or text.casefold() in {"none", "-", "no", "null", "n/a"}:
        return []
    return list(
        dict.fromkeys(
            item.strip()
            for item in re.split(r"[;；]", text)
            if item.strip()
        )
    )


def _proof_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """读取证明步骤和计算步骤共用的义务契约。"""

    available = _split_metadata_list(fields.get("AVAILABLE_FACT_IDS"))
    allowed = _split_metadata_list(fields.get("ALLOWED_FACT_IDS"))
    all_allowed = list(dict.fromkeys([*available, *allowed]))
    task_type = str(fields.get("TASK_TYPE") or "unknown").strip().lower()
    if task_type not in STEP_TASK_TYPES:
        task_type = "unknown"

    return {
        "root_obligation_id": str(fields.get("ROOT_OBLIGATION_ID") or "root_1").strip(),
        "required": _parse_bool(fields.get("REQUIRED"), default=True),
        "task_type": task_type,
        "goal_claim": str(fields.get("GOAL_CLAIM") or "").strip(),
        "obligation_type": str(fields.get("OBLIGATION_TYPE") or "").strip().lower(),
        "local_assumptions": _split_metadata_list(fields.get("LOCAL_ASSUMPTIONS")),
        "expected_evidence": _split_metadata_list(fields.get("EXPECTED_EVIDENCE")),
        "closure_targets": _split_metadata_list(fields.get("CLOSURE_TARGETS")),
        "available_fact_ids": available,
        "allowed_fact_ids": all_allowed,
        "method_hypotheses": _parse_method_hypotheses(fields.get("METHOD_HYPOTHESES")),
        "branch_id": str(fields.get("BRANCH_ID") or "").strip(),
        "output_schema": str(
            fields.get("OUTPUT_SCHEMA")
            or fields.get("EXPECTED_OUTPUT")
            or ""
        ).strip(),
        "risk_tags": _split_metadata_list(fields.get("RISK_TAGS")),
        "verifier_profile": str(
            fields.get("VERIFIER_PROFILE") or "llm_judge"
        ).strip().lower(),
    }


def _split_metadata_list(value: Any) -> list[str]:
    def is_empty_marker(item: Any) -> bool:
        compact = re.sub(r"\s+", "", str(item or "")).casefold()
        return not compact or compact in {"[]", "{}", "()"}

    if isinstance(value, (list, tuple, set)):
        return list(dict.fromkeys(
            str(item).strip()
            for item in value
            if not is_empty_marker(item)
        ))
    text = str(value or "").strip()
    if not text or text.casefold() in {"none", "-", "null", "n/a"}:
        return []
    # 行协议通常用集合字面量表示空的可选字段。它表示“没有条目”，而不是名为“[]”的事实标识。
    if is_empty_marker(text):
        return []
    return list(dict.fromkeys(
        item.strip()
        for item in re.split(r"[;,|\n\r]+", text)
        if item.strip()
    ))


def _parse_bool(value: Any, *, default: bool = False) -> bool:
    text = str(value or "").strip().casefold()
    if not text:
        return default
    if text in {"true", "1", "yes", "required", "必做"}:
        return True
    if text in {"false", "0", "no", "optional", "可选"}:
        return False
    return default


def _parse_method_hypotheses(value: Any) -> list[dict[str, Any]]:
    """保持方法建议显式且未验证。"""

    items = _split_metadata_list(value)
    return [
        {"method_family": item, "status": "unverified"}
        for item in items
    ]


def _validate_dependency_order(steps: list[PlanStep], *, mode: str = "initial") -> str:
    if mode == "replan":
    # 后缀重新规划可以点名前一计划中已完成的步骤。计划编译会把这些引用解析为持久事实标识，
    # 然后确定性校验新的局部有向无环图。
        return ""
    known: set[str] = set()
    for step in steps:
        for dependency in step.dependencies:
            if dependency not in known:
                return f"invalid_dependency:{step.step_id}:{dependency}"
        known.add(step.step_id)
    return ""


def _parse_simple_steps(text: str, *, mode: str) -> StepPlan | None:
    """解析步骤编号范围，再按标签位置切分字段。

    这是主要规划器协议，不要求整行匹配僵硬模式：每个步骤从 ``Step N:`` 开始，
    延续到下一个 ``Step N:``。在此范围内，只在行首或输入字段等明确字段边界
    识别字段。
    """

    raw = str(text or "").strip()
    if not raw:
        return None
    step_matches = list(
        re.finditer(
            r"(?im)^(?:[-*]\s*)?Step\s+(\d+)\s*[:：]\s*",
            raw,
        )
    )
    if not step_matches:
        return None

    steps: list[PlanStep] = []
    for index, match in enumerate(step_matches):
        actual_number = int(match.group(1))
        expected_number = index + 1
        if mode != "repair" and actual_number != expected_number:
            return StepPlan([], False, "step_numbers_must_be_contiguous", raw, mode)

        end = step_matches[index + 1].start() if index + 1 < len(step_matches) else len(raw)
        body = raw[match.end():end].strip()
        if _has_non_field_continuation_text(body):
            return StepPlan([], False, "simple_plan_extra_text", raw, mode)
        fields = _parse_inline_step_fields(body)
        if fields is None:
            return StepPlan([], False, "simple_step_fields_missing", raw, mode)
        if _dependency_field_has_extra_text(fields["DEPENDENCIES"]):
            return StepPlan([], False, "simple_plan_extra_text", raw, mode)

        step = PlanStep(
            step_id=f"step_{actual_number}",
            goal=fields["GOAL"],
            input=fields["INPUT"],
            expected_output=fields["EXPECTED_OUTPUT"],
            success_criteria=fields["SUCCESS_CRITERIA"],
            dependencies=_parse_dependencies(fields["DEPENDENCIES"]),
            method_hints=_parse_method_hints(fields.get("METHOD_HINTS", "")),
            **_proof_fields(fields),
        )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, raw, mode)
        steps.append(step)

    dependency_error = _validate_dependency_order(steps, mode=mode)
    if dependency_error and mode != "repair":
        return StepPlan([], False, dependency_error, raw, mode)
    return StepPlan(steps, True, "", raw, mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """按关键字位置抽取目标、输入、成功标准与依赖字段。"""

    text = str(value or "").strip()
    if not text:
        return None
    matches = list(
        re.finditer(
            r"(?im)(?:^|[|\n\r])\s*(?P<label>[A-Za-z][A-Za-z _-]*)\s*[:：]\s*",
            text,
        )
    )
    if not matches:
        return None

    fields: dict[str, str] = {}
    for index, match in enumerate(matches):
        key = _canonical_step_field(match.group("label"))
        if not key:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        item = text[match.end():end].strip()
        item = re.sub(r"^\|+\s*", "", item).strip()
        item = re.sub(r"\s*\|+$", "", item).strip()
        if item and key not in fields:
            fields[key] = item

    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _parse_dependencies(value: str) -> list[str]:
    """从依赖文本中抽取规范的前序步骤引用。"""

    text = str(value or "").strip()
    if not text or text.casefold() in {"none", "-", "no", "null", "n/a", "无", "无依赖"}:
        return []
    references = re.findall(r"\bstep(?:[\s_-]*)(\d+)\b", text, flags=re.IGNORECASE)
    result: list[str] = []
    for number in references:
        step_id = f"step_{int(number)}"
        if step_id not in result:
            result.append(step_id)
    return result


def _dependency_field_has_extra_text(value: str) -> bool:
    """检测依赖字段后被意外捕获的尾随文字。"""

    text = str(value or "").strip()
    if not text:
        return False
    if "\n" not in text and "\r" not in text:
        return False
    first_line, *rest = text.splitlines()
    tail = " ".join(line.strip() for line in rest if line.strip())
    if not tail:
        return False
    if first_line.strip().casefold() in {"none", "-", "no", "null", "n/a", "无", "无依赖"}:
        return True
    return not bool(re.search(r"\bstep(?:[\s_-]*)(\d+)\b", tail, flags=re.IGNORECASE))


def _has_non_field_continuation_text(body: str) -> bool:
    """拒绝多行步骤正文后的自由文本，同时保留字段续行。"""

    lines = [line.strip() for line in str(body or "").splitlines() if line.strip()]
    if len(lines) <= 1:
        return False
    continuation_pattern = re.compile(
        r"^\|?\s*(?:GOAL|INPUT|EXPECTED_OUTPUT|SUCCESS_CRITERIA|DEPENDENCIES|METHOD_HINTS|"
        r"ROOT_OBLIGATION_ID|REQUIRED|TASK_TYPE|ALLOWED_FACT_IDS|OUTPUT_SCHEMA|RISK_TAGS|"
        r"VERIFIER_PROFILE|GOAL_CLAIM|OBLIGATION_TYPE|LOCAL_ASSUMPTIONS|AVAILABLE_FACT_IDS|"
        r"EXPECTED_EVIDENCE|CLOSURE_TARGETS|METHOD_HYPOTHESES|BRANCH_ID)\s*[:??]",
        flags=re.IGNORECASE,
    )
    for line in lines[1:]:
        if not continuation_pattern.match(line):
            return True
    return False


def _compact_step(value: Any) -> dict[str, Any]:
    data = value.to_dict() if hasattr(value, "to_dict") else value
    if not isinstance(data, dict):
        return {"result": str(value)}
    return {
        key: data.get(key, "")
        for key in (
            "step_id", "root_obligation_id", "task_type", "goal", "input",
            "expected_output", "output_schema", "result", "status",
            "allowed_fact_ids", "risk_tags", "verifier_profile",
        )
        if data.get(key, "") not in (None, "")
    }


def _compact_failure(value: Any) -> dict[str, Any]:
    data = value.to_dict() if hasattr(value, "to_dict") else value
    if not isinstance(data, dict):
        return {"failure": str(value)}
    return {
        key: data.get(key, "")
        for key in ("step_id", "goal", "error", "error_type", "retryable")
        if data.get(key, "") not in (None, "")
    }


def _jsonable(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "__dict__") and not isinstance(value, type):
        return dict(value.__dict__)
    return value


# 这些短语可用于向人工发出警告，但不能为求解器定义可执行子问题。此检查刻意针对
# 只有模糊措辞的情况；具体目标仍可包含“确定”或“验证”等词。
_VAGUE_ONLY_PATTERNS = (
    r"^(?:analyze|analyse|study|discuss|explore|investigate|research)\s+the\s+problem\.?$",
    r"^(?:analyze|analyse|study|discuss|explore|investigate|research)\s+(?:the\s+)?(?:properties|relationship|pattern|effect|impact)\.?$",
    r"^(?:establish|build|construct|derive)\s+(?:a|the)\s+(?:model|relationship|pattern)\.?$",
    r"^(?:solve|verify|check)\s+(?:the|this|the\s+whole)\s+problem\.?$",
    r"^(?:analyze|study|discuss|research|verify|check|determine)\s*[\u5206\u6790\u7814\u7a76\u8ba8\u8bba\u9a8c\u8bc1\u68c0\u67e5\u786e\u5b9a\u5efa\u7acb\u6784\u5efa\u63a8\u5bfc\u5173\u7cfb\u6027\u8d28\u89c4\u5f8b\u5f71\u54cd\u95ee\u9898\u6a21\u578b]+[.!?。！？]*$",
    r"^(?:\u5206\u6790|\u7814\u7a76|\u8ba8\u8bba|\u63a2\u8ba8|\u9a8c\u8bc1|\u68c0\u67e5)(?:[^。！？.!?]{0,12})(?:\u5f71\u54cd|\u89c4\u5f8b|\u6027\u8d28|\u5173\u7cfb|\u6a21\u578b|\u7ed3\u679c)[.!?。！？]*$",
    r"^(?:\u5206\u6790|\u7814\u7a76|\u8ba8\u8bba|\u63a2\u8ba8|\u9a8c\u8bc1|\u68c0\u67e5|\u5efa\u7acb|\u6784\u5efa|\u63a8\u5bfc|\u6c42\u89e3)(?:\u9898\u76ee|\u95ee\u9898|\u6027\u8d28|\u5173\u7cfb|\u89c4\u5f8b|\u5f71\u54cd|\u6a21\u578b|\u7ed3\u679c|\u6761\u4ef6|\u8868\u8fbe\u5f0f)[.!?。！？]*$",
    r"^(?:\u5206\u6790|\u7814\u7a76|\u8ba8\u8bba|\u63a2\u8ba8|\u9a8c\u8bc1|\u68c0\u67e5)\u3002?$",
)

_GENERIC_INPUTS = {
    "the problem",
    "this problem",
    "the above information",
    "given information",
    "题目条件",
    "以上信息",
    "原题",
}

_GENERIC_OUTPUTS = {
    "a result",
    "the result",
    "correct result",
    "a correct result",
    "a conclusion",
    "local mathematical conclusion",
    "the correct expression",
    "a correct counting expression",
    "结果",
    "结论",
    "正确结果",
    "正确表达式",
}


_PLANNER_TOOL_PATTERN = re.compile(
    r"\b(?:python|calculator|computer\s+(?:search|algebra)|brute[ -]?force|"
    r"solve_code_agent|solve_local_goal|sympy|sage|mathematica|mcp)\b",
    flags=re.IGNORECASE,
)
_PLANNER_METHOD_PATTERN = re.compile(
    r"\b(?:rank|determinant|eigenvalues?|generating\s+function|polya\s+urn|"
    r"induction|potential\s+function|invariant|inclusion[- ]exclusion|"
    r"burnside(?:'s)?\s+lemma|hall(?:'s)?\s+theorem|matrix[- ]tree\s+theorem|"
    r"pigeonhole\s+principle|dynamic\s+programming|fourier\s+transform|"
    r"spectral\s+(?:analysis|properties)|eigenvalue\s+(?:analysis|method)|"
    r"cauchy[- ]schwarz|jensen(?:'s)?\s+inequality)\b",
    flags=re.IGNORECASE,
)
_METHOD_DIRECTIVE_PATTERN = re.compile(
    r"^\s*(?:use|apply|invoke)\b|\busing\s+(?:phi|Φ)\b",
    flags=re.IGNORECASE,
)
_BOUND_METHOD_PATTERN = re.compile(
    r"\b(?:define|let|set|take|use|apply|invoke|consider)\s+"
    r"(?:the\s+)?(?:candidate\s+)?(?:potential|ranking|invariant|binary|"
    r"encoding|representation|function|quantity)\b[^|\n]{0,160}"
    r"(?:=|\bmust\s+decrease\b|\bstrictly\s+decrease\b)",
    flags=re.IGNORECASE,
)
_NAMED_PROPERTY_PATTERN = re.compile(
    r"\b(?:number|count|sum|value|quantity)\s+of\s+.{1,80}?\s+"
    r"(?:strictly\s+)?(?:decreases|increases|remains\s+constant|is\s+invariant)\b",
    flags=re.IGNORECASE,
)
_ANSWER_VALUE_PATTERN = re.compile(
    r"\b(?:answer|value|integer|number|count)\s*(?:is|equals|:|=)\s*"
    r"[-+]?\d+(?:\.\d+)?\b",
    flags=re.IGNORECASE,
)
_RESULT_ASSERTION_PATTERN = re.compile(
    r"\b(?:defined|determined|identified|established|computed|expressed|"
    r"assigned|shown|proved|stated|confirmed)\s+as\s+(?:uniform\b|\{|[-+]?\d|"
    r"[^|\n]{0,80}[=/])|"
    r"(?:^|\s)[A-Za-z][A-Za-z0-9_]*(?:\([^)]*\))?\s*=|"
    r"\b\d+\s*/\s*\d+\b|"
    r"\b(?:upper\s+bound|lower\s+bound|maximum|minimum|maximal\s+length)\s+"
    r"(?:of|is|equals)\s+[-+]?\d+\b|"
    r"\b(?:is|are|equals)\s+(?:uniform\b|(?:a\s+)?power\s+of\s+\d+)|"
    r"\b(?:maximal\s+length|maximum|minimum|answer|value)\s+is\s+exactly\s+\d+|"
    r"\bmaximal\s+length\b[^|\n]{0,80}\bis\s+\d+\b|"
    r"\bsequence\s+of\s+\d+\s+consecutive\b|"
    r"\b[A-Za-z][A-Za-z0-9_]*\s*/\s*\d+\b|"
    r"\bdivisible\s+by\s+\d+\b|\bmod(?:ulo)?\s+\d+\b",
    flags=re.IGNORECASE,
)
_GOAL_ACTION_PATTERN = re.compile(
    r"\b(?:find|identify|choose|construct|test|check|verify|prove|show|"
    r"establish|deduce|derive|compute|calculate|determine|classify|count|"
    r"enumerate|bound|evaluate|simplify)\b",
    flags=re.IGNORECASE,
)
_RESTATEMENT_GOAL_PATTERN = re.compile(
    r"^(?:define|restate|rewrite)\s+(?:the\s+)?",
    flags=re.IGNORECASE,
)


def validate_step_plan_quality(steps: Iterable[PlanStep], *, problem: str = "") -> str:
    """不执行求解，直接返回供计划审查器使用的静态契约警告。"""

    issues: list[str] = []
    del problem
    for step in steps:
        goal = " ".join(str(step.goal or "").split())
        expected_output = " ".join(str(step.expected_output or "").split())
        criteria = " ".join(str(step.success_criteria or "").split())
        artifact_contract = f"{goal}\n{expected_output}\n{criteria}"
        if _ANSWER_VALUE_PATTERN.search(artifact_contract):
            issues.append(f"invalid_plan_quality:answer_value_leaked:{step.step_id}")
        verification_test_literals = (
            str(step.task_type or "").casefold() == "verify"
            and bool(re.search(r"\b(?:small|test|edge|enumerat|example)\b", artifact_contract, re.I))
        )
        if _RESULT_ASSERTION_PATTERN.search(artifact_contract) and not verification_test_literals:
            issues.append(f"invalid_plan_quality:result_leaked:{step.step_id}")
        if _is_oversized_step(goal):
            issues.append(f"invalid_plan_quality:step_too_large:{step.step_id}")
        if _contains_unverified_assumption(artifact_contract):
            issues.append(
                f"invalid_plan_quality:unverified_assumption:{step.step_id}"
            )
        method_hint_text = " ".join(str(item or "") for item in step.method_hints)
        if (
            _BOUND_METHOD_PATTERN.search(goal)
            or _BOUND_METHOD_PATTERN.search(criteria)
            or re.search(r"\bmust\s+(?:use|apply|invoke)\b", method_hint_text, re.I)
        ):
            issues.append(f"invalid_plan_quality:binding_method_hint:{step.step_id}")
        # 依赖标识由 validate_plan_contract 进行结构检查。不要仅因模型未在自然语言输入中
        # 重复每个依赖，就拒绝原本可执行的计划；执行器会在上下文中提供已验证依赖结果。
        if not str(step.output_schema or "").strip():
            issues.append(f"invalid_plan_quality:output_schema_missing:{step.step_id}")
    return ";".join(dict.fromkeys(issues))


def validate_plan_contract(
    steps: Iterable[PlanStep | dict[str, Any]],
    *,
    verified_fact_ids: Iterable[str] | None = None,
) -> list[str]:
    """执行确定性计划契约检查，但不判断数学内容。"""

    items = list(steps)
    issues: list[str] = []
    ids: list[str] = []
    known_facts = (
        {str(item).strip() for item in verified_fact_ids if str(item).strip()}
        if verified_fact_ids is not None
        else None
    )
    for index, raw in enumerate(items, start=1):
        data = raw.to_dict() if hasattr(raw, "to_dict") else raw
        if not isinstance(data, dict):
            issues.append(f"invalid_plan_contract:step_not_object:{index}")
            continue
        step_id = str(data.get("step_id") or data.get("id") or "").strip()
        ids.append(step_id)
        if not step_id:
            issues.append(f"invalid_plan_contract:missing_step_id:{index}")
        if not str(data.get("root_obligation_id") or "").strip():
            issues.append(f"invalid_plan_contract:root_obligation_missing:{step_id or index}")
        if not str(data.get("task_type") or "unknown").strip():
            issues.append(f"invalid_plan_contract:task_type_missing:{step_id or index}")
        if not str(data.get("output_schema") or data.get("expected_output") or "").strip():
            issues.append(f"invalid_plan_contract:output_schema_missing:{step_id or index}")
        if not str(data.get("verifier_profile") or "").strip():
            issues.append(f"invalid_plan_contract:verifier_profile_missing:{step_id or index}")
        allowed = list(data.get("allowed_fact_ids") or data.get("available_fact_ids") or [])
        unavailable = [
            str(fact_id)
            for fact_id in allowed
            if known_facts is not None and str(fact_id) not in known_facts
        ]
        if unavailable:
            issues.append(
                f"invalid_fact_scope:{step_id or index}:{','.join(unavailable)}"
            )
    duplicates = {step_id for step_id in ids if step_id and ids.count(step_id) > 1}
    for step_id in sorted(duplicates):
        issues.append(f"invalid_plan_contract:duplicate_step_id:{step_id}")
    positions = {step_id: index for index, step_id in enumerate(ids)}
    for index, raw in enumerate(items):
        data = raw.to_dict() if hasattr(raw, "to_dict") else raw
        if not isinstance(data, dict):
            continue
        step_id = str(data.get("step_id") or data.get("id") or "").strip()
        for dependency in list(data.get("dependencies", []) or []):
            dependency = str(dependency).strip()
            if dependency not in positions:
                issues.append(f"invalid_dependency:{step_id}:{dependency}")
            elif positions[dependency] >= index:
                issues.append(f"dependency_not_earlier:{step_id}:{dependency}")
    return list(dict.fromkeys(issues))


def plan_fingerprint(plan: Any) -> str:
    """对计划的数学契约生成哈希，忽略版本元数据。

    此哈希只用于检测文字上重新生成、实质却相同的重新规划，不判断任一计划是否正确。
    """

    if hasattr(plan, "to_dict"):
        plan = plan.to_dict()
    raw_steps = plan.get("steps", []) if isinstance(plan, dict) else plan
    if isinstance(raw_steps, dict):
        raw_steps = list(raw_steps.values())
    if not isinstance(raw_steps, list):
        raw_steps = []

    def compact(value: Any) -> str:
        return " ".join(str(value or "").casefold().split())

    contracts: list[dict[str, Any]] = []
    for raw in raw_steps:
        if hasattr(raw, "to_dict"):
            raw = raw.to_dict()
        if not isinstance(raw, dict):
            continue
        hypotheses = raw.get("method_hypotheses") or raw.get("method_hints") or []
        normalized_hypotheses: list[str] = []
        for item in hypotheses if isinstance(hypotheses, list) else [hypotheses]:
            if isinstance(item, dict):
                item = item.get("method_family") or item.get("family") or item.get("method") or ""
            normalized_hypotheses.append(compact(item))
        contracts.append(
            {
                "root_obligation_id": compact(raw.get("root_obligation_id")),
                "task_type": compact(raw.get("task_type")),
                "goal": compact(raw.get("goal") or raw.get("goal_claim")),
                "input": compact(raw.get("input")),
                "dependencies": sorted(compact(item) for item in (raw.get("dependencies") or [])),
                "allowed_fact_ids": sorted(compact(item) for item in (raw.get("allowed_fact_ids") or [])),
                "output_schema": compact(raw.get("output_schema") or raw.get("expected_output")),
                "success_criteria": sorted(compact(item) for item in (raw.get("success_criteria") or [])),
                "closure_targets": sorted(compact(item) for item in (raw.get("closure_targets") or [])),
                "method_hypotheses": sorted(normalized_hypotheses),
            }
        )
    payload = json.dumps(contracts, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _is_oversized_step(goal: str) -> bool:
    text = " ".join(str(goal or "").casefold().split())
    if re.search(
        r"\b(?:solve|complete|finish)\s+(?:the\s+)?(?:whole\s+|entire\s+)?problem\b|"
        r"\bcomplete\s+(?:the\s+)?(?:proof|solution)\b|"
        r"\bprove\s+the\s+(?:whole\s+)?theorem\b",
        text,
    ):
        return True
    operations = re.findall(
        r"\b(?:and|then|followed by)\b|\b(?:prove|compute|construct|verify|classify|bound)\b",
        text,
    )
    return len(operations) >= 3


def _contains_unverified_assumption(text: str) -> bool:
    normalized = " ".join(str(text or "").casefold().split())
    return bool(
        re.search(
            r"\b(?:must use|using|apply)\s+(?:phi|\w+\s+function|a\s+potential|an?\s+invariant)\b|"
            r"\b(?:assume|assumes|assuming)\s+[^.]{0,100}\b(?:decreases|increases|is invariant|equals|is exactly)\b|"
            r"\b(?:triangle|edge|state|quantity|sum|count)\s+(?:number\s+)?(?:strictly\s+)?(?:decreases|increases|is invariant)\b",
            normalized,
            flags=re.IGNORECASE,
        )
    )


def _references_verified_dependencies(input_text: str, dependencies: list[str]) -> bool:
    normalized = " ".join(str(input_text or "").casefold().split())
    return all(
        re.search(
            rf"\b(?:verified\s+result|verified\s+fact|fact)\s+of\s+{re.escape(dep.casefold())}\b",
            normalized,
        )
        or dep.casefold() in normalized
        for dep in dependencies
    )


def validate_plan_step(step: PlanStep | dict[str, Any]) -> str:
    """规划步骤不可执行时返回协议错误。

    此检查刻意保持保守：它不会尝试证明步骤在数学上正确，只阻止规划器向求解器交付
    说明不足或多重用途的指令。
    """

    data = step.to_dict() if hasattr(step, "to_dict") else step
    if not isinstance(data, dict):
        return "invalid_step:not_an_object"
    step_id = str(data.get("step_id") or "").strip()
    goal = str(data.get("goal") or "").strip()
    input_text = str(data.get("input") or "").strip()
    expected_output = str(data.get("expected_output") or "").strip()
    criteria = str(data.get("success_criteria") or "").strip()
    if not step_id:
        return "invalid_step:missing_step_id"
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", step_id):
        return f"invalid_step:bad_step_id:{step_id}"
    if not goal or not input_text or not expected_output or not criteria:
        return f"invalid_step:missing_required_field:{step_id}"
    # 保持协议边界宽容。当输入和成功标准使任务具体时，“提出假设”等措辞仍可描述有用的
    # 局部任务。语义质量交由下游处理。泛化措辞、答案泄露、模糊动作和方法选择属于计划质量
    # 问题，应由计划审查器处理；若在此拦截，独立审查器将看不到必须审计的候选计划。
    return ""


def _matches_vague_only(value: str) -> bool:
    text = " ".join(str(value or "").strip().split())
    lowered = text.casefold()
    return any(re.fullmatch(pattern, lowered, re.IGNORECASE) or re.fullmatch(pattern, text) for pattern in _VAGUE_ONLY_PATTERNS)


def _has_concrete_reference(value: str) -> bool:
    text = str(value or "")
    return bool(
        re.search(r"\d", text)
        or re.search(r"[A-Za-z](?:[_A-Za-z0-9]*)", text)
        or re.search(r"[=<>+*/^()\[\]{}∈∑∫≤≥≠]", text)
        or re.search(r"(?:step[_ -]?\d+|具体|表达式|公式|条件|变量|集合|矩阵|图|序列|递推|不等式)", text, re.IGNORECASE)
    )


def _has_explicit_action(value: str) -> bool:
    text = str(value or "").casefold()
    action_words = (
        "correct", "fix", "repair", "refine", "align", "rewrite",
        "compute", "calculate", "evaluate", "simplify", "reduce", "derive",
        "prove", "show", "find",
        "justify",
        "extract", "provide", "recognize", "recognise",
        "solve", "count", "enumerate", "search", "list", "inspect", "conjecture",
        "conclude", "summarize", "summarise",
        "state", "construct", "determine", "establish", "define", "identify",
        "express", "formulate", "characterize", "obtain",
        "analyze", "analyse", "verify", "check", "use", "apply", "classify",
        "compare", "bound", "计算", "求", "求解",
        "推导", "证明", "说明", "求出", "构造", "确定", "定义", "识别", "表示",
        "表述", "刻画", "得到", "分析", "验证", "检查", "使用", "应用", "分类", "比较",
    )
    return any(word in text for word in action_words)


def _has_concrete_success_criteria(value: str) -> bool:
    text = str(value or "")
    if _matches_vague_only(text):
        return False
    return bool(
        re.search(r"\d", text)
        or re.search(r"[A-Za-z](?:[_A-Za-z0-9]*)", text)
        or re.search(r"[=<>+*/^()\[\]{}∈∑∫≤≥≠]", text)
        or re.search(r"(?:formula|expression|value|integer|number|bound|condition|lemma|identity|set|count|result|proof|argument|derivation|justification|property|existence|uniqueness|termination|classification|公式|表达式|数值|整数|数|界|条件|引理|恒等式|集合|计数|结论)", text, re.IGNORECASE)
    )


def _has_artifact_type(value: str) -> bool:
    return bool(
        re.search(
            r"(?:proof|argument|derivation|justification|expression|formula|value|"
            r"number|integer|probability|bound|condition|criterion|classification|"
            r"characterization|construction|example|counterexample|witness|lemma|"
            r"identity|set|list|table|algorithm|result|description|model|formulation|"
            r"verification|check|answer|statement|distribution|representation|properties|rank|"
            r"证明|表达式|公式|数值|界|条件|"
            r"分类|构造|反例|引理|恒等式|集合|列表|结果)",
            str(value or ""),
            flags=re.IGNORECASE,
        )
    )


__all__ = [
    "STEP_PLANNER_SYSTEM_PROMPT",
    "PlanStep",
    "StepPlan",
    "build_step_planner_prompt",
    "parse_step_plan",
    "planner_quality_feedback",
    "validate_plan_step",
    "validate_plan_contract",
    "validate_step_plan_quality",
    "plan_fingerprint",
]
