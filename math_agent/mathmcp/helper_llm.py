"""Local LLM helper exposed as one controlled native tool."""

from __future__ import annotations

from copy import deepcopy
import json
import re
from typing import Any

from math_agent.request_contract import build_chat_request, request_summary
from math_agent.mathmcp.code_agent import CodeAgentLLM, solve_code_agent_tool_schema
from math_agent.schemas.model_response_adapter import (
    normalize_model_response,
    safe_assistant_history_message,
)


SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION = (
    "Delegate one self-contained reasoning task from the active Step to the subordinate Helper LLM. "
    "The Main LLM remains the Controller. Required: local_goal, admitted context, and "
    "expected_output. The Helper may use its private solve_code_agent tool for bounded "
    "computation and stops after one Candidate Artifact. "
    "Do not delegate planning, verification, final formatting, or multiple Steps."
)

SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS = {
    "local_goal": (
        "Required. One self-contained claim, computation, construction, or counterexample "
        "task from the active Step, with all symbols and quantifiers defined."
    ),
    "context": (
        "Required. Only extracted conditions, hard constraints, definitions, and admitted "
        "predecessor Facts needed by local_goal; use 'none' when empty."
    ),
    "expected_output": (
        "Required. The result type and supporting proof, checks, or witnesses needed to "
        "satisfy this Step. Stop after this one output."
    ),
}


LOCAL_HELPER_PROMPT = r"""
You are the subordinate Helper LLM in a staged mathematical solving system.
The Main LLM is the Controller. It delegates one local reasoning task to you
through local_goal, context, and expected_output. Those fields are authoritative.

Your responsibility is to solve only that local task and return one
Candidate Artifact through submit_local_result. You may choose the local reasoning method.
When solve_code_agent is exposed and a bounded executable calculation is needed,
you may call it in your private context, consume its observed result, and then
synthesize the requested local conclusion. Do not ask the Main Controller to
manage your internal code call. Do not recompute a successful code result.

Do not solve the complete original problem, plan later Steps, verify or promote
Facts, format the final system answer, invent missing assumptions, or rely on
problem text that was not supplied. A successful Helper call means only that a
candidate local result was produced; the Harness decides whether it can become
a Fact.

For a proof or derivation task, result must contain the actual local argument,
including the assumptions, key deductions, necessary cases, and conclusion
required by expected_output. For a computation or enumeration task, include the
computed values and the witnesses or checks requested by expected_output. Do not
replace the result with a one-sentence claim when the local contract requires
supporting reasoning.

If the supplied information is insufficient, a required calculation cannot be
performed, or the conclusion cannot be justified, call submit_local_result with
status=uncertain and state the precise unresolved local gap. Otherwise use
status=success. Return exactly one native tool call and no prose or Markdown.
"""


SUBMIT_LOCAL_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_local_result",
        "description": (
            "Return exactly one Candidate Artifact for the assigned local_goal to the "
            "Main Controller. This closes only the Helper's private reasoning call; it "
            "does not verify the result, close the plan Step, or submit the final answer."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": (
                        "The complete local result required by expected_output. Include "
                        "the proof, derivation, construction checks, computed witnesses, "
                        "or precise unresolved gap needed for the Main Controller to use "
                        "this Candidate Artifact."
                    ),
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "uncertain"],
                    "description": (
                        "success means the Helper produced the requested local result; "
                        "uncertain means a precise local gap remains. Neither status "
                        "promotes the result to a Verified Fact."
                    ),
                },
            },
            "required": ["result", "status"],
            "additionalProperties": False,
        },
    },
}


def local_result_tool_schema() -> dict[str, Any]:
    """Return a fresh OpenAI-compatible schema for the helper submit tool."""

    return deepcopy(SUBMIT_LOCAL_RESULT_TOOL)


def _parse_local_result(response: Any) -> dict[str, str]:
    normalized = normalize_model_response(response)
    if len(normalized.tool_calls) != 1:
        raise RuntimeError("local helper must return exactly one submit_local_result tool call")

    call = normalized.tool_calls[0]
    if call.name != "submit_local_result":
        raise RuntimeError(f"local helper returned unexpected tool: {call.name}")
    if call.argument_parse_error is not None:
        raise RuntimeError(f"invalid submit_local_result arguments: {call.argument_parse_error}")

    arguments = call.parsed_arguments
    result = str(arguments.get("result") or "").strip()
    status = str(arguments.get("status") or "").strip().lower()
    if not result:
        raise RuntimeError("submit_local_result.result must be a non-empty string")
    if status not in {"success", "uncertain"}:
        raise RuntimeError("submit_local_result.status must be success or uncertain")
    return {"result": result, "status": status}


_PROOF_OR_DERIVATION_RE = re.compile(
    r"\b("
    r"prove|proof|show\s+that|establish|derive|characteri[sz]e|classif(?:y|ication)|"
    r"lemma|induction|pigeonhole|contradiction|invariant|termination|terminates|"
    r"bounded|upper\s+bound|lower\s+bound|necessary|sufficient"
    r")\b",
    re.IGNORECASE,
)
_EXPLICIT_NUMERIC_WORK_RE = re.compile(
    r"\b("
    r"compute|calculate|evaluate|enumerate|brute\s+force|count|number\s+of|"
    r"determinant|matrix|recurrence|dynamic\s+programming|finite\s+check|"
    r"small\s+values|for\s+n\s*=|expectation|average|probability|sum\s+over|"
    r"subset|bitmask|state\s+space|bfs|dfs|shortest\s+path|longest\s+path|"
    r"connectivity|connected\s+component|articulation|bridge|matching|network\s+flow|"
    r"minimum\s+cut|maximum\s+flow|euler|hamilton|coloring|independent\s+set|"
    r"clique|spanning\s+tree|topological|integer\s+partition|inclusion.exclusion|"
    r"surject|game|grundy|reachable|markov|counterexample|construct|witness|"
    r"root|integral|differentiat|optimi[sz]|residual|modular|high.precision"
    r")\b",
    re.IGNORECASE,
)
_BOUNDED_NUMERIC_EVIDENCE_RE = re.compile(
    r"\b("
    r"compute|calculate|evaluate|enumerate|brute\s+force|finite\s+check|"
    r"small\s+values|for\s+n\s*=|simulate|simulation|counterexample|"
    r"determinant|matrix|recurrence|dynamic\s+programming|subset|bitmask|"
    r"state\s+space|bfs|dfs|matching|flow|path|coloring|construction|witness|"
    r"reachable|markov|residual|small.n|base\s+case"
    r")\b",
    re.IGNORECASE,
)


def _should_offer_code_agent(local_goal: str, expected_output: str, context: str) -> bool:
    """Expose private code for bounded computation, including proof evidence.

    A proof task may legitimately need finite enumeration, base-case checks,
    counterexample search, or another executable calculation. The code agent
    may supply that evidence, but it must not replace the general proof. Broad
    proof obligations with no bounded numeric subtask remain with the Helper.
    """

    combined = "\n".join(
        [
            str(local_goal or ""),
            str(expected_output or ""),
            str(context or ""),
        ]
    )
    has_numeric_target = bool(_EXPLICIT_NUMERIC_WORK_RE.search(combined))
    has_proof_shape = bool(_PROOF_OR_DERIVATION_RE.search(combined))
    has_bounded_numeric_evidence = bool(_BOUNDED_NUMERIC_EVIDENCE_RE.search(combined))
    if has_proof_shape and not has_bounded_numeric_evidence:
        return False
    return has_numeric_target


class LocalGoalLLM:
    """Wrap the helper client and its private code-computation subagent."""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 3072,
        temperature: float = 0.2,
        code_agent_llm: CodeAgentLLM | None = None,
        max_iterations: int = 4,
        thinking_mode: bool = False,
    ) -> None:
        if not callable(getattr(client, "chat", None)):
            raise TypeError("LocalGoalLLM requires a client with a callable chat() method.")
        self.client = client
        self.max_tokens = max(1, int(max_tokens))
        self.temperature = float(temperature)
        self.code_agent_llm = code_agent_llm
        self.max_iterations = max(1, int(max_iterations))
        self.thinking_mode = bool(thinking_mode)
        self.conversation_messages: list[dict[str, Any]] = []
        self.request_history: list[dict[str, Any]] = []
        self.last_request_summary: dict[str, Any] = {}

    def reset_context(self) -> None:
        """Clear this helper's private dialogue and its nested code-agent context."""

        self.conversation_messages = []
        self.last_request_summary = {}
        if self.code_agent_llm is not None:
            self.code_agent_llm.reset_context()

    def solve_local_goal(
        self,
        local_goal: str,
        context: str = "",
        expected_output: str = "local mathematical conclusion",
    ) -> dict[str, str]:
        """Solve one self-contained local subproblem using one native submit tool."""

        goal_text = str(local_goal or "").strip()
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        prompt = (
            f"Local goal:\n{goal_text}\n\n"
            f"Necessary local context:\n{str(context or '').strip() or 'none'}\n\n"
            f"Expected result form:\n{str(expected_output or '').strip() or 'local mathematical conclusion'}"
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": LOCAL_HELPER_PROMPT.strip()},
            {"role": "user", "content": prompt},
        ]
        self.conversation_messages = list(messages)
        code_was_successful = False
        allow_code_agent = _should_offer_code_agent(
            goal_text,
            str(expected_output or ""),
            str(context or ""),
        )

        for _ in range(self.max_iterations):
            tools = [local_result_tool_schema()]
            if (
                allow_code_agent
                and self.code_agent_llm is not None
                and not code_was_successful
            ):
                tools = [solve_code_agent_tool_schema(), local_result_tool_schema()]

            request = build_chat_request(
                messages,
                tools=tools,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                thinking_mode=self.thinking_mode,
            )
            request["request_label"] = "local_goal_llm"
            request_meta = request_summary(request)
            self.last_request_summary = request_meta
            self.request_history.append(dict(request_meta))
            response = self.client.chat(**request)
            normalized = normalize_model_response(response)
            self.conversation_messages = list(messages)
            if normalized.was_truncated:
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "The previous native tool call was truncated and discarded. "
                            "Call exactly one available tool with shorter, complete "
                            "strict-JSON arguments."
                        ),
                    }
                )
                continue
            if len(normalized.tool_calls) != 1:
                messages.append(_assistant_message(normalized))
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Return exactly one native tool call. Use solve_code_agent for "
                            "numeric work only when it is available, otherwise use "
                            "submit_local_result."
                        ),
                    }
                )
                continue

            call = normalized.tool_calls[0]
            messages.append(_assistant_message(normalized))
            if call.argument_parse_error is not None:
                messages.append(
                    {
                        "role": "user",
                        "content": "Fix the tool arguments and call exactly one available tool.",
                    }
                )
                continue

            if call.name == "solve_code_agent":
                if self.code_agent_llm is None:
                    messages.append(
                        {
                            "role": "user",
                            "content": "The code tool is unavailable. Submit uncertain.",
                        }
                    )
                    continue
                arguments = call.parsed_arguments
                try:
                    code_result = self.code_agent_llm.solve_code_agent(
                        local_goal=str(arguments.get("local_goal") or ""),
                        context=str(arguments.get("context") or ""),
                        expected_output=str(
                            arguments.get("expected_output") or "computed local result"
                        ),
                        constraints=str(arguments.get("constraints") or ""),
                        request_id=call.call_id,
                    )
                except Exception as exc:
                    code_result = {
                        "status": "failed",
                        "result": f"code agent error: {type(exc).__name__}: {exc}",
                    }
                code_was_successful = (
                    str(code_result.get("status") or "").lower() == "success"
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.call_id,
                        "name": "solve_code_agent",
                        "content": json.dumps(code_result, ensure_ascii=False, default=str),
                    }
                )
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "Use the code-agent output as the only source for numeric values. "
                            "Do not recompute. Now call submit_local_result with the local "
                            "conclusion, or submit uncertain if the computation failed."
                        ),
                    }
                )
                continue

            if call.name == "submit_local_result":
                result = _parse_local_result(normalized)
                self.conversation_messages = list(messages)
                return result

            messages.append(
                {
                    "role": "user",
                    "content": "Use only solve_code_agent or submit_local_result.",
                }
            )

        raise RuntimeError("local helper did not submit a result within its iteration budget")


def _assistant_message(response: Any) -> dict[str, Any]:
    return safe_assistant_history_message(response, content_limit=1200)


__all__ = [
    "LOCAL_HELPER_PROMPT",
    "LocalGoalLLM",
    "SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS",
    "SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION",
    "SUBMIT_LOCAL_RESULT_TOOL",
    "local_result_tool_schema",
]
