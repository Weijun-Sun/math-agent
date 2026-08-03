"""Standalone dynamic step planner.

This module deliberately does not import or call the solving workflow. It turns
the original problem and current progress into a small, parseable plan that a
later solver can execute one step at a time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Callable, Iterable


STEP_PLANNER_SYSTEM_PROMPT = r"""
You are a mathematical step planner.

Produce one candidate solution path. The path may be wrong and will be
checked later. Do not solve the problem, calculate, prove, verify, explain,
or state any mathematical conclusion.

Every step must be an executable local task that another model can complete
without guessing. A step is invalid if it only says "analyze", "study",
"discuss", "solve the problem", or "verify" without naming the exact object,
formula, conditions, and requested local output.

The four fields are mandatory and have different jobs:
- GOAL names exactly one operation on one mathematical object.
- INPUT lists the concrete expressions, variables, bounds, conditions, or
  accepted step results needed by that operation.
- EXPECTED_OUTPUT names the one locally checkable formula, value, bound,
  condition, or lemma that must be returned.
- DEPENDENCIES lists only earlier step IDs, or "none".

Do not use vague goals such as "analyze the problem", "study the properties",
"establish a relationship", "build a model", "derive the pattern", or
"verify the result". Replace them with the exact object and requested output.
Do not use placeholders such as "the above information", "a result", or
"the correct expression". If a field cannot be made concrete, omit the path
by returning no steps rather than inventing a vague step.

Every step must explicitly provide one bounded GOAL, the exact INPUT facts or
expressions, the EXPECTED_OUTPUT, and DEPENDENCIES.

Output one line per step using exactly this format:

Step 1: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | DEPENDENCIES: none
Step 2: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | DEPENDENCIES: step_1
Step 3: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | DEPENDENCIES: step_2
.......

Valid example:
Step 1: GOAL: Compute the determinant D of the matrix A | INPUT: A=[[1,2],[3,4]] | EXPECTED_OUTPUT: The exact integer value of D | DEPENDENCIES: none
Invalid example: Step 1: Analyze the problem

Do not output any other text. Do not output JSON, Markdown, a final answer,
proof, calculation, or a complete solution.
""".strip()

PLAN_BEGIN = "[[PLAN_BEGIN]]"
PLAN_END = "[[PLAN_END]]"
STEP_BEGIN = "[[STEP_BEGIN]]"
STEP_END = "[[STEP_END]]"


@dataclass(frozen=True)
class PlanStep:
    """One executable local objective produced by the planning model."""

    step_id: str
    goal: str
    input: str = ""
    expected_output: str = ""
    dependencies: list[str] = field(default_factory=list)
    status: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "goal": self.goal,
            "input": self.input,
            "expected_output": self.expected_output,
            "dependencies": list(self.dependencies),
            "status": self.status,
        }


@dataclass(frozen=True)
class StepPlan:
    """Parsed planner result and protocol diagnostics."""

    steps: list[PlanStep]
    parse_ok: bool
    parse_error: str = ""
    raw_response: str = ""
    mode: str = "initial"

    def to_dict(self) -> dict[str, Any]:
        return {
            "steps": [step.to_dict() for step in self.steps],
            "parse_ok": self.parse_ok,
            "parse_error": self.parse_error,
            "raw_response": self.raw_response,
            "mode": self.mode,
        }


class StepPlanningLLM:
    """Call a supplied model agent without entering the solving workflow.

    ``llm`` is expected to be an existing OpenAI-compatible model wrapper, such
    as ``OpenAIModelAgent``. The wrapper only needs to accept a user string and
    return either a response object with ``content`` or a plain string.
    """

    def __init__(
        self,
        llm: Callable[..., Any],
        *,
        max_tokens: int = 4096,
        enable_thinking: bool = False,
    ) -> None:
        self.llm = llm
        self.max_tokens = max(256, int(max_tokens))
        self.enable_thinking = bool(enable_thinking)

    def __call__(
        self,
        *,
        problem: str,
        problem_spec: Any = None,
        completed_steps: Iterable[Any] = (),
        failed_steps: Iterable[Any] = (),
        replan_reason: str = "",
        mode: str = "initial",
    ) -> StepPlan:
        prompt = build_step_planner_prompt(
            problem=problem,
            problem_spec=problem_spec,
            completed_steps=completed_steps,
            failed_steps=failed_steps,
            replan_reason=replan_reason,
            mode=mode,
        )
        response = self.llm(
            prompt,
            temperature=0.0,
            max_tokens=self.max_tokens,
            thinking_mode=self.enable_thinking,
        )
        content = response if isinstance(response, str) else getattr(response, "content", "")
        return parse_step_plan(str(content or ""), mode=mode)


def build_step_planner_prompt(
    *,
    problem: str,
    problem_spec: Any = None,
    completed_steps: Iterable[Any] = (),
    failed_steps: Iterable[Any] = (),
    replan_reason: str = "",
    mode: str = "initial",
) -> str:
    """Assemble only planning inputs; execution trace is intentionally omitted."""

    completed = [_compact_step(item) for item in completed_steps or ()]
    failed = [_compact_failure(item) for item in failed_steps or ()]
    spec = _jsonable(problem_spec or {})
    return (
        f"Planning mode: {mode}.\n\n"
        "Original problem:\n"
        f"{str(problem or '').strip()}\n\n"
        "ProblemSpec:\n"
        f"{json.dumps(spec, ensure_ascii=False, default=str)}\n\n"
        "Completed reusable steps:\n"
        f"{json.dumps(completed, ensure_ascii=False, default=str)}\n\n"
        "Failed or blocked steps:\n"
        f"{json.dumps(failed, ensure_ascii=False, default=str)}\n\n"
        "Reason for replanning:\n"
        f"{str(replan_reason or '').strip() or 'none'}\n\n"
        "Follow the planner system contract exactly. Output only structured Step N lines. "
        "Every line must contain GOAL, INPUT, EXPECTED_OUTPUT, and DEPENDENCIES. "
        "Do not use vague task descriptions or output any other text."
    )


def parse_step_plan(text: str, *, mode: str = "initial") -> StepPlan:
    """Parse a marker response without accepting free-form solver prose."""

    raw = str(text or "").strip()
    if not raw:
        return StepPlan([], False, "empty_response", raw, mode)
    simple_plan = _parse_simple_steps(raw, mode=mode)
    if simple_plan is not None:
        return simple_plan
    start = raw.find(PLAN_BEGIN)
    end = raw.find(PLAN_END, start + len(PLAN_BEGIN)) if start >= 0 else -1
    if start < 0 or end < 0:
        return StepPlan([], False, "plan_markers_missing", raw, mode)

    body = raw[start + len(PLAN_BEGIN) : end]
    blocks = re.findall(
        rf"{re.escape(STEP_BEGIN)}\s*(.*?){re.escape(STEP_END)}",
        body,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not blocks:
        return StepPlan([], False, "step_markers_missing", raw, mode)

    steps: list[PlanStep] = []
    seen: set[str] = set()
    required = ("STEP_ID", "GOAL", "INPUT", "EXPECTED_OUTPUT")
    for block in blocks:
        fields = _parse_fields(block)
        missing = [name for name in required if not fields.get(name, "").strip()]
        if missing:
            return StepPlan([], False, f"missing_fields:{','.join(missing)}", raw, mode)
        step_id = fields["STEP_ID"].strip()
        if step_id in seen:
            return StepPlan([], False, f"duplicate_step_id:{step_id}", raw, mode)
        seen.add(step_id)
        step = PlanStep(
                step_id=step_id,
                goal=fields["GOAL"].strip(),
                input=fields["INPUT"].strip(),
                expected_output=fields["EXPECTED_OUTPUT"].strip(),
                dependencies=_parse_dependencies(fields.get("DEPENDENCIES", "")),
            )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, raw, mode)
        steps.append(step)
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, raw, mode)
    return StepPlan(steps, True, "", raw, mode)


def _parse_simple_steps(text: str, *, mode: str) -> StepPlan | None:
    """Parse the strict single-line step protocol used by the planner prompt."""

    lines = [
        line.strip()
        for line in str(text).splitlines()
        if line.strip() and not re.fullmatch(r"[.。…]+", line.strip())
    ]
    if not lines or any(line.startswith("[[") for line in lines):
        return None
    matches = []
    for line in lines:
        match = re.match(r"^Step\s+(\d+)\s*[:：]\s*(.+?)\s*$", line, flags=re.IGNORECASE)
        if not match:
            if matches:
                return StepPlan([], False, "simple_plan_extra_text", str(text), mode)
            return None
        matches.append(match)
    steps: list[PlanStep] = []
    previous_id = ""
    for match in matches:
        step_id = f"step_{match.group(1)}"
        fields = _parse_inline_step_fields(match.group(2))
        if fields is None:
            return StepPlan([], False, "simple_step_fields_missing", str(text), mode)
        dependencies = _parse_dependencies(fields.get("DEPENDENCIES", ""))
        if not dependencies and previous_id and "DEPENDENCIES" not in fields:
            dependencies = [previous_id]
        step = PlanStep(
                step_id=step_id,
                goal=fields["GOAL"],
                input=fields["INPUT"],
                expected_output=fields["EXPECTED_OUTPUT"],
                dependencies=dependencies,
            )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, str(text), mode)
        steps.append(step)
        previous_id = step_id
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Parse required fields without asking the model for JSON output."""

    fields: dict[str, str] = {}
    aliases = {
        "GOAL": "GOAL",
        "INPUT": "INPUT",
        "EXPECTED_OUTPUT": "EXPECTED_OUTPUT",
        "OUTPUT": "EXPECTED_OUTPUT",
        "DEPENDENCIES": "DEPENDENCIES",
    }
    parts = re.split(r"\s*[|；;]\s*", str(value or "").strip())
    for part in parts:
        match = re.match(r"^([A-Za-z_]+)\s*[:：=]\s*(.+?)\s*$", part)
        if not match:
            continue
        key = aliases.get(match.group(1).upper())
        if key:
            fields[key] = match.group(2).strip()
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _parse_fields(block: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    current: str | None = None
    for line in block.splitlines():
        match = re.match(r"^\s*([A-Z_]+)\s*:\s*(.*)$", line)
        if match:
            current = match.group(1).upper()
            fields[current] = match.group(2).strip()
        elif current and line.strip():
            fields[current] = f"{fields[current]}\n{line.strip()}".strip()
    return fields


def _parse_dependencies(value: str) -> list[str]:
    text = str(value or "").strip()
    if not text or text.lower() in {"none", "无", "无依赖", "-"}:
        return []
    return [item for item in re.split(r"[,，、\s]+", text) if item]


def _validate_dependency_order(steps: list[PlanStep]) -> str:
    known: set[str] = set()
    for step in steps:
        for dependency in step.dependencies:
            if dependency not in known:
                return f"invalid_dependency:{step.step_id}:{dependency}"
        known.add(step.step_id)
    return ""


def _compact_step(value: Any) -> dict[str, Any]:
    data = value.to_dict() if hasattr(value, "to_dict") else value
    if not isinstance(data, dict):
        return {"result": str(value)}
    return {
        key: data.get(key, "")
        for key in ("step_id", "goal", "input", "result", "status")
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


# These phrases are useful as a warning to a human, but do not define an
# executable subproblem for the solver. The check intentionally targets
# vague-only wording; a concrete goal may still contain words such as
# "determine" or "verify".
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


def validate_plan_step(step: PlanStep | dict[str, Any]) -> str:
    """Return a protocol error when a planned step is not executable.

    This is deliberately conservative. It does not try to prove the step is
    mathematically correct; it only prevents the planner from handing the
    solver an underspecified or multi-purpose instruction.
    """

    data = step.to_dict() if hasattr(step, "to_dict") else step
    if not isinstance(data, dict):
        return "invalid_step:not_an_object"
    step_id = str(data.get("step_id") or "").strip()
    goal = str(data.get("goal") or "").strip()
    input_text = str(data.get("input") or "").strip()
    expected = str(data.get("expected_output") or "").strip()
    if not step_id:
        return "invalid_step:missing_step_id"
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", step_id):
        return f"invalid_step:bad_step_id:{step_id}"
    if not goal or not input_text or not expected:
        return f"invalid_step:missing_required_field:{step_id}"
    if _matches_vague_only(goal):
        return f"invalid_step:vague_goal:{step_id}"
    if not _has_explicit_action(goal):
        return f"invalid_step:goal_has_no_explicit_action:{step_id}"
    if input_text.casefold() in _GENERIC_INPUTS or input_text in _GENERIC_INPUTS:
        return f"invalid_step:generic_input:{step_id}"
    if expected.casefold() in _GENERIC_OUTPUTS or expected in _GENERIC_OUTPUTS:
        return f"invalid_step:generic_expected_output:{step_id}"
    if not _has_concrete_reference(input_text):
        return f"invalid_step:input_has_no_concrete_reference:{step_id}"
    if not _has_concrete_output_spec(expected):
        return f"invalid_step:expected_output_not_checkable:{step_id}"
    if re.search(r"(?:and then|then|之后|然后|并且|同时).*(?:and then|then|之后|然后|并且|同时)", goal, re.IGNORECASE):
        return f"invalid_step:multiple_operations:{step_id}"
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
        "compute", "calculate", "evaluate", "derive", "prove", "show", "find",
        "solve", "count", "enumerate", "construct", "determine", "establish",
        "define", "identify", "express", "formulate", "characterize", "obtain",
        "analyze", "analyse", "verify", "check", "use", "apply", "classify",
        "compare", "bound", "计算", "求", "求解",
        "推导", "证明", "说明", "求出", "构造", "确定", "定义", "识别", "表示",
        "表述", "刻画", "得到", "分析", "验证", "检查", "使用", "应用", "分类", "比较",
    )
    return any(word in text for word in action_words)


def _has_concrete_output_spec(value: str) -> bool:
    text = str(value or "")
    if _matches_vague_only(text):
        return False
    return bool(
        re.search(r"\d", text)
        or re.search(r"[A-Za-z](?:[_A-Za-z0-9]*)", text)
        or re.search(r"[=<>+*/^()\[\]{}∈∑∫≤≥≠]", text)
        or re.search(r"(?:formula|expression|value|integer|number|bound|condition|lemma|identity|set|count|result|公式|表达式|数值|整数|数|界|条件|引理|恒等式|集合|计数|结论)", text, re.IGNORECASE)
    )


__all__ = [
    "STEP_PLANNER_SYSTEM_PROMPT",
    "PlanStep",
    "StepPlan",
    "StepPlanningLLM",
    "build_step_planner_prompt",
    "parse_step_plan",
    "validate_plan_step",
]
