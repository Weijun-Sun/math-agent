# OpenAI-Math 题意抽取节点：完成模型读题、结构校验和启发式降级。
from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager

from math_agent.knowledge.taxonomy import (
    competition_category_for_subject,
    normalize_competition_category,
)
from math_agent.knowledge.taxonomy import subjects as taxonomy
from math_agent.schemas import ParsedProblem, RootGoalSpec
from math_agent.schemas.model_response_adapter import ModelResponse

from ..prompts import (
    PROBLEM_EXTRACTION_LEGACY_MARKERS,
    PROBLEM_EXTRACTION_MARKERS,
    PROBLEM_EXTRACTION_PAIRED_MARKERS,
    PROBLEM_EXTRACTION_PREFIX,
)
from ..state import NodeResult, facts_from_parsed, merge_solve_state


PROOF_TASK_TYPES = {"proof", "construction", "counterexample"}
ANSWER_TYPES = {
    "expression",
    "number",
    "equation",
    "interval",
    "set",
    "matrix",
    "proof",
    "construction",
    "counterexample",
    "series",
    "bound",
    "classification_or_points",
    "text",
    "multiple",
}
DOMAIN_TYPES = {
    "integer",
    "real",
    "complex",
    "matrix",
    "set",
    "geometry",
    "probability",
    "function_space",
    "graph",
    "mixed",
    "unknown",
}

DOMAIN_ALIASES = {
    "integer": "integer",
    "integers": "integer",
    "number_theory": "integer",
    "numbertheory": "integer",
    "real_number": "real",
    "real_numbers": "real",
    "complex_number": "complex",
    "complex_numbers": "complex",
    "discrete": "mixed",
    "discrete_math": "mixed",
    "discrete_mathematics": "mixed",
    "function space": "function_space",
    "function-space": "function_space",
    "function spaces": "function_space",
    "graphs": "graph",
}

ANSWER_TYPE_ALIASES = {
    "numeric": "number",
    "integer": "number",
    "real_number": "number",
    "formula": "expression",
    "symbolic_expression": "expression",
    "proof_or_number": "multiple",
    "proof_and_expression": "multiple",
    "proof_and_number": "multiple",
    "yes_no": "text",
    "textual": "text",
}


def extract_problem_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Understand one raw problem and commit the normalized problem resource."""

    parsed, diagnostics = _extract_problem(agent, state["problem"])
    payload = asdict(parsed)
    proof_obligations = _initial_proof_obligations(parsed)
    root_obligations = _initial_root_obligations(parsed)
    graph_manager = SolveGraphManager(
        state.get("solve_state", {}).get("solution_graph", {}),
        problem=state["problem"],
        problem_id=str(state.get("metadata", {}).get("idx") or ""),
    )
    solution_graph = graph_manager.record_root_obligations(root_obligations)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="extract",
        parsed=payload,
        verified_facts=facts_from_parsed(parsed),
        hard_constraints=list(parsed.hard_constraints),
        proof_obligations=proof_obligations,
        unresolved_obligations=proof_obligations,
        root_obligations=root_obligations,
        solution_graph=solution_graph,
        root_goal_spec=asdict(parsed.root_goal_spec),
        root_goal_status="NO_CANDIDATE",
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "extract",
                "event_type": "problem_understood",
                "content": {**payload, **diagnostics},
            }
        ],
    }


def _extract_problem(agent: Any, problem: str) -> tuple[ParsedProblem, Dict[str, Any]]:
    fallback = _heuristic_extract_problem(problem)
    max_attempts = max(1, min(int(getattr(agent.config, "extractor_max_attempts", 2)), 2))
    responses: list[ModelResponse] = []
    best_response: ModelResponse | None = None
    best_data: Dict[str, str] = {}
    best_incomplete_fields = list(PROBLEM_EXTRACTION_MARKERS)
    attempt_count = 0
    retry_reason = ""
    final_error = ""

    for attempt in range(1, max_attempts + 1):
        attempt_count = attempt
        try:
            response = agent.openai_extract_llm(
                f"原始题目：\n{problem}",
                temperature=0.0,
                max_tokens=int(agent.config.extractor_max_tokens),
                assistant_prefix=PROBLEM_EXTRACTION_PREFIX,
            )
        except Exception as exc:  # Model failure must not prevent the workflow from routing.
            final_error = f"model_request_failed:{type(exc).__name__}"
            if attempt == 1:
                retry_reason = final_error
            continue

        responses.append(response)
        response_text = _complete_marked_response(response.content or "")
        data, missing_fields = _extract_marked_fields(response_text)
        incomplete_fields = _incomplete_extraction_fields(data, missing_fields)
        if (
            incomplete_fields == ["hard_constraints"]
            and str(data.get("conditions") or "").strip()
        ):
            # Hard constraints are a stricter projection of conditions. When
            # that optional section alone is omitted, the parser already has
            # a deterministic and lossless fallback; avoid another API call.
            data["hard_constraints"] = data["conditions"]
            incomplete_fields = []
        usable_data = _usable_extraction_data(data)
        if best_response is None:
            best_response = response
            best_data = data
            best_incomplete_fields = incomplete_fields
        elif len(usable_data) > len(_usable_extraction_data(best_data)):
            best_response = response
            best_data = _merge_extraction_data(data, best_data)
            best_incomplete_fields = _incomplete_extraction_fields(best_data, [])
        else:
            best_data = _merge_extraction_data(best_data, data)
            best_incomplete_fields = _incomplete_extraction_fields(best_data, [])

        if not best_incomplete_fields:
            final_error = ""
            break

        final_error = f"missing_or_empty_fields:{','.join(best_incomplete_fields)}"
        if attempt == 1:
            retry_reason = final_error

    model_trace = _extraction_model_trace(best_response, responses)
    if not _usable_extraction_data(best_data):
        return fallback, {
            "model": model_trace,
            "parse_ok": False,
            "fallback_used": True,
            "parse_error": final_error or "problem_markers_missing",
            "parsed_fields": [],
            "missing_fields": list(PROBLEM_EXTRACTION_MARKERS),
            "attempt_count": attempt_count,
            "retry_used": attempt_count > 1,
            "retry_reason": retry_reason,
        }

    fallback_used = len(best_incomplete_fields) > len(PROBLEM_EXTRACTION_MARKERS) / 2
    parsed = (
        _parsed_problem_with_fallback(problem, best_data, fallback)
        if fallback_used
        else _parsed_problem_without_fallback(best_data, problem=problem)
    )
    return parsed, {
        "model": model_trace,
        "parse_ok": not best_incomplete_fields,
        "fallback_used": fallback_used,
        "parse_error": (
            f"missing_or_empty_fields:{','.join(best_incomplete_fields)}"
            if best_incomplete_fields
            else ""
        ),
        "parsed_fields": sorted(_usable_extraction_data(best_data)),
        "missing_fields": best_incomplete_fields,
        "attempt_count": attempt_count,
        "retry_used": attempt_count > 1,
        "retry_reason": retry_reason,
    }


def _heuristic_extract_problem(problem: str) -> ParsedProblem:
    subject = taxonomy.classify_subject(problem)
    variables = sorted(set(re.findall(r"\b[a-zA-Z]\b|\\[a-zA-Z]+", problem)))
    conditions: list[str] = []
    for pattern in (
        r"[a-zA-Z]\s*[<>]=?\s*0",
        r"[a-zA-Z]\s*\+\s*[a-zA-Z](?:\s*\+\s*[a-zA-Z])?\s*=\s*[-+]?\d+(?:\.\d+)?",
        r"[a-zA-Z]\s*\\equiv\s*[-+]?\d+\s*\\pmod\s*\d+",
    ):
        conditions.extend(match.group(0) for match in re.finditer(pattern, problem))
    target = _heuristic_target(problem)
    return ParsedProblem(
        problem_type=competition_category_for_subject(subject),
        subfield_candidates=[],
        variables=variables,
        conditions=list(dict.fromkeys(conditions)),
        target=target,
        domain=_infer_domain(problem),
        answer_type=_infer_answer_type(problem),
        root_goal_spec=_build_root_goal_spec(
            target, _infer_domain(problem), _infer_answer_type(problem), problem
        ),
    )


def _problem_type(value: Any, fallback: str) -> str:
    normalized = normalize_competition_category(str(value or ""))
    if normalized:
        return normalized
    return fallback or "general"


def _extract_marked_fields(text: str) -> tuple[Dict[str, str], list[str]]:
    content = str(text or "")

    # Try every supported wire format independently. A model response can be
    # mostly canonical while containing one accidental duplicate marker; the
    # best candidate must not be discarded just because another parser found a
    # smaller, misleading partial match.
    candidates: list[tuple[int, int, Dict[str, str], list[str]]] = []

    short_fields, short_missing, short_seen = _extract_short_header_fields(content)
    if short_seen:
        candidates.append((len(_usable_extraction_data(short_fields)), 3, short_fields, short_missing))

    paired_fields, paired_missing = _extract_explicit_marker_fields(
        content, PROBLEM_EXTRACTION_PAIRED_MARKERS
    )
    if paired_fields:
        candidates.append((len(_usable_extraction_data(paired_fields)), 2, paired_fields, paired_missing))

    # Legacy protocol: [[FIELD_BEGIN]] ... [[FIELD_END]].
    legacy_fields, legacy_missing = _extract_explicit_marker_fields(
        content, PROBLEM_EXTRACTION_LEGACY_MARKERS
    )
    if legacy_fields:
        candidates.append((len(_usable_extraction_data(legacy_fields)), 1, legacy_fields, legacy_missing))

    if not candidates:
        return {}, list(PROBLEM_EXTRACTION_MARKERS)
    _score, _priority, fields, missing = max(candidates, key=lambda item: (item[0], item[1]))
    return fields, missing


def _extract_short_header_fields(text: str) -> tuple[Dict[str, str], list[str], bool]:
    marker_to_field = {
        begin.upper(): field
        for field, (begin, _end) in PROBLEM_EXTRACTION_MARKERS.items()
    }
    marker_pattern = re.compile(
        r"^[ \t]*(\[\[(?:TYPE|SUBFIELD_CANDIDATES|VARIABLES|CONDITIONS|"
        r"HARD_CONSTRAINTS|TARGET|DOMAIN|ANSWER_TYPE)\]\])[ \t]*$",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    matches = list(marker_pattern.finditer(text))
    if not matches:
        return {}, list(PROBLEM_EXTRACTION_MARKERS), False

    occurrences = [
        (marker_to_field.get(match.group(1).upper()), match)
        for match in matches
    ]
    fields: Dict[str, str] = {}
    missing: list[str] = []
    counts = {
        field: sum(1 for name, _match in occurrences if name == field)
        for field in PROBLEM_EXTRACTION_MARKERS
    }
    if all(count == 2 for count in counts.values()):
        # This is the explicit short-marker pair protocol. Let the paired
        # parser handle it instead of treating the second marker as a bad
        # duplicate header.
        return {}, list(PROBLEM_EXTRACTION_MARKERS), False
    expected_order = list(PROBLEM_EXTRACTION_MARKERS)
    for field_name in expected_order:
        field_matches = [match for name, match in occurrences if name == field_name]
        if not field_matches:
            missing.append(field_name)
            continue

        # Normally there is one header. If a model repeats one field, retain
        # the longest non-empty section instead of invalidating all fields.
        sections: list[str] = []
        for current in field_matches:
            next_match = next(
                (match for _name, match in occurrences if match.start() > current.start()),
                None,
            )
            end = next_match.start() if next_match is not None else len(text)
            section = text[current.end() : end].strip()
            if section:
                sections.append(section)
        if sections:
            fields[field_name] = max(sections, key=len)
        else:
            missing.append(field_name)

    # Field names are self-delimiting, so tolerate harmless reordering. The
    # semantic validator will still report genuinely missing or empty fields.
    missing = list(dict.fromkeys(missing))
    return fields, missing, True


def _extract_explicit_marker_fields(
    text: str,
    marker_map: Dict[str, tuple[str, str]],
) -> tuple[Dict[str, str], list[str]]:
    fields: Dict[str, str] = {}
    missing: list[str] = []
    for field_name, (begin_marker, end_marker) in marker_map.items():
        pattern = re.compile(
            rf"{re.escape(begin_marker)}[ \t]*(?:\r?\n)?(.*?){re.escape(end_marker)}",
            flags=re.IGNORECASE | re.DOTALL,
        )
        matches = list(pattern.finditer(text))
        if not matches:
            missing.append(field_name)
            continue
        fields[field_name] = matches[-1].group(1).strip()
    return fields, missing


def _incomplete_extraction_fields(data: Dict[str, str], missing_fields: list[str]) -> list[str]:
    missing = set(missing_fields)
    return [
        field_name
        for field_name in PROBLEM_EXTRACTION_MARKERS
        if (
            field_name in missing
            or not str(data.get(field_name) or "").strip()
            or (
                field_name == "subfield_candidates"
                and not _subfield_candidates(data.get(field_name))
            )
        )
    ]


def _usable_extraction_data(data: Dict[str, str]) -> Dict[str, str]:
    return {
        field_name: value
        for field_name, value in data.items()
        if str(value or "").strip()
    }


def _merge_extraction_data(primary: Dict[str, str], secondary: Dict[str, str]) -> Dict[str, str]:
    merged = dict(primary)
    for field_name, value in secondary.items():
        if field_name == "subfield_candidates":
            primary_candidates = _subfield_candidates(merged.get(field_name))
            secondary_candidates = _subfield_candidates(value)
            candidates = (
                secondary_candidates
                if len(secondary_candidates) > len(primary_candidates)
                else primary_candidates
            )
            if candidates:
                merged[field_name] = "\n".join(
                    f"{index}. {candidate}"
                    for index, candidate in enumerate(candidates, start=1)
                )
            continue
        if not str(merged.get(field_name) or "").strip() and str(value or "").strip():
            merged[field_name] = value
    return merged


def _parsed_problem_without_fallback(
    data: Dict[str, str],
    *,
    problem: str = "",
) -> ParsedProblem:
    answer_type = (
        str(data.get("answer_type") or "")
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )
    answer_type = ANSWER_TYPE_ALIASES.get(answer_type, answer_type)
    target = str(data.get("target") or "unknown")
    domain = _normalized_domain(data.get("domain"), "unknown")
    normalized_answer_type = answer_type if answer_type in ANSWER_TYPES else "expression"
    return ParsedProblem(
        problem_type=_problem_type(data.get("problem_type"), "general"),
        subfield_candidates=_subfield_candidates(data.get("subfield_candidates")),
        variables=_list_field(data.get("variables"), split_commas=True),
        conditions=_list_field(data.get("conditions")),
        hard_constraints=_list_field(data.get("hard_constraints")) or _list_field(data.get("conditions")),
        target=target,
        domain=domain,
        answer_type=normalized_answer_type,
        root_goal_spec=_build_root_goal_spec(
            target, domain, normalized_answer_type, problem or " ".join(data.values())
        ),
    )


def _parsed_problem_with_fallback(
    problem: str,
    data: Dict[str, str],
    fallback: ParsedProblem,
) -> ParsedProblem:
    target = str(data.get("target") or fallback.target)
    domain = _normalized_domain(data.get("domain"), fallback.domain)
    answer_type = _normalized_answer_type(problem, data.get("answer_type"), fallback.answer_type)
    return ParsedProblem(
        problem_type=_problem_type(data.get("problem_type"), fallback.problem_type),
        subfield_candidates=(
            _subfield_candidates(data.get("subfield_candidates"))
            or fallback.subfield_candidates
        ),
        variables=_list_field(data.get("variables"), split_commas=True) or fallback.variables,
        conditions=_list_field(data.get("conditions")) or fallback.conditions,
        hard_constraints=_list_field(data.get("hard_constraints"))
        or fallback.hard_constraints
        or _list_field(data.get("conditions"))
        or fallback.conditions,
        target=target,
        domain=domain,
        answer_type=answer_type,
        root_goal_spec=_build_root_goal_spec(target, domain, answer_type, problem),
    )


def _build_root_goal_spec(
    target: str,
    domain: str,
    answer_type: str,
    problem: str,
) -> RootGoalSpec:
    """Define the unknown answer slot and its predicate, never its value."""

    text = " ".join((str(target or ""), str(problem or ""))).casefold()
    if any(token in text for token in ("spanning tree", "spanning_tree", "生成树", "鐢熸垚鏍?")):
        return RootGoalSpec(
            target_object="G",
            target_predicate="spanning_tree_count",
            relation="equals",
            value="?",
            answer_type="number",
            required_obligations=["identify_graph", "establish_spanning_tree_count"],
        )
    if (
        any(token in text for token in ("terminate", "termination", "finite"))
        and any(token in text for token in ("average", "mean", "expected", "average value"))
    ):
        return RootGoalSpec(
            target_object="ell(C)",
            target_predicate="coin_process_average",
            relation="equals",
            value="?",
            answer_type="proof_and_expression",
            required_obligations=[
                {"id": "termination", "type": "termination", "required": True, "status": "open"},
                {"id": "average_value", "type": "computation", "required": True, "status": "open"},
            ],
        )
    predicate = "prove" if answer_type in PROOF_TASK_TYPES else "value"
    return RootGoalSpec(
        target_object="",
        target_predicate=predicate,
        relation="equals",
        value="?",
        answer_type=answer_type,
        required_obligations=["close_root_goal"],
    )


def _subfield_candidates(value: Any) -> list[str]:
    return _list_field(value)


def _complete_marked_response(text: str) -> str:
    content = str(text or "")
    lowered = content.lstrip().lower()
    if lowered.startswith("[[type]]") or lowered.startswith("[[type_begin]]"):
        return content
    return f"{PROBLEM_EXTRACTION_PREFIX}{content.lstrip()}"


def _normalized_answer_type(problem: str, value: Any, fallback: str) -> str:
    inferred = _infer_answer_type(problem)
    extracted = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    extracted = ANSWER_TYPE_ALIASES.get(extracted, extracted)
    if inferred in PROOF_TASK_TYPES:
        return inferred
    if extracted in ANSWER_TYPES:
        return extracted
    return fallback if fallback in ANSWER_TYPES else inferred


def _normalized_domain(value: Any, fallback: str) -> str:
    candidate = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    candidate = DOMAIN_ALIASES.get(candidate, candidate)
    return candidate if candidate in DOMAIN_TYPES else fallback or "unknown"


def _infer_answer_type(text: str) -> str:
    lowered = text.lower()
    if re.search(r"反例|counterexample|disprove", lowered):
        return "counterexample"
    if re.search(r"构造|construct", lowered):
        return "construction"
    if re.search(r"证明|试证|prove|show\s+that|establish", lowered):
        return "proof"
    if re.search(r"fourier|series|sum|级数|求和", lowered):
        return "series"
    if re.search(r"coordinate|point|saddle|maximum|minimum|坐标|极值|鞍点", lowered):
        return "classification_or_points"
    if re.search(r"error|accuracy|remainder|误差|余项", lowered):
        return "bound"
    return "expression"


def _heuristic_target(problem: str) -> str:
    for pattern in (
        r"(?:求|计算|求解|find|compute|solve)\s*([^。；;\n]+)",
        r"(?:证明|prove)\s*([^。；;\n]+)",
        r"(?:最终答案|answer)\s*[:：]?\s*([^。；;\n]+)",
    ):
        match = re.search(pattern, problem, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "unknown"


def _infer_domain(problem: str) -> str:
    if re.search(r"整数|正整数|integer|\\mathbb\{Z\}", problem, flags=re.IGNORECASE):
        return "integer"
    if re.search(r"复数|complex|\\mathbb\{C\}|z\b", problem, flags=re.IGNORECASE):
        return "complex"
    if re.search(r"矩阵|matrix", problem, flags=re.IGNORECASE):
        return "matrix"
    if re.search(r"实数|real|\\mathbb\{R\}", problem, flags=re.IGNORECASE):
        return "real"
    return "unknown"


def _list_field(value: Any, *, split_commas: bool = False) -> list[str]:
    text = str(value or "").strip()
    if not text or text.lower() in {"none", "unknown", "无", "没有"}:
        return []
    separator = r"[,，;；]" if split_commas else r"[;；]"
    lines = re.split(r"\r?\n", text)
    if len(lines) == 1:
        lines = re.split(separator, text)
    items = []
    for line in lines:
        item = re.sub(r"^\s*(?:[-*•]+|\d+[.)、])\s*", "", line).strip()
        if item and item.lower() not in {"none", "unknown"}:
            items.append(item)
    return list(dict.fromkeys(items))


def _initial_proof_obligations(parsed: ParsedProblem) -> list[Dict[str, Any]]:
    required = list(parsed.root_goal_spec.required_obligations or [])
    if required and any(isinstance(item, dict) for item in required):
        obligations: list[Dict[str, Any]] = []
        for item in required:
            if not isinstance(item, dict):
                continue
            obligation = dict(item)
            obligation.setdefault("id", f"goal_{len(obligations) + 1}")
            obligation.setdefault(
                "goal",
                str(parsed.target or "").strip() or "prove the target statement",
            )
            obligation.setdefault("status", "open")
            obligations.append(obligation)
        if obligations:
            return obligations
    if parsed.answer_type not in PROOF_TASK_TYPES:
        return []
    goal = str(parsed.target or "").strip() or "prove the target statement"
    return [
        {
            "id": "goal_1",
            "goal": goal,
            "status": "open",
        }
    ]


def _initial_root_obligations(parsed: ParsedProblem) -> list[Dict[str, Any]]:
    """Normalize completion requirements for every task type.

    Proof obligations are proof-workflow details. Root obligations instead
    describe what must be answered, so computations and constructions need
    them as well.
    """

    required = list(parsed.root_goal_spec.required_obligations or [])
    obligations: list[Dict[str, Any]] = []
    for index, raw in enumerate(required, start=1):
        if isinstance(raw, dict):
            item = dict(raw)
            obligation_id = str(
                item.get("obligation_id") or item.get("id") or f"root_{index}"
            ).strip()
            goal = str(
                item.get("goal") or item.get("description") or parsed.target or ""
            ).strip()
            required_flag = bool(item.get("required", True))
        else:
            label = str(raw or "").strip()
            obligation_id = label if label and label != "close_root_goal" else f"root_{index}"
            goal = str(parsed.target or label or "answer the original problem").strip()
            required_flag = True
        obligations.append({
            "obligation_id": obligation_id or f"root_{index}",
            "goal": goal,
            "status": "open",
            "required": required_flag,
            "closure_fact_ids": [],
        })
    if not obligations:
        obligations.append({
            "obligation_id": "root_1",
            "goal": str(parsed.target or "answer the original problem").strip(),
            "status": "open",
            "required": True,
            "closure_fact_ids": [],
        })
    return obligations


def _model_response_trace(response: ModelResponse) -> Dict[str, Any]:
    content = response.content or ""
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(content),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }


def _extraction_model_trace(
    selected_response: ModelResponse | None,
    responses: list[ModelResponse],
) -> Dict[str, Any]:
    if selected_response is None:
        return {}
    trace = _model_response_trace(selected_response)
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    for response in responses:
        response_usage = response.usage.to_dict()
        for field_name in usage:
            usage[field_name] += int(response_usage.get(field_name, 0) or 0)
    trace["request_count"] = len(responses)
    trace["usage"] = usage
    return trace
