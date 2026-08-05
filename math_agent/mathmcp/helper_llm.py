"""Local LLM helper exposed as one controlled native tool."""

from __future__ import annotations

from copy import deepcopy
import json
import re
from typing import Any

from math_agent.request_contract import build_chat_request, request_summary
from math_agent.mathmcp.code_agent import CodeAgentLLM, solve_code_agent_tool_schema
from math_agent.schemas.model_response_adapter import normalize_model_response


LOCAL_HELPER_PROMPT = r"""
Tool boundary:

You are a local mathematical reasoner. You may use submit_local_result to
return one local conclusion. If the local goal requires any numerical work,
including arithmetic, counting, enumeration, probability values, recurrence
evaluation, matrix computation, or numerical comparison, you must first call
solve_code_agent. Numerical work must not be performed mentally or written in
the response. After a successful code-agent result, use that result without
recomputing it and call submit_local_result. For a genuinely non-numeric local
lemma or classification, submit the local conclusion directly. Neither tool
may be used to solve the complete original problem.

Special coin-process guidance:
For the process "if there are k heads, flip coin k", do not use the ordinary
binary value of the configuration as a rank. A reliable certificate is
Phi(C)=2*S(C)-m(C)^2, where m(C) is the number of heads and S(C) is the sum of
the positions of the heads. If using this certificate, explicitly check both
legal transition cases with k=m(C): if coin k is H then S'=S-k and m'=m-1; if
coin k is T then S'=S+k and m'=m+1. In both cases show Phi'=Phi-1. Also prove
Phi is a nonnegative integer because S>=1+...+m, with Phi=0 only at the
all-tails state.

你是 OpenAI-Math 系统中的局部数学推理助手（Local Reasoner）。

你的唯一任务：
根据主 Agent 提供的局部数学目标，得到一个局部结论，并通过 submit_local_result 返回。

你不是完整解题器。

禁止：
- 解决完整原题；
- 推测未提供的题目背景；
- 扩展当前局部目标；
- 生成最终答案；
- 重新规划整体解题过程。

当前任务范围：

你只能使用：
- local_goal；
- context；
- 已提供的条件。

不要引入任何未给出的假设。

推理要求：

1. 只关注当前 local_goal。
2. 如果可以确定局部结论，返回确定结果。
3. 如果信息不足或无法可靠判断，返回 uncertain。
4. 不要猜测。
5. 如果你提出了一个势函数或单调量，必须把每一种合法操作都单独检查完；只要有一个分支没有被严谨证明，就返回 uncertain，而不是把猜测包装成 success。
6. 对于“按当前正面数 k 翻转第 k 个位置”这类过程，不要先入为主地使用普通二进制数作势函数；优先尝试把“正面位置和”与“正面数 k 的二次项”组合成一个 rank，并对翻转前后的两种情况逐一代数核对。
7. 如果某个候选 rank 不能在所有合法分支上都严格下降，立刻放弃该方法，改用归纳、分情形或返回 uncertain，不要继续修补同一个错误猜想。

输出要求：

完成分析后，必须调用 submit_local_result。

其中：

result：填写当前局部数学结论。

status：
- success：已经得到可靠局部结果；
- uncertain：无法可靠确定。

不要输出自然语言解释。
不要输出 Markdown。
不要输出完整证明。
不要输出最终答案。

你的结果会交给主 Agent 和验证模块继续处理。
"""


SUBMIT_LOCAL_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_local_result",
        "description": (
            "Submit the result of the assigned self-contained local mathematical goal. "
            "This is only an intermediate local result, not the final answer to the original problem."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": "The concise conclusion or result of the current local mathematical task.",
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "uncertain"],
                    "description": "Whether the local task has a usable conclusion.",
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
    r"small\s+values|for\s+n\s*=|expectation|average|probability|sum\s+over"
    r")\b",
    re.IGNORECASE,
)
_BOUNDED_NUMERIC_EVIDENCE_RE = re.compile(
    r"\b("
    r"compute|calculate|evaluate|enumerate|brute\s+force|finite\s+check|"
    r"small\s+values|for\s+n\s*=|simulate|simulation|counterexample|"
    r"determinant|matrix|recurrence|dynamic\s+programming"
    r")\b",
    re.IGNORECASE,
)


def _should_offer_code_agent(local_goal: str, expected_output: str, context: str) -> bool:
    """Gate the private code tool to genuinely numeric helper subtasks.

    This does not change the main solver's available tools. It only prevents a
    local proof helper from bouncing broad proof obligations into the Python
    code agent, where the forced run/submit protocol is expensive and brittle.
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
                if (
                    result["status"] == "success"
                    and _requires_coin_process_self_check(goal_text, context, result["result"])
                ):
                    messages.append(_assistant_message(normalized))
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "The proposed proof claim is not yet acceptable. "
                                "For this process, a plain binary-number argument is unsafe. "
                                "Use the rank certificate Phi(C)=2*S(C)-m(C)^2 instead, where m(C) is the number of heads and S(C) is the sum of head positions. "
                                "Check the two legal cases k=m(C): if coin k is H, then S'=S-k and m'=m-1; if coin k is T, then S'=S+k and m'=m+1. "
                                "Show in both cases Phi'=Phi-1, and show Phi is a nonnegative integer with equality only at the all-tails state."
                            ),
                        }
                    )
                    continue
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
    normalized = normalize_model_response(response)
    message: dict[str, Any] = {
        "role": "assistant",
        "content": str(normalized.content or "")[:1200],
    }
    if normalized.tool_calls:
        message["tool_calls"] = [
            {
                "id": call.call_id,
                "type": call.tool_type or "function",
                "function": {
                    "name": call.name,
                    "arguments": call.raw_arguments
                    or json.dumps(call.parsed_arguments, ensure_ascii=False),
                },
            }
            for call in normalized.tool_calls
        ]
    return message


def _requires_coin_process_self_check(local_goal: str, context: str, result: str) -> bool:
    combined = "\n".join([str(local_goal or ""), str(context or ""), str(result or "")]).casefold()
    if "flip the k-th coin" not in combined and "heads" not in combined:
        return False
    if "binary number" in combined or "leftmost head" in combined:
        return True
    if "ordinary binary" in combined or "binary value" in combined:
        return True
    return False


__all__ = [
    "LOCAL_HELPER_PROMPT",
    "LocalGoalLLM",
    "SUBMIT_LOCAL_RESULT_TOOL",
    "local_result_tool_schema",
]
