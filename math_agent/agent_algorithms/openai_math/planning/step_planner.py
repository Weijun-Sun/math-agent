"""Standalone dynamic step planner.

This module deliberately does not import or call the solving workflow. It turns
the original problem and current progress into a small, parseable plan that a
later solver can execute one step at a time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any, Iterable

from .models import STEP_TASK_TYPES


PLAN_BEGIN = "[[PLAN_BEGIN]]"
PLAN_END = "[[PLAN_END]]"
STEP_BEGIN = "[[STEP_BEGIN]]"
STEP_END = "[[STEP_END]]"


STEP_PLANNER_SYSTEM_PROMPT = r"""
You are a mathematical proof-task planner. You are not a solver, proof writer,
answer predictor, calculator, or verifier.

Your job is to decompose the original target into a single ordered path of
independently verifiable mathematical obligations. You decide what must be
established and how obligations depend on each other. The solver decides how
to establish them.

Every step has five core fields plus explicit dependency metadata:
- GOAL: exactly one local mathematical obligation. It answers "what must this
  step prove, determine, construct, or compute?"
- INPUT: only original problem conditions, verified facts, and verified results
  of dependency steps. Never include an unverified guess or predicted result.
- EXPECTED_OUTPUT: the type of artifact the step should produce, such as "a
  termination proof", "an exact expression", or "a counterexample". Never put
  the artifact's actual content or answer here.
- SUCCESS_CRITERIA: the observable standard for accepting the artifact. State
  what a rigorous result must cover, without revealing the result or prescribing
  a method.
- METHOD_HINTS: an optional method type such as potential function, induction,
  matrix method, or case analysis. It must remain a candidate direction.
- DEPENDENCIES: metadata listing earlier step IDs required by this step, or "none".

Optional contract fields make the obligation explicit:
- ROOT_OBLIGATION_ID: the top-level obligation this step supports.
- REQUIRED: true or false. Optional steps must never be required for root
  closure.
- TASK_TYPE: compute, derive, prove, construct, verify, search, classify,
  bound, enumerate, counterexample, formulate, or refine.
- ALLOWED_FACT_IDS: exact active verified facts allowed as premises.
- OUTPUT_SCHEMA: artifact type and required components, without the answer.
- EXPECTED_EVIDENCE: evidence classes the Solver must provide.
- CLOSURE_TARGETS: root obligations this step may close after verification.
- METHOD_HYPOTHESES: optional unverified method-family labels, never formulas
  or asserted facts.
- RISK_TAGS: domain, quantifier, boundary, case_coverage, or
  unverified_invariant checks relevant to verification.
- VERIFIER_PROFILE: deterministic, symbolic, finite_search, forward_review,
  adversarial_review, or llm_judge.

For proof, construction, or counterexample problems, you may additionally
write GOAL_CLAIM, OBLIGATION_TYPE, LOCAL_ASSUMPTIONS, AVAILABLE_FACT_IDS, and
BRANCH_ID. These fields describe the proof obligation and its scope; they must
not contain a proposed proof, an unverified result, or a forced method. Leave
them out for ordinary computation steps when they are not needed.

METHOD_HINTS may contain non-binding exploration suggestions
such as "consider a potential function", "consider an invariant", or "test for
counterexamples". A hint is never an execution requirement. It must not specify
a candidate formula, value, unverified fact, mandatory theorem, or tool.

Planner rules:
1. Plan the problem; do not solve any step or state any mathematical conclusion.
2. Do not create a step merely to repeat a definition or condition already in
   the problem. Put supplied facts in INPUT.
3. Keep each GOAL to one mathematical obligation. For example, separate proving
   termination from calculating an average. "Solve the problem" is never a step.
   A Step must also be strictly smaller than its root obligation. If the root
   says "prove termination", a Step saying "prove the process terminates" is
   invalid; first request a local transition identity, a neutral certificate
   search, verification of a submitted certificate, or the final deduction.
4. A verifier must be able to decide whether each step is complete.
5. A failed step should be replaceable without invalidating independent verified
   steps.
6. For nontrivial characterization targets, separate necessary and sufficient
   obligations when useful, but do not choose their proof techniques.
7. Later INPUT fields must refer to dependency results as "the verified result
   of step_N" and must not predict those results.
8. Each INPUT must be locally usable: explicitly identify the definitions,
   variables, bounds, and original conditions needed by that step. Do not use
   contextless placeholders such as "the original problem" or "the above
   conditions". Keep dependency results as verified step references rather
   than copying unverified natural-language history.

Output one line per step using exactly this format:

Step 1: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | SUCCESS_CRITERIA: ... | DEPENDENCIES: none | TASK_TYPE: prove | OUTPUT_SCHEMA: proof with assumptions and conclusion | RISK_TAGS: quantifier | METHOD_HINTS: none
Step 2: GOAL: ... | INPUT: ... | EXPECTED_OUTPUT: ... | SUCCESS_CRITERIA: ... | DEPENDENCIES: step_1 | TASK_TYPE: derive | OUTPUT_SCHEMA: local derivation | RISK_TAGS: boundary | METHOD_HINTS: ...
.......

Valid example:
Step 1: GOAL: Derive the changes of the basic state statistics under one legal transition | INPUT: the original state definition and transition rule | EXPECTED_OUTPUT: a case-complete transition identity | SUCCESS_CRITERIA: every legal transition case is covered directly from the operation rule | DEPENDENCIES: none | METHOD_HINTS: consider a potential function

Invalid examples:
- GOAL: Solve the whole problem
- EXPECTED_OUTPUT: n=101
- SUCCESS_CRITERIA: Show that triangle count decreases
- METHOD_HINTS: Must use Phi(C)=...

Do not output any other text. Do not output JSON, Markdown, a final answer,
proof, calculation, verification, or a complete solution.
""".strip()

@dataclass(frozen=True)
class PlanStep:
    """One executable local objective produced by the planning model."""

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
    """Parsed planner result and protocol diagnostics."""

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
        "per step with GOAL, INPUT, EXPECTED_OUTPUT, SUCCESS_CRITERIA, "
        "DEPENDENCIES, and optional METHOD_HINTS separated "
        "by vertical bars. Optional proof fields may follow the same labels. "
        "When possible also provide ROOT_OBLIGATION_ID, TASK_TYPE, "
        "ALLOWED_FACT_IDS, OUTPUT_SCHEMA, RISK_TAGS, and VERIFIER_PROFILE. "
        "Make every INPUT self-contained enough for its local task by naming "
        "the required definitions, variables, bounds, original conditions, "
        "and verified dependency results. "
        "Do not use vague task descriptions or output any "
        "other text. Final checklist: start with the first unresolved objective, "
        "not a restatement of given definitions; keep each GOAL atomic; do not "
        "name a method, theorem, representation, or tool; reference dependency "
        "results as 'the verified result of step_N' without predicting them; "
        "write EXPECTED_OUTPUT as an answer-free artifact type and "
        "SUCCESS_CRITERIA as an answer-free acceptance test."
    )


def planner_quality_feedback(error: str) -> str:
    """Translate a planner error code into a concrete regeneration instruction."""

    code = str(error or "")
    corrections: list[str] = []
    if "definition_as_step" in code:
        corrections.append(
            "Delete every step that defines, rewrites, or restates an object or "
            "condition already supplied by the problem. Put given facts in INPUT "
            "and begin with the first unresolved mathematical objective."
        )
    if (
        "result_leaked" in code
        or "answer_value_leaked" in code
        or "expected_output_reveals_result" in code
    ):
        corrections.append(
            "Rewrite every EXPECTED_OUTPUT as an answer-free artifact type and "
            "every SUCCESS_CRITERIA as an answer-free acceptance test. "
            "Do not include any concrete value, formula, relation, example, "
            "candidate property, or wording such as 'identified as'."
        )
    if "method_selected" in code or "method_prescribed" in code or "tool_selected" in code:
        corrections.append(
            "Remove every named method, theorem, algorithm, representation, and "
            "tool from all fields. State only the local mathematical obligation; "
            "the solver will choose how to satisfy it."
        )
    if "dependency_input_missing" in code:
        corrections.append(
            "For every listed dependency step_N, INPUT must explicitly say 'the "
            "verified result of step_N'. Do not predict or paraphrase that future result."
        )
    if "multiple_actions" in code:
        corrections.append(
            "Split every GOAL containing multiple operations into separate atomic "
            "steps connected by DEPENDENCIES."
        )
    if "goal_too_coarse" in code:
        corrections.append(
            "Split the broad goal into smaller unresolved obligations. Separate "
            "discovery, local checking, general justification, and deduction when relevant."
        )
    if "step_too_large" in code or "STEP_TOO_LARGE" in code:
        corrections.append(
            "Split the flagged chapter-sized task into one obligation per step. "
            "Separate candidate discovery, local checking, universal proof, and deduction."
        )
    if "unverified_assumption" in code or "UNVERIFIED_CLAIM" in code:
        corrections.append(
            "Remove every unverified property from GOAL, INPUT, and SUCCESS_CRITERIA. "
            "Make it a neutral task to test or establish that property."
        )
    if "output_schema_missing" in code:
        corrections.append(
            "Add OUTPUT_SCHEMA describing only the artifact type and required fields, "
            "never its expected mathematical value."
        )
    if "binding_method_hint" in code:
        corrections.append(
            "Rewrite METHOD_HINTS as optional exploration suggestions. Remove "
            "mandatory wording and every concrete formula or candidate result."
        )
    if "expected_output_not_typed" in code:
        corrections.append(
            "Rewrite each EXPECTED_OUTPUT as a clear artifact type, for example "
            "a proof, exact expression, bound, construction, counterexample, "
            "characterization, model, or verification. Do not state its content."
        )
    if "INVALID_GOAL" in code:
        corrections.append(
            "Replace the flagged GOAL with one local mathematical obligation. "
            "It must name the object and requested operation without solving the "
            "whole problem."
        )
    if "MISSING_DEPENDENCY" in code or "dependency" in code.casefold():
        corrections.append(
            "Repair every flagged dependency. List only earlier step IDs and make "
            "INPUT explicitly refer to the verified result of each dependency. "
            "Do not rely on an unstated result."
        )
    if "CONFLICT_WITH_FACT" in code:
        corrections.append(
            "Remove or reformulate every claim that conflicts with the supplied "
            "original conditions or verified facts. Do not assert a new fact in "
            "INPUT, EXPECTED_OUTPUT, SUCCESS_CRITERIA, or METHOD_HINTS."
        )
    if "STEP_TOO_LARGE" in code or "multiple obligations" in code.casefold():
        corrections.append(
            "Split each flagged step into smaller independently checkable obligations. "
            "Separate construction or discovery, local verification, general proof, "
            "and final deduction when they are distinct."
        )
    if "UNVERIFIED_CLAIM" in code:
        corrections.append(
            "Remove every unverified value, example, formula, or asserted property. "
            "Describe only the artifact type and the acceptance condition; let the "
            "solver produce the mathematical content."
        )
    if "UNEXECUTABLE" in code:
        corrections.append(
            "Make the flagged step executable by naming its concrete object, input "
            "conditions, local operation, and independently checkable output."
        )
    if "critic_markers_missing" in code or "critic_status_invalid" in code:
        corrections.append(
            "The plan review could not be parsed. Regenerate only the candidate plan; "
            "do not add explanations or review text."
        )
    if not corrections:
        corrections.append(
            "Recheck all mandatory fields and regenerate a complete atomic "
            "plan that follows the planner protocol exactly."
        )
    return " ".join(corrections)


def parse_step_plan(text: str, *, mode: str = "initial", problem: str = "") -> StepPlan:
    """Parse supported text protocols and enforce the planner role boundary."""

    raw = str(text or "").strip()
    if not raw:
        return StepPlan([], False, "empty_response", raw, mode)
    # Repair responses intentionally contain a non-contiguous subset such as
    # only Step 2. Parse the compact line protocol first so the normal full
    # plan numbering rule does not reject a valid local patch.
    if mode == "repair":
        local_plan = _parse_simple_steps(raw, mode=mode)
        if local_plan is not None:
            return _apply_plan_quality_gate(local_plan, problem=problem)
    anchored_plan = _parse_anchored_step_blocks(raw, mode=mode)
    if anchored_plan is not None:
        return _apply_plan_quality_gate(anchored_plan, problem=problem)
    marker_plan = _parse_marker_steps(raw, mode=mode)
    if marker_plan is not None:
        return _apply_plan_quality_gate(marker_plan, problem=problem)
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
    # Keep extraction and semantic review separate.  These warnings are
    # attached to the candidate plan so Plan Critic can inspect them; they do
    # not silently discard a structurally parseable candidate.
    return StepPlan(
        plan.steps,
        True,
        "",
        plan.raw_response,
        plan.mode,
        quality_warnings=list(dict.fromkeys(quality_parts)),
    )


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
                r"\[\[(?:STEP_ID|GOAL|INPUT|EXPECTED_OUTPUT|SUCCESS_CRITERIA|DEPENDENCIES|METHOD_HINTS)_BEGIN\]\]",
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
            success_criteria=fields.get("SUCCESS_CRITERIA", ""),
            dependencies=_parse_dependencies(fields.get("DEPENDENCIES", "")),
            method_hints=_parse_method_hints(fields.get("METHOD_HINTS", "")),
            **_proof_fields(fields),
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
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
    if any(not fields.get(key, "").strip() for key in required):
        return None
    return fields


def _canonical_anchored_field(label: str) -> str:
    """Normalize a field label and repair only an obvious one-character typo."""

    normalized = re.sub(r"[^A-Za-z]", "", str(label or "").upper())
    aliases = {
        "STEPID": "STEP_ID",
        "ID": "STEP_ID",
        "ROOTOBLIGATIONID": "ROOT_OBLIGATION_ID",
        "ROOTGOALID": "ROOT_OBLIGATION_ID",
        "REQUIRED": "REQUIRED",
        "TASKTYPE": "TASK_TYPE",
        "GOAL": "GOAL",
        "GOAT": "GOAL",
        "GOOL": "GOAL",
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
    if normalized in aliases:
        return aliases[normalized]
    candidates = (
        "STEPID", "GOAL", "INPUT", "EXPECTEDOUTPUT", "SUCCESSCRITERIA",
        "DEPENDENCIES", "METHODHINTS", "GOALCLAIM", "OBLIGATIONTYPE",
        "LOCALASSUMPTIONS", "AVAILABLEFACTIDS", "BRANCHID",
    )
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

    inline_fields = _parse_inline_step_fields(text)
    if inline_fields is not None:
        for key, value in inline_fields.items():
            fields.setdefault(key, value)

    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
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
    required_fields = (
        "STEP_ID", "GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES"
    )
    optional_fields = (
        "GOAL_CLAIM", "OBLIGATION_TYPE", "LOCAL_ASSUMPTIONS",
        "AVAILABLE_FACT_IDS", "BRANCH_ID", "METHOD_HINTS",
    )
    for block in blocks:
        fields = {name: _extract_marker_field(block, name) for name in required_fields}
        if any(value is None for value in fields.values()):
            return StepPlan([], False, "marker_step_fields_missing", str(text), mode)
        fields.update({name: _extract_marker_field(block, name) or "" for name in optional_fields})
        step = PlanStep(
            step_id=str(fields["STEP_ID"] or "").strip(),
            goal=str(fields["GOAL"] or "").strip(),
            input=str(fields["INPUT"] or "").strip(),
            expected_output=str(fields["EXPECTED_OUTPUT"] or "").strip(),
            success_criteria=str(fields["SUCCESS_CRITERIA"] or "").strip(),
            dependencies=_parse_dependencies(str(fields["DEPENDENCIES"] or "")),
            method_hints=_parse_method_hints(
                _extract_marker_field(block, "METHOD_HINTS") or ""
            ),
            **_proof_fields(fields),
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
        if mode != "repair" and actual_number != expected_number:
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
                success_criteria=fields["SUCCESS_CRITERIA"],
                dependencies=dependencies,
                method_hints=_parse_method_hints(fields.get("METHOD_HINTS", "")),
                **_proof_fields(fields),
            )
        validation_error = validate_plan_step(step)
        if validation_error:
            return StepPlan([], False, validation_error, str(text), mode)
        steps.append(step)
    dependency_error = _validate_dependency_order(steps)
    if dependency_error and mode != "repair":
        return StepPlan([], False, dependency_error, str(text), mode)
    return StepPlan(steps, True, "", str(text), mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Parse required fields without asking the model for JSON output."""

    fields: dict[str, str] = {}
    allowed = {
        "GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES", "METHOD_HINTS"
    }
    parts = re.split(r"\s*[|；;]\s*", str(value or "").strip())
    for part in parts:
        match = re.match(r"^([A-Za-z_]+)\s*[:：=]\s*(.+?)\s*$", part)
        if not match:
            continue
        key = match.group(1).upper()
        if key in allowed:
            fields[key] = match.group(2).strip()
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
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
            success_criteria=fields["SUCCESS_CRITERIA"],
            dependencies=_parse_dependencies(fields["DEPENDENCIES"]),
            method_hints=_parse_method_hints(fields.get("METHOD_HINTS", "")),
            **_proof_fields(fields),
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
    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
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
    """Read the obligation contract shared by proof and computation steps."""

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
    text = str(value or "").strip()
    if not text or text.casefold() in {"none", "-", "null", "n/a"}:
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
    """Keep method suggestions explicit and unverified."""

    items = _split_metadata_list(value)
    return [
        {"method_family": item, "status": "unverified"}
        for item in items
    ]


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

    dependency_error = _validate_dependency_order(steps)
    if dependency_error and mode != "repair":
        return StepPlan([], False, dependency_error, raw, mode)
    return StepPlan(steps, True, "", raw, mode)


def _parse_inline_step_fields(value: str) -> dict[str, str] | None:
    """Extract GOAL/INPUT/SUCCESS_CRITERIA/DEPENDENCIES by keyword positions."""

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

    required = ("GOAL", "INPUT", "EXPECTED_OUTPUT", "SUCCESS_CRITERIA", "DEPENDENCIES")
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


def _has_non_field_continuation_text(body: str) -> bool:
    """Reject free-form prose after a multi-line step body while keeping field continuations."""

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
    """Return static contract warnings for Plan Critic, without solving."""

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
        # Dependency IDs are checked structurally by validate_plan_contract.
        # Do not reject an otherwise executable plan merely because the model
        # did not repeat every dependency in natural-language INPUT; the
        # executor supplies verified dependency results in its context.
        if not str(step.output_schema or "").strip():
            issues.append(f"invalid_plan_quality:output_schema_missing:{step.step_id}")
    return ";".join(dict.fromkeys(issues))


def validate_plan_contract(
    steps: Iterable[PlanStep | dict[str, Any]],
    *,
    verified_fact_ids: Iterable[str] | None = None,
) -> list[str]:
    """Run deterministic plan-contract checks without judging mathematics."""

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
    """Hash the mathematical contract of a plan, ignoring version metadata.

    This is used only to detect a replan that is textually regenerated but
    substantively identical.  It does not judge whether either plan is true.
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
    expected_output = str(data.get("expected_output") or "").strip()
    criteria = str(data.get("success_criteria") or "").strip()
    if not step_id:
        return "invalid_step:missing_step_id"
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]*", step_id):
        return f"invalid_step:bad_step_id:{step_id}"
    if not goal or not input_text or not expected_output or not criteria:
        return f"invalid_step:missing_required_field:{step_id}"
    # Keep the protocol boundary permissive.  Wording such as "hypothesize"
    # can still describe a useful local task when INPUT and SUCCESS_CRITERIA
    # make the task concrete.  Semantic quality is handled downstream.
    # Generic wording, answer leakage, vague actions, and method choices are
    # plan-quality questions for Plan Critic.  Keeping them here would prevent
    # the independent reviewer from seeing the candidate it must audit.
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
    "PLAN_BEGIN",
    "PLAN_END",
    "STEP_BEGIN",
    "STEP_END",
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
