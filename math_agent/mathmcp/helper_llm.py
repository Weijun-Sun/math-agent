"""Local LLM helper exposed as one controlled MathMCP tool."""

from __future__ import annotations

import inspect
import re
from typing import Any

from math_agent.modeling import intern_s_extra_body
from math_agent.schemas.model_response_adapter import normalize_model_response


ANSWER_BEGIN = "[[ANSWER_BEGIN]]"
ANSWER_END = "[[ANSWER_END]]"

LOCAL_HELPER_PROMPT = r"""
你是数学局部问题求解助手。

只解决用户提供的局部数学问题，不推测原题背景，不扩展任务。

请给出简洁、明确、可直接使用的局部结论，并保留成立所需的必要条件或关键依据。

如果题目信息不足，输出：
CONTEXT_INSUFFICIENT：缺少的具体信息。

系统已经预填[[ANSWER_BEGIN]]，不要重复该标记。

回答结束后单独一行输出：
[[ANSWER_END]]

不要输出Markdown代码块，不要在[[ANSWER_END]]之后输出内容。
"""

_ANSWER_BLOCK_PATTERN = re.compile(
    re.escape(ANSWER_BEGIN) + r"(.*?)" + re.escape(ANSWER_END),
    flags=re.DOTALL,
)


def extract_answer(text: str) -> str:
    """Extract the last non-empty answer block from helper output.

    The prompt treats ``ANSWER_BEGIN`` as prefilled, so the model may return
    only the answer followed by ``ANSWER_END``. Both response shapes are
    accepted, but a missing end marker is always considered a failed helper
    call.
    """

    raw_text = str(text or "")
    matches = _ANSWER_BLOCK_PATTERN.findall(raw_text)
    for content in reversed(matches):
        answer = content.strip()
        if answer:
            return answer

    if ANSWER_END in raw_text and ANSWER_BEGIN not in raw_text:
        answer = raw_text.rsplit(ANSWER_END, 1)[0].strip()
        if answer:
            return answer

    raise RuntimeError(
        "local helper response did not contain a non-empty "
        f"{ANSWER_BEGIN}...{ANSWER_END} block"
    )


class LocalGoalLLM:
    """Wrap the injected chat client as a non-recursive local-goal solver."""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> None:
        if not callable(getattr(client, "chat", None)):
            raise TypeError("LocalGoalLLM requires a client with a callable chat() method.")
        self.client = client
        self.max_tokens = max(1, int(max_tokens))
        self.temperature = float(temperature)

    def solve_local_goal(
        self,
        local_goal: str,
        context: str = "",
        expected_output: str = "local mathematical conclusion",
    ) -> dict[str, Any]:
        """Solve one self-contained local subproblem without seeing the full problem."""
        goal_text = str(local_goal or "").strip()
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        prompt = (
            f"局部问题：\n{goal_text}\n\n"
            f"必要上下文：\n{str(context or '').strip()}\n\n"
            f"期望结果：\n{str(expected_output or '').strip()}"
        )
<<<<<<< HEAD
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
=======
        request: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": LOCAL_HELPER_PROMPT.strip()},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": ANSWER_BEGIN},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        try:
            supported = set(inspect.signature(self.client.chat).parameters)
        except (TypeError, ValueError):
            supported = {"messages", "temperature", "max_tokens"}
        if "extra_body" in supported:
            request["extra_body"] = intern_s_extra_body(enable_thinking=True)
        elif "enable_thinking" in supported:
            request["enable_thinking"] = True
        response = self.client.chat(**request)
        normalized = normalize_model_response(response)
        result = extract_answer(normalized.content or "")
        return {
            "local_goal": goal_text,
            "result": result,
            "source": "helper_llm",
            "status": "llm_returned",
        }
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)


__all__ = [
    "ANSWER_BEGIN",
    "ANSWER_END",
    "LOCAL_HELPER_PROMPT",
    "LocalGoalLLM",
    "extract_answer",
]
