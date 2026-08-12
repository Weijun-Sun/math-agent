"""以受控原生工具形式暴露的本地 LLM 助手。"""

from __future__ import annotations

from copy import deepcopy
import json
import re
from typing import Any

from math_agent.request_contract import build_chat_request, request_summary
from .code_agent import CodeAgentLLM, solve_code_agent_tool_schema
from math_agent.agent_algorithms.schemas.model_response_adapter import (
    normalize_model_response,
    safe_assistant_history_message,
)


SOLVE_LOCAL_GOAL_TOOL_DESCRIPTION = (
    "把当前步骤的一个自包含局部数学目标交给下级推理助手。"
    "适用：证明片段、引理、公式推导、构造、反例或局部计算，且输入条件和输出要求完整。"
    "不适用：整道题、题意理解、解题路线选择、多个相互依赖的目标、最终答案整理、全局验证，"
    "或需要猜测缺失条件的任务。调用后只返回一个候选局部产物；该产物默认未验证，"
    "不能直接当作题面事实。"
)

SOLVE_LOCAL_GOAL_PARAMETER_DESCRIPTIONS = {
    "local_goal": (
        "必填。一个且仅一个局部目标。写清对象、符号、量词、已知条件、范围和边界；"
        "不能写整道题、‘请解决此题’或多个并列目标。"
    ),
    "context": (
        "必填。只提供完成该目标所需的题面条件、定义和已验证前置事实；"
        "不得放入未验证猜想、解题计划或让助手自行补全的条件；无额外事实填写 none。"
    ),
    "expected_output": (
        "必填。写明唯一需要返回的产物和格式，并列出必须出现的证明步骤、检查或见证；"
        "若是枚举/反例/残差，必须给范围和输出内容；有限样例不得表述为一般性证明。"
    ),
}


LOCAL_HELPER_PROMPT = r"""
你是分阶段数学求解系统中的下级助手 LLM。主 LLM 是控制器，它通过 local_goal、context
和 expected_output 向你委派一个局部推理任务；这三个字段是本轮唯一权威任务说明。

你只负责解决该局部任务，并通过 submit_local_result 返回一个候选产物。局部推理方法由你选择。
若系统提供 solve_code_agent，且任务中确实包含有界、可执行的计算，你可以在私有上下文中调用它，
使用其实际执行结果，再综合出所需的局部结论。不要让主控制器管理你的内部代码调用；成功计算过的
结果不得重复计算。

代码工具的明确边界：当目标是已给定数据、公式、范围和边界条件下的精确计算、有限枚举、矩阵/图
算法、反例搜索或小规模验证时可以调用；当目标是证明、选定理、建模、解释概念、规划路线、整合
答案，或信息不全、规模无界、需要文件/网络/随机近似时不得调用。有限计算只能作为证据，不能替代
一般性证明。

不得解决整道原题，不得规划后续步骤，不得验证或提升事实状态，不得整理系统最终答案，不得虚构
缺失假设，也不得依赖本轮未提供的题面。助手调用成功只表示产生了候选局部结果；是否可提升为事实
由系统后续验证决定。

若任务是证明或推导，result 必须包含实际局部论证，包括假设、关键推导、必要分类和
expected_output 要求的结论。若任务是计算或枚举，应包含计算值以及 expected_output 要求的见证或
检查。局部契约要求论证时，不得用一句无依据的断言代替完整结果。

若信息不足、必要计算无法完成或结论无法证明，请调用 submit_local_result，令 status=uncertain，
并准确说明尚未解决的局部缺口；否则令 status=success。只返回一个原生工具调用，不输出正文或 Markdown。
"""


SUBMIT_LOCAL_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_local_result",
        "description": (
            "向主控制器返回且仅返回一个与 local_goal 对应的候选产物。"
            "此调用只结束助手的私有推理，不验证结果、不结束计划步骤，也不提交最终答案。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": (
                        "expected_output 要求的完整局部结果。应包含主控制器使用该候选产物所需的"
                        "证明、推导、构造检查、计算见证，或准确的未解决缺口。"
                    ),
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "uncertain"],
                    "description": (
                        "success 表示助手已产生所需局部结果；uncertain 表示仍有明确的局部缺口。"
                        "两种状态都不会自动把结果提升为已验证事实。"
                    ),
                },
            },
            "required": ["result", "status"],
            "additionalProperties": False,
        },
    },
}


def local_result_tool_schema() -> dict[str, Any]:
    """为助手提交工具返回原生 tools schema。"""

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
    r")\b|证明|推导|导出|说明|论证|定理|引理|必要性|充分性|归纳|反证|分类|上界|下界|终止",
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
    r")\b|计算|求值|精确值|数值|枚举|计数|矩阵|行列式|多项式|递推|动态规划|状态空间|"
    r"图算法|最短路|最长路|连通|匹配|网络流|最大流|最小割|染色|生成树|概率|期望|积分|微分|"
    r"求根|残差|优化|反例|见证|有限检查|小规模|遍历|搜索|构造",
    re.IGNORECASE,
)
_BOUNDED_NUMERIC_EVIDENCE_RE = re.compile(
    r"\b("
    r"compute|calculate|evaluate|enumerate|brute\s+force|finite\s+check|"
    r"small\s+values|for\s+n\s*=|simulate|simulation|counterexample|"
    r"determinant|matrix|recurrence|dynamic\s+programming|subset|bitmask|"
    r"state\s+space|bfs|dfs|matching|flow|path|coloring|construction|witness|"
    r"reachable|markov|residual|small.n|base\s+case"
    r")\b|计算|求值|精确值|枚举|计数|有限检查|小规模|矩阵|行列式|递推|动态规划|状态空间|"
    r"图|路径|匹配|网络流|染色|构造|见证|反例|可达|残差|基例|求根|积分|概率",
    re.IGNORECASE,
)


def _should_offer_code_agent(local_goal: str, expected_output: str, context: str) -> bool:
    """为定义完整的有限计算开放私有代码工具。

    证明任务只有在明确要求有限枚举、基本情形检查、反例搜索、残差计算等具体
    产物时才开放代码工具；这些产物不能代替一般性证明。不存在具体有限计算的
    证明义务仍由局部推理助手处理。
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
    """封装助手客户端及其私有代码计算子代理。"""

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
        """清除该助手的私有对话及其嵌套代码代理上下文。"""

        self.conversation_messages = []
        self.last_request_summary = {}
        if self.code_agent_llm is not None:
            self.code_agent_llm.reset_context()

    def solve_local_goal(
        self,
        local_goal: str,
        context: str = "",
        expected_output: str = "局部数学结论",
    ) -> dict[str, str]:
        """使用一个原生提交工具求解自包含的局部子问题。"""

        goal_text = str(local_goal or "").strip()
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        prompt = (
            f"局部目标：\n{goal_text}\n\n"
            f"必要的局部上下文：\n{str(context or '').strip() or 'none'}\n\n"
            f"预期结果形式：\n{str(expected_output or '').strip() or '局部数学结论'}"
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
                            "上一次原生工具调用因截断已被丢弃。请缩短参数，使用完整且严格的 JSON 参数，"
                            "并且只调用一个当前可用工具。"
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
                            "只返回一个原生工具调用。仅在 solve_code_agent 可用且任务属于数值计算时调用它；"
                            "否则调用 submit_local_result。"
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
                        "content": "修正工具参数，并且只调用一个当前可用工具。",
                    }
                )
                continue

            if call.name == "solve_code_agent":
                if self.code_agent_llm is None:
                    messages.append(
                        {
                            "role": "user",
                            "content": "代码工具当前不可用，请以 uncertain 状态提交局部结果。",
                        }
                    )
                    continue
                arguments = call.parsed_arguments
                try:
                    code_result = self.code_agent_llm.solve_code_agent(
                        calculation_task=str(arguments.get("calculation_task") or ""),
                        verified_input_data=str(arguments.get("verified_input_data") or ""),
                        required_output=str(
                            arguments.get("required_output") or "已计算的局部结果"
                        ),
                        execution_constraints=str(
                            arguments.get("execution_constraints") or ""
                        ),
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
                            "数值只能取自代码助手的执行输出，不得重新计算。现在调用 submit_local_result "
                            "提交局部结论；若计算失败，则以 uncertain 状态提交。"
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
                    "content": "只能调用 solve_code_agent 或 submit_local_result。",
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
