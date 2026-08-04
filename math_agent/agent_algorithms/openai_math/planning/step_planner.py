"""Standalone dynamic step planner.

This module deliberately does not import or call the solving workflow. It turns
the original problem and current progress into a small, parseable plan that a
later solver can execute one step at a time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Iterable


PLAN_BEGIN = "[[PLAN_BEGIN]]"
PLAN_END = "[[PLAN_END]]"
STEP_BEGIN = "[[STEP_BEGIN]]"
STEP_END = "[[STEP_END]]"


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
        "Follow the planner system contract exactly. Output one Step N line "
        "per step with GOAL, INPUT, EXPECTED_OUTPUT, and DEPENDENCIES separated "
        "by vertical bars. Do not use vague task descriptions or output any "
        "other text."
    )


def parse_step_plan(text: str, *, mode: str = "initial") -> StepPlan:
    """Parse anchored steps first, then fall back to legacy protocols."""

    raw = str(text or "").strip()
    if not raw:
        return StepPlan([], False, "empty_response", raw, mode)
    anchored_plan = _parse_anchored_step_blocks(raw, mode=mode)
    if anchored_plan is not None:
        return anchored_plan
    marker_plan = _parse_marker_steps(raw, mode=mode)
    if marker_plan is not None:
        return marker_plan
    line_plan = _parse_simple_steps(raw, mode=mode)
    if line_plan is not None:
        return line_plan
    return StepPlan([], False, "planner_protocol_missing", raw, mode)


def _parse_anchored_step_blocks(text: str, *, mode: str) -> StepPlan | None:
    """Parse step anchors and ordinary labels inside each anchored block."""

    plan_match = re.search(
        r"\[\[?PLAN_BEGIN\]\]?(.*?)\[\[?PLAN_END\]\]?",
        str(text),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not plan_match:
        return None
    blocks = re.findall(
        r"\[\[?STEP_BEGIN\]\]?(.*?)\[\[?STEP_END\]\]?",
        plan_match.group(1),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not blocks:
        line_plan = _parse_simple_steps(plan_match.group(1), mode=mode)
        if line_plan is not None:
            return line_plan
        return StepPlan([], False, "marker_steps_missing", str(text), mode)

    steps: list[PlanStep] = []
    for number, block in enumerate(blocks, start=1):
        fields = _extract_anchored_fields(block)
        if fields is None:
            if re.search(
                r"\[\[(?:STEP_ID|GOAL|INPUT|EXPECTED_OUTPUT|DEPENDENCIES)_BEGIN\]\]",
                block,
                flags=re.IGNORECASE,
            ):
                # Let the legacy parser own legacy field-marker diagnostics.
                return None
            return StepPlan([], False, "step_block_fields_missing", str(text), mode)
        step = PlanStep(
            step_id=fields.get("STEP_ID") or f"step_{number}",
            goal=fields.get("GOAL", ""),
            input=fields.get("INPUT", ""),
            expected_output=fields.get("EXPECTED_OUTPUT", ""),
            dependencies=_parse_dependencies(fields.get("DEPENDENCIES", "")),
        )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, str(text), mode)
        steps.append(step)
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _extract_anchored_fields_line_legacy(block: str) -> dict[str, str] | None:
    """Extract labeled text without requiring a marker around every field."""

    header = re.compile(
        r"^[ \t]*([A-Za-z][A-Za-z _-]*)[ \t]*[:：][ \t]*",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    matches = list(header.finditer(str(block)))
    if not matches:
        return None
    fields: dict[str, str] = {}
    for index, match in enumerate(matches):
        key = _canonical_anchored_field(match.group(1))
        if not key:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(str(block))
        value = str(block)[match.end():end].strip()
        if value and key not in fields:
            fields[key] = value
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _canonical_anchored_field(label: str) -> str:
    """Normalize a field label and repair only an obvious one-character typo."""

    normalized = re.sub(r"[^A-Za-z]", "", str(label or "").upper())
    aliases = {
        "STEPID": "STEP_ID",
        "ID": "STEP_ID",
        "GOAL": "GOAL",
        "GOAT": "GOAL",
        "GOOL": "GOAL",
        "INPUT": "INPUT",
        "EXPECTEDOUTPUT": "EXPECTED_OUTPUT",
        "DEPENDENCIES": "DEPENDENCIES",
    }
    if normalized in aliases:
        return aliases[normalized]
    candidates = ("STEPID", "GOAL", "INPUT", "EXPECTEDOUTPUT", "DEPENDENCIES")
    nearest = [candidate for candidate in candidates if _edit_distance(normalized, candidate) <= 1]
    if len(nearest) == 1:
        return aliases[nearest[0]]
    return ""


def _extract_anchored_fields(block: str) -> dict[str, str] | None:
    """Extract fields using flexible local wrappers or ordinary labels.

    The surrounding STEP_BEGIN/STEP_END markers are the structural boundary.
    Inside one block, fields may be written as ``GOAL: value``,
    ``[GOAL]value[/GOAL]``, or ``[[GOAL_BEGIN]]value[[GOAL_END]]``.
    """

    text = str(block)
    fields: dict[str, str] = {}
    wrapper_pattern = re.compile(
        r"""
        (?P<open>
            \[\[\s*(?P<double>[A-Za-z][A-Za-z _-]*)\s*_\s*BEGIN\s*\]\]
          | \[\s*(?P<single>[A-Za-z][A-Za-z _-]*)\s*\]
          | <\s*(?P<angle>[A-Za-z][A-Za-z _-]*)\s*>
        )
        (?P<value>.*?)
        (?P<close>
            \[\[\s*(?P<double_end>[A-Za-z][A-Za-z _-]*)\s*_\s*END\s*\]\]
          | \[\s*/\s*(?P<single_end>[A-Za-z][A-Za-z _-]*)\s*\]
          | <\s*/\s*(?P<angle_end>[A-Za-z][A-Za-z _-]*)\s*>
        )
        """,
        flags=re.IGNORECASE | re.DOTALL | re.VERBOSE,
    )
    for match in wrapper_pattern.finditer(text):
        label = match.group("double") or match.group("single") or match.group("angle") or ""
        closing_label = (
            match.group("double_end")
            or match.group("single_end")
            or match.group("angle_end")
            or ""
        )
        key = _canonical_anchored_field(label)
        closing_key = _canonical_anchored_field(closing_label)
        value = match.group("value").strip()
        if key and key == closing_key and value and key not in fields:
            fields[key] = value

    header = re.compile(
        r"^[ \t]*([A-Za-z][A-Za-z _-]*)[ \t]*[:：][ \t]*",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    matches = list(header.finditer(text))
    for index, match in enumerate(matches):
        key = _canonical_anchored_field(match.group(1))
        if not key or key in fields:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        value = text[match.end():end].strip()
        if value:
            fields[key] = value

    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _edit_distance(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[right_index] + 1,
                    previous[right_index - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def _parse_marker_steps(text: str, *, mode: str) -> StepPlan | None:
    """Parse PLAN/STEP blocks and field BEGIN/END markers."""

    plan_match = re.search(
        r"\[\[PLAN_BEGIN\]\]\s*(.*?)\s*\[\[PLAN_END\]\]",
        str(text),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not plan_match:
        return None
    blocks = re.findall(
        r"\[\[STEP_BEGIN\]\](.*?)\[\[STEP_END\]\]",
        plan_match.group(1),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not blocks:
        return StepPlan([], False, "marker_steps_missing", str(text), mode)

    steps: list[PlanStep] = []
    required_fields = ("STEP_ID", "GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    for block in blocks:
        fields = {name: _extract_marker_field(block, name) for name in required_fields}
        if any(value is None for value in fields.values()):
            return StepPlan([], False, "marker_step_fields_missing", str(text), mode)
        step = PlanStep(
            step_id=str(fields["STEP_ID"] or "").strip(),
            goal=str(fields["GOAL"] or "").strip(),
            input=str(fields["INPUT"] or "").strip(),
            expected_output=str(fields["EXPECTED_OUTPUT"] or "").strip(),
            dependencies=_parse_dependencies(str(fields["DEPENDENCIES"] or "")),
        )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, str(text), mode)
        steps.append(step)
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _extract_marker_field(block: str, field_name: str) -> str | None:
    """Extract exactly one ``[[FIELD_BEGIN]]...[[FIELD_END]]`` value."""

    marker_pattern = rf"\[\[{re.escape(field_name)}_(?:BEGIN|END)\]\]"
    matches = re.findall(
        rf"\[\[{re.escape(field_name)}_BEGIN\]\](.*?)\[\[{re.escape(field_name)}_END\]\]",
        str(block),
        flags=re.IGNORECASE | re.DOTALL,
    )
    if len(matches) != 1:
        # Fast models occasionally repeat a field's BEGIN marker and omit its
        # END marker. Repair only this unambiguous typo; old text/JSON
        # protocols remain invalid.
        markers = list(re.finditer(marker_pattern, str(block), flags=re.IGNORECASE))
        begin_count = sum(
            match.group(0).upper().endswith("_BEGIN]]") for match in markers
        )
        end_count = len(markers) - begin_count
        if len(matches) == 0 and begin_count == 2 and end_count == 0:
            first_end = markers[0].end()
            second_start = markers[1].start()
            value = str(block)[first_end:second_start].strip()
            return value or None
        return None
    return matches[0].strip()


def _parse_simple_steps(text: str, *, mode: str) -> StepPlan | None:
    """Parse the strict single-line step protocol used by the planner prompt."""

    lines = [
        line.strip()
        for line in str(text).splitlines()
        if line.strip() and not re.fullmatch(r"[.。…]+", line.strip())
    ]
    if not lines:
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
    for expected_number, match in enumerate(matches, start=1):
        actual_number = int(match.group(1))
        if actual_number != expected_number:
            return StepPlan([], False, "step_numbers_must_be_contiguous", str(text), mode)
        step_id = f"step_{actual_number}"
        fields = _parse_inline_step_fields(match.group(2))
        if fields is None:
            return StepPlan([], False, "simple_step_fields_missing", str(text), mode)
        dependencies = _parse_dependencies(fields.get("DEPENDENCIES", ""))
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
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Parse required fields without asking the model for JSON output."""

    fields: dict[str, str] = {}
    allowed = {"GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES"}
    parts = re.split(r"\s*[|；;]\s*", str(value or "").strip())
    for part in parts:
        match = re.match(r"^([A-Za-z_]+)\s*[:：=]\s*(.+?)\s*$", part)
        if not match:
            continue
        key = match.group(1).upper()
        if key in allowed:
            fields[key] = match.group(2).strip()
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _parse_simple_steps(text: str, *, mode: str) -> StepPlan | None:
    """Parse Step N lines and ignore text before the first step."""

    lines = [
        line.strip()
        for line in str(text).splitlines()
        if line.strip() and not re.fullmatch(r"[.\u3002!！?？]+", line.strip())
    ]
    if not lines:
        return None
    step_pattern = re.compile(
        r"^(?:[-*]\s*)?Step\s+(\d+)\s*[:：]\s*(.+?)\s*$",
        flags=re.IGNORECASE,
    )
    first_step = next(
        (index for index, line in enumerate(lines) if step_pattern.match(line)),
        None,
    )
    if first_step is None:
        return None

    matches = []
    for line in lines[first_step:]:
        match = step_pattern.match(line)
        if not match:
            return StepPlan([], False, "simple_plan_extra_text", str(text), mode)
        matches.append(match)

    steps: list[PlanStep] = []
    for expected_number, match in enumerate(matches, start=1):
        actual_number = int(match.group(1))
        if actual_number != expected_number:
            return StepPlan([], False, "step_numbers_must_be_contiguous", str(text), mode)
        fields = _parse_inline_step_fields(match.group(2))
        if fields is None:
            return StepPlan([], False, "simple_step_fields_missing", str(text), mode)
        step = PlanStep(
            step_id=f"step_{actual_number}",
            goal=fields["GOAL"],
            input=fields["INPUT"],
            expected_output=fields["EXPECTED_OUTPUT"],
            dependencies=_parse_dependencies(fields["DEPENDENCIES"]),
        )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, str(text), mode)
        steps.append(step)

    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Parse the four labeled fields from one Step N line."""

    text = str(value or "").strip()
    field_pattern = re.compile(
        r"(?:^|\|)\s*(?P<label>[A-Za-z][A-Za-z _-]*)\s*[:：]\s*",
        flags=re.IGNORECASE,
    )
    matches = list(field_pattern.finditer(text))
    fields: dict[str, str] = {}
    for index, match in enumerate(matches):
        key = _canonical_anchored_field(match.group("label"))
        if not key:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        item = text[match.end():end].strip().strip("|").strip()
        if item and key not in fields:
            fields[key] = item
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _parse_dependencies(value: str) -> list[str]:
    text = str(value or "").strip()
    if not text or text.lower() in {"none", "无", "无依赖", "-"}:
        return []
    return [item for item in re.split(r"[,，、\s]+", text) if item]


def _parse_dependencies(value: str) -> list[str]:
    """Extract only canonical step references from a dependency field."""

    text = str(value or "").strip()
    if not text or text.casefold() in {"none", "-", "无", "无依赖"}:
        return []
    references = re.findall(r"\bstep(?:[\s_-]*)(\d+)\b", text, flags=re.IGNORECASE)
    result: list[str] = []
    for number in references:
        step_id = f"step_{int(number)}"
        if step_id not in result:
            result.append(step_id)
    return result


def _validate_dependency_order(steps: list[PlanStep]) -> str:
    known: set[str] = set()
    for step in steps:
        for dependency in step.dependencies:
            if dependency not in known:
                return f"invalid_dependency:{step.step_id}:{dependency}"
        known.add(step.step_id)
    return ""


def _parse_simple_steps(text: str, *, mode: str) -> StepPlan | None:
    """Parse Step N ranges, then slice fields by label positions.

    This is the primary planner protocol. It does not require the whole line to
    match a rigid pattern: each step starts at ``Step N:`` and runs until the
    next ``Step N:``. Inside that range, fields are found only at clear field
    boundaries such as line start or ``| INPUT:``.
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
        if actual_number != expected_number:
            return StepPlan([], False, "step_numbers_must_be_contiguous", raw, mode)

        end = step_matches[index + 1].start() if index + 1 < len(step_matches) else len(raw)
        body = raw[match.end():end].strip()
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
            dependencies=_parse_dependencies(fields["DEPENDENCIES"]),
        )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, raw, mode)
        steps.append(step)

    trailing = raw[step_matches[-1].end():].strip()
    if not trailing:
        return StepPlan([], False, "simple_step_fields_missing", raw, mode)
    dependency_error = _validate_dependency_order(steps)
    if dependency_error:
        return StepPlan([], False, dependency_error, raw, mode)
    return StepPlan(steps, True, "", raw, mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Extract GOAL/INPUT/EXPECTED_OUTPUT/DEPENDENCIES by keyword positions."""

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
        key = _canonical_anchored_field(match.group("label"))
        if not key:
            continue
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        item = text[match.end():end].strip()
        item = re.sub(r"^\|+\s*", "", item).strip()
        item = re.sub(r"\s*\|+$", "", item).strip()
        if item and key not in fields:
            fields[key] = item

    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _parse_dependencies(value: str) -> list[str]:
    """Extract canonical earlier-step references from dependency text."""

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
    """Detect trailing prose that was accidentally captured after dependencies."""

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
    "PLAN_BEGIN",
    "PLAN_END",
    "STEP_BEGIN",
    "STEP_END",
    "STEP_PLANNER_SYSTEM_PROMPT",
    "PlanStep",
    "StepPlan",
    "build_step_planner_prompt",
    "parse_step_plan",
    "validate_plan_step",
]
