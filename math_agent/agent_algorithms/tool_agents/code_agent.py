"""以受控原生工具形式暴露的 Python 代码求解子代理。"""

from __future__ import annotations

import ast
from copy import deepcopy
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

from math_agent.request_contract import build_chat_request, request_summary
from math_agent.agent_algorithms.schemas.model_response_adapter import (
    ModelResponse,
    normalize_model_response,
    safe_assistant_history_message,
)


CODE_INTENT_PROTOCOL_VERSION = "code_intent.v1"
CODE_RESULT_PROTOCOL_VERSION = "code_result.v1"
MAX_GENERATED_CODE_CHARS = 64_000

SOLVE_CODE_AGENT_TOOL_DESCRIPTION = (
    "只执行一个已经完全定义、规模有上界的确定性计算。"
    "适用：有限图/自动机/关系的枚举或计数；具体矩阵、线性方程组、有限群或有限域运算；"
    "指定节点、步长、容差和格式的数值分析、微分方程或几何坐标计算；有限复形同调数据；"
    "有限分布/马尔可夫链/回归数据的数值统计；以及变量、约束和规模均已给定的小规模离散优化。"
    "不适用：证明一般命题、选择定理或模型、推导公式、解释概念、整题规划、完整证明、"
    "全局性质判断、缺少输入或无界搜索。程序结果只能作为当前步骤的计算证据。"
    "原适用领域清单如下："
    "离散数学：有限图的最短路/连通分量/匹配/网络流/割点/桥/欧拉路、有限图着色与团搜索、"
    "DAG 动态规划、有限自动机状态遍历、布尔真值表、有限关系闭包、递推计数、容斥和有限反例枚举；"
    "抽象代数：给定有限群或置换的 Cayley 运算、子群/陪集/元素阶枚举，有限域上的多项式运算、"
    "线性码距离和有限群作用的轨道计算；不得用枚举代替群论一般性证明；"
    "高等代数：给定具体矩阵的精确秩/行列式/特征多项式/逆矩阵、线性方程组、Jordan 或 Smith 数据、"
    "矩阵函数取值和有限维线性变换的数值检查；"
    "数值分析：已指定函数、节点、步长和容差时的插值、求根、求积、线性系统迭代、ODE/PDE 网格计算、"
    "误差/残差和收敛阶实验；必须报告步长、容差和误差定义；"
    "常微分方程、偏微分方程：只做已给初值/边值、方程、区域、离散格式和步长下的数值轨迹、残差或稳定性样本，"
    "不能替代存在唯一性、正则性或一般稳定性证明；"
    "微分几何：给定参数化或度量的具体点上计算切向量、第一/第二基本形式、Christoffel 符号、曲率、"
    "测地线数值轨迹或坐标变换后的张量分量，不能用采样证明全局几何性质；"
    "拓扑学：有限单纯/胞腔复形的边界矩阵、Euler 示性数、Betti 数和小规模同调群计算，不能代替一般同伦或同调证明；"
    "概率论、随机过程：给定有限分布、转移矩阵或状态空间的概率/期望/协方差、有限 Markov 链状态、"
    "吸收概率和指定样本模拟；随机模拟必须给出样本数、随机种子和误差要求；"
    "统计推断、线性回归：给定数据表计算正规方程、QR/SVD 拟合、残差、似然、标准误、置信区间和检验统计量，"
    "不能让代码选择统计模型或解释因果结论；"
    "运筹学：变量、目标、约束和规模已给定时进行小规模线性/整数规划枚举、背包、运输、指派、调度、路径和库存递推，"
    "不能让代码自行建模或在没有规模上界时盲目搜索；"
    "通用适用条件：所有输入数据、符号定义、变量范围、公式、边界/初始条件、精度要求和输出形式均已给出。"
    "未列出的纯理论领域默认不调用代码工具；只有主 Agent 明确拆出上述类型的有界计算子任务时才例外。"
    "不得用于：证明一般命题或替代证明；推导引理和公式；选择定理、数学模型或解题路线；"
    "解释概念、理解题意、验证完整证明或整理最终答案；处理缺少输入或范围的任务；"
    "从整道原题自行提取多个子任务；用有限样例声称无限或一般性结论成立；"
    "执行规模无明确上界的搜索，或未给出误差要求的随机模拟。"
    "每次只提交一个局部计算，并返回一种明确产物，例如数值、判定、有限列表、反例、"
    "路径、匹配、染色、最优值或显式构造。"
)

SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS = {
    "calculation_task": (
        "必填。填写程序必须完成的一个具体计算动作，例如‘枚举给定 12 个顶点图的全部最大匹配并返回大小’"
        "或‘用给定递推和初值计算第 100 项模 1000000007 的值’。必须写清计算对象、操作、有限范围和停止点。"
        "不能填写整道原题、证明/说明/推导任务、宽泛目标（如‘分析这个图’‘验证结论’）、多个并列任务，"
        "也不能要求代码自行选定理、建模或补充缺失条件。"
    ),
    "verified_input_data": (
        "必填。填写程序运行所需且已经由题面或已验证步骤确定的完整输入：数值、矩阵/图的明确表示、"
        "集合与范围、函数或递推公式、初值/边界条件、参数含义和必要前置事实。无额外输入时填写 none。"
        "若任务是残差或可行性检查，可以传入候选对象，但必须明确标注‘待检查对象’，不能把它写成已确认事实。"
        "不能粘贴整道原题、解题计划、自然语言背景、未验证猜想、缺失数据的占位符，"
        "也不能写‘见题目’‘同上’或让代码自行从上下文猜测输入。"
    ),
    "required_output": (
        "必填。填写本次计算唯一需要返回的具体产物及格式，例如精确整数、有理数、保留 12 位的小数、"
        "布尔判定、最优值及对应方案、反例对象、路径顶点序列、匹配边集或残差表，并注明必要精度和排序规则。"
        "不能填写‘完整解答’‘证明成立’‘给出分析’等非计算产物，不能预先写入希望得到的答案，"
        "也不能要求同时返回与 calculation_task 无关的多个结果。"
    ),
    "execution_constraints": (
        "可选。只填写影响算法执行的限制：最大枚举规模、时间/迭代上限、允许的库、精确或近似计算方式、"
        "数值容差、舍入规则以及随机模拟的种子/样本量/误差要求；没有额外限制时填写 none 或省略。"
        "不能填写数学证明要求、解题提示、最终答案格式、与任务无关的环境要求，不能请求文件、网络、"
        "外部程序或未声明误差标准的随机近似。"
    ),
}

# 发送给主控模型的版本保持短而可执行；详细运行边界由下方 CODE_AGENT_PROMPT 约束。
SOLVE_CODE_AGENT_TOOL_DESCRIPTION = (
    "只执行一个输入完整、范围有限的确定性计算。适用于有限枚举/计数、具体矩阵或图运算、"
    "递推、有限状态转移、指定参数的数值计算和小规模离散优化。"
    "不适用于证明一般命题、选择定理或模型、解释概念、整题规划、全局判断、缺失输入或无界搜索。"
    "返回值只能是当前步骤需要的一个可检查计算产物。"
)
SOLVE_CODE_AGENT_PARAMETER_DESCRIPTIONS = {
    "calculation_task": (
        "必填。一个具体计算动作；写清对象、公式/操作、全部有限范围和停止条件。"
        "不得写整道题、证明、建模、宽泛目标或多个并列任务。"
    ),
    "verified_input_data": (
        "必填。程序实际需要的完整数据、定义、矩阵/图表示、集合范围、初值/边界和参数含义。"
        "无额外输入填写 none；不得写‘见题目’‘同上’、猜想、计划或缺失数据占位符。"
    ),
    "required_output": (
        "必填。唯一返回产物及格式，例如精确值、指定精度小数、布尔值、有限列表、路径、匹配或残差表。"
        "不得要求完整解答、证明或无关的多个结果。"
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
        request = build_chat_request(
            messages,
            tools=[run_python_code_tool_schema()],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            thinking_mode=self.thinking_mode,
        )
        request_meta = request_summary(request)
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


def _assistant_message(response: ModelResponse) -> dict[str, Any]:
    return safe_assistant_history_message(response, content_limit=1200)


def _trim_messages(
    messages: list[dict[str, Any]],
    *,
    max_messages: int,
    max_chars: int,
) -> list[dict[str, Any]]:
    trimmed = [dict(message) for message in messages if isinstance(message, dict)]
    while len(trimmed) > 2 and (
        len(trimmed) > max(2, max_messages)
        or sum(len(json.dumps(item, ensure_ascii=False, default=str)) for item in trimmed)
        > max(1000, max_chars)
    ):
        trimmed.pop(0)
        while trimmed and trimmed[0].get("role") in {"assistant", "tool"}:
            trimmed.pop(0)
    return trimmed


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
