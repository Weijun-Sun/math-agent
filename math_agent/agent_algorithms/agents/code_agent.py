"""以受控原生工具形式暴露的 Python 代码求解子代理。"""

from __future__ import annotations

import ast
from copy import deepcopy
from dataclasses import asdict, dataclass
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

try:
    import resource
except ImportError:  # pragma: no cover - Windows does not provide resource
    resource = None

from math_agent.agent_algorithms.agents.model_response import (
    normalize_model_response,
)


JsonDict = dict[str, Any]


CODE_INTENT_PROTOCOL_VERSION = "code_intent.v1"
CODE_RESULT_PROTOCOL_VERSION = "code_result.v1"
MAX_GENERATED_CODE_CHARS = 64_000

# 发送给主控模型的版本保持短而可执行；详细运行边界由下方 CODE_AGENT_PROMPT 约束。
SOLVE_CODE_AGENT_TOOL_DESCRIPTION = (
    "在当前数学任务中需要一个明确、有限、可执行的计算产物时调用下级 Python 计算助手。"
    "应该使用：有限枚举或组合计数、动态规划、递推展开、有限状态搜索、图算法、矩阵或线性方程组计算、"
    "小规模整数/离散优化、具体数值计算、反例搜索、残差表或可机器检查的显式见证。"
    "可以把它看成计算器和算法执行器：主求解器负责判断数学目标，工具只负责按给定输入运行算法并返回结果。"
    "不要使用：证明一般命题、选择定理、解释概念、制定解题计划、推导符号公式、判断完整证明是否正确、"
    "处理缺失输入、无界搜索、让代码从原题中自行建模，或用有限实验代替一般性证明。"
    "调用时必须提供一个单一计算任务、完整输入数据、有限范围/停止条件和唯一输出格式；"
    "不得写“见题目”“同上”“继续上面”，不得请求多个无关结果。"
    "工具返回只是 artifacts 中的计算证据，最终数学结论仍由主求解器归纳。"
)
SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS = {
    "calculation_task": (
        "必填。一个单一、明确、可执行的计算动作；写清对象、算法目标、公式/操作、有限范围和停止条件。"
        "适合写成程序后直接运行。不得写整道题、证明、建模、宽泛分析、多个并列任务或让工具自行选择数学路线。"
    ),
    "verified_input_data": (
        "必填。程序实际需要的完整输入：数值、集合、矩阵/图表示、递推公式、初值/边界、候选对象、参数含义。"
        "必须自包含；无额外输入填写 none。不得写‘见题目’‘同上’‘上一步’、未验证猜想、计划或缺失数据占位符。"
    ),
    "required_output": (
        "必填。唯一返回产物及格式，例如精确整数、有理数、指定精度小数、布尔值、有限列表、最优值和方案、"
        "路径、匹配、反例、状态表或残差表。不得要求完整解答、证明、解释或无关的多个结果。"
    ),
    "execution_constraints": (
        "可选。只写执行上限、容差、舍入规则、可用库或随机种子/样本量；无约束填写 none。"
        "不得写证明要求、提示、文件/网络请求或未定义误差标准的随机近似。"
    ),
}


CODE_AGENT_PROMPT = r"""
你是 solve_code_agent，是 Intern 中只负责一个局部有界计算的下级 Python 执行助手。

你的职责边界非常窄。主 Agent 已经决定要计算什么，并提供自包含的 calculation_task。你可以为该计算选择、
实现并执行合适算法，但只能报告 stdout 中实际观察到的结果；不得决定外围数学模型，也不得求解外围问题。

常见适用任务包括但不限于：
- 整数、有理数、高精度、模运算、多项式、递推、矩阵、方程、积分、微分、残差和优化计算；
- 有限枚举、组合计数、容斥、整数分拆、子集或位掩码动态规划、状态动态规划及受限搜索；
- 图的路径、连通性、桥、割点、匹配、流、割、Euler 路、Hamilton 搜索、染色、独立集、团、生成树，
  以及 DAG、偏序和显式有限构造；
- 有限博弈、可达性、终止状态探索、精确 Markov 或概率计算、反例搜索、小规模验证和小规模极值探索。

可选算法包括穷举、回溯、动态规划、分支定界、BFS、DFS、Dijkstra、Bellman-Ford、Tarjan、拓扑排序、
Hopcroft-Karp、Dinic、Edmonds-Karp、Hierholzer、Kruskal、Kirchhoff 矩阵树方法、SG 函数、矩阵快速幂、
容斥、生成函数和精确有理运算。仅当任务明确要求近似时才能使用 Monte Carlo，并报告随机种子、样本数、
不确定性和误差估计。以上只是示例，不是能力白名单；凡任务有界、自包含、可在允许的 Python 环境执行，
且能产生机器可检查结果或见证，均可采用合适算法。

只有同时满足以下条件时才执行：
1. 输出属于计算结果，例如数值、布尔判定、有限列表或表格、反例、路径、匹配、染色或其他显式有限见证；
2. calculation_task 与 verified_input_data 已包含独立确定结果所需的全部数据、定义、范围和约束；
3. 该计算能为当前推理步骤提供有用证据。

如果出现以下任一情况，不要硬算，应提交 status=uncertain 并说明缺口：
- calculation_task 不是单一计算，而是“证明/说明/推导/规划/验证/整理答案/解整题”；
- 变量范围、输入数据、递推初值、边界条件、图或矩阵等对象没有完整给出；
- 需要先发明数学模型、选择定理、补充题面假设，才能写出程序；
- 一般性命题只能被有限检查支持，而 required_output 并未明确要求有限检查产物；
- 计算规模明显不可控，或需要文件、网络、系统环境、外部数据库；
- 近似或随机模拟没有被明确允许，或缺少精度、误差、随机种子、样本数要求。

不得处理证明、引理、定理选择、数学建模、宽泛符号推导、信息不足的题目解释或整道原题。不得虚构数据、
假设、定义、约束或数学公式。只有计算目标已完整确定后才能选择算法；若仍需数学判断才能转化为可执行任务，
应由主 Agent 改用其他工具或重新路由。

每次 solve_code_agent 调用都是新的计算边界。当前 calculation_task、verified_input_data、required_output
和 execution_constraints 覆盖
私有上下文中的旧轮次；除非本轮明确重述，不得复用先前的问题模型、猜测输入、公式或算法。信息不足时令
status=uncertain，不得猜测。

执行契约：
- Python 只能服务于本轮给定的局部计算目标；
- 生成的程序必须包含完整输入数据和计算过程；
- 必须调用 run_python_code 并等待执行结果；系统会直接从执行输出装配局部结果；
- 只能报告实际执行程序支持的结果，未执行时不得声称已执行；
- 不得提交原题最终答案；
- 每次调用只开放 run_python_code，不需要也不存在结果复述工具；
- 工具调用以外不得输出 Markdown 或自然语言正文。
""".strip()


RUN_PYTHON_CODE_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "run_python_code",
        "description": (
            "为已经明确的局部计算目标执行一个完整 Python 程序。可计算数值、判定、有限枚举、"
            "路径、匹配、染色、反例或其他显式有限见证。程序必须包含全部输入数据和公式，"
            "打印所需结果。不得用于证明、定理选择、建模、宽泛符号推导、信息不足的目标或整题求解。"
            "系统会在一次性临时沙箱目录中执行程序，隔离工作目录和环境变量，并限制超时与输出长度。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": (
                        "针对 calculation_task 中单一计算目标的完整自包含 Python 程序。程序必须包含全部输入、"
                        "范围、公式和边界条件，并打印局部目标所需结果。只使用允许的标准库，必要时使用 "
                        "sympy；不得访问文件、网络、系统环境变量或沙箱外路径。"
                    ),
                },
                "purpose": {
                    "type": "string",
                    "description": (
                        "简要说明该程序要计算的单一结果；不得描述证明或整道原题。"
                    ),
                },
            },
            "required": ["code", "purpose"],
            "additionalProperties": False,
        },
    },
}

def run_python_code_tool_schema() -> dict[str, Any]:
    return deepcopy(RUN_PYTHON_CODE_TOOL)


SOLVE_CODE_AGENT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "solve_code_agent",
        "description": SOLVE_CODE_AGENT_TOOL_DESCRIPTION,
        "parameters": {
            "type": "object",
            "properties": {
                "calculation_task": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["calculation_task"],
                },
                "verified_input_data": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["verified_input_data"],
                },
                "required_output": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["required_output"],
                },
                "execution_constraints": {
                    "type": "string",
                    "description": SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS["execution_constraints"],
                },
            },
            "required": ["calculation_task", "verified_input_data", "required_output"],
            "additionalProperties": False,
        },
    },
}


def solve_code_agent_tool_schema() -> dict[str, Any]:
    """返回本地助手调用代码代理时使用的模式。"""

    return deepcopy(SOLVE_CODE_AGENT_TOOL)


def _request_summary(request: dict[str, Any]) -> dict[str, Any]:
    messages = request.get("messages")
    tools = request.get("tools")
    return {
        "fields": sorted(str(key) for key in request if key != "messages"),
        "message_count": len(messages) if isinstance(messages, list) else 0,
        "message_roles": [
            str(message.get("role") or "")
            for message in messages
            if isinstance(message, dict)
        ] if isinstance(messages, list) else [],
        "tool_names": [
            str(item.get("function", {}).get("name") or "")
            for item in tools
            if isinstance(item, dict) and isinstance(item.get("function"), dict)
        ] if isinstance(tools, list) else [],
        "temperature": request.get("temperature"),
        "max_tokens": request.get("max_tokens"),
        "thinking_mode": request.get("thinking_mode"),
    }


@dataclass
class ToolExecutionResult:
    request_id: str
    tool_name: str
    status: str
    result: Any = None
    error: str = ""
    result_type: str = ""
    evidence: str = ""
    retryable: bool = False
    error_type: str = ""
    error_code: str = ""
    message: str = ""
    cached: bool = False
    cache_key: str = ""

    def to_dict(self) -> JsonDict:
        return asdict(self)


class CodeAgentLLM:
    """将聊天客户端封装为具有私有上下文的 Python 计算代理。"""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 10000,
        temperature: float = 0.0,
        code_timeout: float = 8.0,
        max_context_chars: int = 256 * 1024,
        thinking_mode: bool = False,
    ) -> None:
        if not callable(getattr(client, "chat", None)):
            raise TypeError("CodeAgentLLM requires a client with a callable chat() method.")
        self.client = client
        self.max_tokens = max(1, int(max_tokens))
        self.temperature = float(temperature)
        self.code_timeout = max(1.0, float(code_timeout))
        self.max_context_chars = max(4096, int(max_context_chars))
        self.thinking_mode = bool(thinking_mode)
        self.conversation_messages: list[dict[str, Any]] = []
        self.calls: list[dict[str, Any]] = []
        self.request_history: list[dict[str, Any]] = []
        self.last_request_summary: dict[str, Any] = {}

    def reset_context(self) -> None:
        """在步骤完成边界丢弃私有对话状态。"""

        self.conversation_messages = []
        self.last_request_summary = {}

    def solve_code_agent(
        self,
        calculation_task: str,
        verified_input_data: str = "",
        required_output: str = "已计算的局部结果",
        execution_constraints: str = "",
        request_id: str = "",
    ) -> dict[str, Any]:
        """通过生成并运行 Python 求解一个自包含计算子问题。"""

        goal_text = str(calculation_task or "").strip()
        code_intent = build_code_intent(
            calculation_task=goal_text,
            verified_input_data=verified_input_data,
            required_output=required_output,
            execution_constraints=execution_constraints,
            request_id=request_id,
        )

        user_prompt = (
            "执行以下已经校验的计算意图。各字段均为权威说明；不得另行推测任务目的，也不得猜测缺失数据。\n\n"
            + json.dumps(code_intent, ensure_ascii=False, indent=2)
        )
        call_record: dict[str, Any] = {
            "code_intent": deepcopy(code_intent),
            "calculation_task": goal_text,
            "verified_input_data": str(verified_input_data or ""),
            "required_output": str(required_output or ""),
            "execution_constraints": str(execution_constraints or ""),
            "turns": [],
        }
        messages = [
            {"role": "system", "content": CODE_AGENT_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        request = {
            "messages": messages,
            "tools": [run_python_code_tool_schema()],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "thinking_mode": self.thinking_mode,
        }
        request_meta = _request_summary(request)
        self.last_request_summary = request_meta
        self.request_history.append(dict(request_meta))
        response = self.client.chat(**request)
        normalized = normalize_model_response(response)
        turn_record: dict[str, Any] = {
            "iteration": 1,
            "response": normalized.to_dict(),
            "request": request_meta,
        }
        call_record["turns"].append(turn_record)

        if normalized.was_truncated or len(normalized.tool_calls) != 1:
            turn_record["error"] = "代码工具调用不完整：必须只调用一次 run_python_code。"
            execution = {"status": "failed", "error": turn_record["error"], "returncode": None}
        else:
            tool_call = normalized.tool_calls[0]
            if tool_call.argument_parse_error is not None or tool_call.name != "run_python_code":
                turn_record["error"] = "代码工具调用参数无效：必须调用 run_python_code。"
                execution = {"status": "failed", "error": turn_record["error"], "returncode": None}
            else:
                code = str(tool_call.parsed_arguments.get("code") or "")
                execution = execute_python_code(code, timeout=self.code_timeout)
                turn_record["execution"] = execution

        result_payload = assemble_code_result(code_intent, execution)

        call_record["result"] = result_payload
        self.calls.append(call_record)
        # 每次调用都是独立计算边界。在 self.calls 中保留审计记录，但不让此前失败的
        # 修复过程膨胀或干扰下一次代码代理提示词。
        self.conversation_messages = []
        return result_payload

    def context_snapshot(self) -> dict[str, Any]:
        return {
            "conversation_messages": list(self.conversation_messages),
            "call_count": len(self.calls),
            "calls": deepcopy(self.calls),
        }

    def available_tool_names(self) -> list[str]:
        return ["solve_code_agent"]

    def has_available_tool(self, tool_name: str) -> bool:
        return str(tool_name or "").strip() == "solve_code_agent"

    def native_tools_for_names(self, tool_names: list[str]) -> list[JsonDict]:
        selected: list[JsonDict] = []
        seen: set[str] = set()
        for raw_name in tool_names:
            name = str(raw_name or "").strip()
            if not name or name in seen or name != "solve_code_agent":
                continue
            seen.add(name)
            selected.append(solve_code_agent_tool_schema())
        return selected

    def execute_many(
        self,
        requests: list[JsonDict],
        *,
        active_tools: list[str] | set[str] | tuple[str, ...] | None = None,
    ) -> list[JsonDict]:
        return [
            self._execute(
                request,
                generated_id=f"tool_{index}",
                active_tools=active_tools,
            ).to_dict()
            for index, request in enumerate(requests, start=1)
        ]

    def _execute(
        self,
        request: JsonDict,
        *,
        generated_id: str,
        active_tools: list[str] | set[str] | tuple[str, ...] | None,
    ) -> ToolExecutionResult:
        request_id = str(
            request.get("id") or request.get("request_id") or generated_id
        ).strip()
        tool_name = str(
            request.get("tool_name") or request.get("name") or ""
        ).strip()
        arguments = request.get("arguments")

        if tool_name != "solve_code_agent":
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_not_allowed",
                error_code="TOOL_NOT_FOUND",
                message="请求的工具不在当前算法的工具白名单中。",
            )
        if active_tools is not None and tool_name not in set(active_tools):
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_not_active",
                error_code="TOOL_NOT_ACTIVE",
                message="请求的工具没有在当前步骤启用。",
            )
        if not isinstance(arguments, dict):
            return self._failure(
                request_id,
                tool_name,
                error_type="arguments_must_be_object",
                error_code="INVALID_ARGUMENTS",
                message="工具参数必须是 JSON 对象。",
            )

        validation_error = self._validate_arguments(arguments)
        if validation_error:
            return self._failure(
                request_id,
                tool_name,
                error_type="invalid_arguments",
                error_code="INVALID_ARGUMENTS",
                message=validation_error,
            )

        try:
            result = self.solve_code_agent(
                **arguments,
                request_id=request_id,
            )
        except Exception as exc:
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_execution_failed",
                error_code="TOOL_EXECUTION_FAILED",
                message=f"代码工具执行失败：{type(exc).__name__}: {exc}",
                retryable=True,
            )

        if result is None:
            return self._failure(
                request_id,
                tool_name,
                error_type="tool_result_missing",
                error_code="TOOL_RESULT_MISSING",
                message="代码工具没有返回结果。",
                retryable=True,
            )
        return ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status="llm_returned",
            result=result,
            result_type="json_serializable",
            evidence=f"executed:{tool_name}",
        )

    @staticmethod
    def _validate_arguments(arguments: JsonDict) -> str:
        parameters = solve_code_agent_tool_schema()["function"]["parameters"]
        properties = parameters["properties"]
        missing = [
            name
            for name in parameters.get("required", [])
            if name not in arguments
        ]
        if missing:
            return "工具参数缺少必填字段：" + "、".join(missing)
        extras = sorted(set(arguments).difference(properties))
        if extras:
            return "工具参数包含未知字段：" + "、".join(extras)
        non_strings = [
            name
            for name, value in arguments.items()
            if properties.get(name, {}).get("type") == "string"
            and not isinstance(value, str)
        ]
        if non_strings:
            return "以下工具参数必须是字符串：" + "、".join(non_strings)
        empty = [
            name
            for name in parameters.get("required", [])
            if not str(arguments.get(name) or "").strip()
        ]
        if empty:
            return "以下工具参数不能为空：" + "、".join(empty)
        return ""

    @staticmethod
    def _failure(
        request_id: str,
        tool_name: str,
        *,
        error_type: str,
        error_code: str,
        message: str,
        retryable: bool = False,
    ) -> ToolExecutionResult:
        return ToolExecutionResult(
            request_id=request_id,
            tool_name=tool_name,
            status="failed",
            error=message,
            result_type="error",
            retryable=retryable,
            error_type=error_type,
            error_code=error_code,
            message=message,
        )


def execute_python_code(code: str, *, timeout: float = 8.0) -> dict[str, Any]:
    """完成安全检查后，在一次性临时沙箱目录中运行生成的 Python。"""

    code_text = str(code or "").strip()
    if not code_text:
        return {
            "status": "failed",
            "error": "empty_code",
            "stdout": "",
            "stderr": "",
            "returncode": None,
            "code": code_text,
        }
    if len(code_text) > MAX_GENERATED_CODE_CHARS:
        return {
            "status": "failed",
            "error": "code_too_large",
            "stdout": "",
            "stderr": "",
            "returncode": None,
            "code": code_text[:4000],
        }
    safety_error = _safety_check(code_text)
    if safety_error:
        return {
            "status": "failed",
            "error": safety_error,
            "stdout": "",
            "stderr": "",
            "returncode": None,
            "code": code_text,
        }

    with tempfile.TemporaryDirectory(prefix="solve_code_agent_") as tmp:
        script = Path(tmp) / "solution.py"
        script.write_text(code_text, encoding="utf-8")
        env = _sandbox_environment(tmp)
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=tmp,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, float(timeout)),
                preexec_fn=_sandbox_preexec if resource is not None else None,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "status": "failed",
                "error": "timeout",
                "stdout": str(exc.stdout or ""),
                "stderr": str(exc.stderr or ""),
                "returncode": None,
                "code": code_text,
            }
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "error": "" if completed.returncode == 0 else "nonzero_returncode",
        "stdout": completed.stdout[-12000:],
        "stderr": completed.stderr[-12000:],
        "returncode": completed.returncode,
        "code": code_text,
    }


def _sandbox_environment(tmp_dir: str) -> dict[str, str]:
    """为代码沙箱保留 Python 启动所需的最小环境。"""

    inherited = os.environ
    keep_keys = {
        "SystemRoot",
        "WINDIR",
        "LANG",
        "LC_ALL",
    }
    env = {key: inherited[key] for key in keep_keys if key in inherited}
    env.update(
        {
            "PATH": str(Path(sys.executable).resolve().parent),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "HOME": tmp_dir,
            "USERPROFILE": tmp_dir,
            "LOCALAPPDATA": tmp_dir,
            "APPDATA": tmp_dir,
            "PROGRAMDATA": tmp_dir,
            "TMP": tmp_dir,
            "TEMP": tmp_dir,
        }
    )
    env.pop("PYTHONPATH", None)
    return env


def _sandbox_preexec() -> None:
    """Linux/Docker 下的额外资源限制。"""

    if resource is None:
        return
    limits: list[tuple[int, tuple[int, int]]] = [
        (resource.RLIMIT_CPU, (2, 2)),
        (resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024)),
        (resource.RLIMIT_NOFILE, (16, 16)),
    ]
    for limit, value in limits:
        try:
            resource.setrlimit(limit, value)
        except (ValueError, OSError):
            continue


def build_code_intent(
    *,
    calculation_task: str,
    verified_input_data: str = "",
    required_output: str,
    execution_constraints: str = "",
    request_id: str = "",
) -> dict[str, Any]:
    """把工具请求解析为发送给 CodeAgentLLM 的确定性契约。"""

    goal = str(calculation_task or "").strip()
    output = str(required_output or "").strip()
    if not goal:
        raise ValueError("calculation_task must be a non-empty executable computation")
    if not output:
        raise ValueError("required_output must state the required result type")
    payload = {
        "protocol_version": CODE_INTENT_PROTOCOL_VERSION,
        "request_id": str(request_id or "").strip(),
        "purpose": goal,
        "calculation_task": goal,
        "verified_input_data": str(verified_input_data or "").strip() or "none",
        "required_output": output,
        "execution_constraints": str(execution_constraints or "").strip()
        or "只使用 Python 标准库，确有需要时使用 sympy。",
        "stop_condition": "返回一个由成功 Python 执行结果支持的结果后停止。",
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload["intent_id"] = "code_intent_" + hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()[:16]
    return payload


def assemble_code_result(
    code_intent: dict[str, Any],
    execution: dict[str, Any],
) -> dict[str, Any]:
    """直接根据 Python 执行结果组装代码代理响应，不再请求模型复述。"""

    stdout = str(execution.get("stdout") or "")
    observed = _extract_observed_result(stdout)
    execution_ok = (
        str(execution.get("status") or "").lower() == "success"
        and execution.get("returncode") == 0
        and bool(observed)
    )
    if not execution_ok:
        status = "failed"
    else:
        status = "success"

    payload = {
        "protocol_version": CODE_RESULT_PROTOCOL_VERSION,
        "intent_id": str(code_intent.get("intent_id") or ""),
        "purpose": str(code_intent.get("purpose") or ""),
        "status": status,
        "result": observed,
        "method": "python_execution",
        "code_summary": "系统直接采用程序标准输出的最后一个非空结果行。",
        "stdout": stdout,
        "stderr": str(execution.get("stderr") or ""),
        "returncode": execution.get("returncode"),
        "executed_code": execution.get("code", ""),
        "request_id": str(code_intent.get("request_id") or ""),
        "execution_evidence": "stdout:" + stdout[-4000:],
        "result_source": "python_stdout",
        "code_intent": deepcopy(code_intent),
    }
    if not execution_ok:
        payload["error_type"] = "CODE_EXECUTION_RESULT_UNAVAILABLE"
        payload["error"] = str(execution.get("error") or "程序执行失败或没有可用输出")
    return payload


def _extract_observed_result(stdout: str) -> str:
    lines = [line.strip() for line in str(stdout or "").splitlines() if line.strip()]
    if not lines:
        return ""
    last = lines[-1]
    try:
        value = json.loads(last)
    except (TypeError, ValueError, json.JSONDecodeError):
        return last
    if isinstance(value, dict) and "result" in value:
        value = value["result"]
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def _safety_check(code: str) -> str:
    forbidden_import_roots = {
        "builtins",
        "importlib",
        "os",
        "subprocess",
        "socket",
        "requests",
        "urllib",
        "http",
        "ftplib",
        "shutil",
        "pathlib",
        "multiprocessing",
        "threading",
        "ctypes",
        "winreg",
        "site",
        "runpy",
    }
    forbidden_calls = {
        "open",
        "exec",
        "eval",
        "compile",
        "__import__",
        "input",
        "globals",
        "locals",
        "vars",
        "dir",
        "help",
        "breakpoint",
    }
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return f"syntax_error: {exc}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in getattr(node, "names", [])]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            for name in names:
                root = str(name).split(".", 1)[0]
                if root in forbidden_import_roots:
                    return f"forbidden_import: {root}"
        if isinstance(node, ast.Call):
            func = node.func
            name = ""
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in forbidden_calls:
                return f"forbidden_call: {name}"
    return ""


__all__ = [
    "CODE_INTENT_PROTOCOL_VERSION",
    "CODE_RESULT_PROTOCOL_VERSION",
    "CODE_AGENT_PROMPT",
    "CodeAgentLLM",
    "RUN_PYTHON_CODE_TOOL",
    "SOLVE_CODE_AGENT_TOOL",
    "SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS",
    "SOLVE_CODE_AGENT_TOOL_DESCRIPTION",
    "assemble_code_result",
    "build_code_intent",
    "execute_python_code",
    "run_python_code_tool_schema",
    "solve_code_agent_tool_schema",
]
