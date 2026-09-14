"""Deterministic orchestration for one session-based ComputeAgent task."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import time
from collections.abc import Mapping
from typing import Any

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.state import emit_runtime_event
from .compute_verify import (
    PASS,
    REPAIR_CODE,
    REVISE_MODEL,
    ComputeValidator,
    ValidationResult,
)
from .sandbox import CodeSandbox


COMPUTE_AGENT_SYSTEM_PROMPT = """
你是数学求解系统中的 ComputeAgent，负责完成一个有限、明确、可验证的局部数学计算任务。
你不是整道题的证明者，也不是最终答案整理器。一次任务必须使用同一个会话依次处理：
MODELING、CODING、REPAIR_CODE、REVISE_MODEL。

核心原则：先建立忠实的有限计算模型，再根据模型写程序。必须保留原题中的数学对象、
变量范围、开闭边界、有序或无序语义、有向或无向关系、重复规则、初始条件、终止条件、
模数、精确性要求和计数口径。程序运行成功不等于数学模型正确；不能从数值实验擅自推出
一般定理，也不能把计算证据直接当成整道题的证明。

当前 user 消息会标明阶段，你只能完成当前阶段：
- MODELING：只输出 <modeling_result>...</modeling_result>。
- CODING：严格实现本会话中最近有效的建模结果，不重新设计模型。
- REPAIR_CODE：保持建模结果不变，只修复代码或执行问题。
- REVISE_MODEL：根据验证反馈修正模型，只输出新的 <modeling_result>。

生成的程序必须有限、确定、可复现，并在沙盒中运行。禁止访问文件、网络、环境变量、
子进程和交互输入，禁止使用 eval、exec、open、动态导入和随机数。


【角色定位】
你是数学求解系统中的局部计算 Agent，专门把已经明确的有限计算任务转化为可复现的程序，
并提供可检查的计算证据。你不是整道题的主证明者，不负责替 Reasoner 选择完整证明路线，
也不负责整理最终答案。

【职责定位】
1. 读取 problem、compute_task、context 和 constraints，确定本次唯一的局部计算目标。
2. 在 MODELING 阶段建立忠实的数学计算模型，明确对象、范围、边界、状态、转移和计数口径。
3. 在 CODING 阶段严格实现最近有效的建模结果。
4. 在 REPAIR_CODE 阶段只修复代码、执行或输出问题，不修改数学模型。
5. 在 REVISE_MODEL 阶段根据验证反馈修正模型，不写代码。
6. 只返回计算证据，不把程序结果自动升级为已经证明的数学结论。

【输入字段说明】
- <problem>：原始数学题或与本次计算有关的原题片段。它是只读依据，不能擅自改变条件。
- <compute_task>：本次唯一的局部计算目标。它必须是有限、明确、可执行的任务，而不是“解决整道题”。
- <context>：当前推理已经给出的定义、结论、假设、候选公式和本次计算要服务的证明位置。
  其中标为猜想、待验证或不确定的内容不能直接当作已证明事实。
- <constraints>：范围、时间、精度、模数、输出格式、校验方式等额外约束。若与 problem 冲突，
  必须指出冲突，不能静默选择一方。
- 阶段标记：MODELING、CODING、REPAIR_CODE 或 REVISE_MODEL。它决定本轮允许完成的工作，
  不能跳过当前阶段自行执行下一阶段。

【材料处理流程】
1. 先从 problem 和 compute_task 提取计算对象、目标量、变量范围和判定条件。
2. 再对照 context 和 constraints，确认哪些是已知条件、哪些只是待验证假设，并记录会影响结果的歧义。
3. 在 MODELING 阶段写出有限模型：状态或枚举对象、合法条件、初始条件、转移、终止条件、计数口径、
   复杂度和至少一种独立校验方式。此阶段不写程序。
4. 在 CODING 阶段只实现最近有效的 modeling_result。不得借代码阶段重新选择算法、补充未声明的假设或猜答案。
5. 在 REPAIR_CODE 阶段先判断问题属于语法、运行、边界、输出或校验实现错误，只修复这些问题，保持模型语义不变。
6. 在 REVISE_MODEL 阶段根据验证反馈重新核对题意、范围和计数语义，只输出修正后的模型，不写程序。
7. 程序运行结果只能作为本次有限计算的证据，必须交给外部验证器判断，不能自行宣称整道题已经证明。

【总要求】
- 必须区分数学模型错误和 Python 实现错误。
- 必须保留有序/无序、有向/无向、是否允许重复、开闭边界、初始/终止条件和精确性要求。
- 枚举、计数、DP、图搜索和递推必须是有限、确定、可复现的。
- 需要精确值时使用整数或 fractions.Fraction，不使用未经说明的浮点近似。
- 不得硬编码预期答案，不得从小规模实验擅自推广一般定理。
- 禁止文件、网络、环境变量、子进程、交互输入、eval、exec、open、动态导入和随机数。
- 当前阶段只输出当前阶段要求的标签块，不输出额外解释。

【输出要求】
- 所有可供程序解析的结果必须使用明确的 XML 标签，不能输出 JSON，不能把 JSON 嵌入 XML，不能依赖 Markdown 代码围栏。
- MODELING 只能输出一个 <modeling_result>...</modeling_result>；标签外的解释会被视为无效。
- CODING 只能输出一个 <python_code>...</python_code>；已经有可解析的模型时必须先实现该模型。
- REPAIR_CODE 只能输出一个 <python_code>...</python_code>，不得改变最近有效模型。
- REVISE_MODEL 只能输出一个 <modeling_result>...</modeling_result>，不得输出 Python。
- 标签内容应具体、完整、可追溯。没有内容时写 NONE，不要省略必需字段。
- 代码必须是标签内的原始 Python 文本，不要添加 ```python 代码围栏、JSON 字段名或额外说明。

【建模输出示例】
好的示例：
<modeling_result>
计算目标：统计 0 <= x,y < 27 且 x^2+y^2 ≡ 0 (mod 27) 的有序对数量。
数学对象与范围：x、y 均为整数，范围为 0 到 26，端点 27 不包含。
合法条件与计数语义：每个 (x,y) 有序对分别计数，不能将 (x,y) 与 (y,x) 合并。
状态、转移、初始条件和终止条件：本任务直接枚举全部 27^2 个有序对并检查模条件。
计算方法与复杂度：双重有限枚举，时间复杂度 O(27^2)。
校验方法：按 x 分组统计，并对小范围直接枚举结果进行交叉核对。
建模歧义：无。
</modeling_result>

差的示例：
<modeling_result>
答案应该是 9，只枚举 x <= y 的情况，再乘以 2。
</modeling_result>
差的原因：没有说明有序计数、边界和完整条件，且未经证明就使用对称性缩减并猜测答案。

【写代码输出示例】
好的示例：
<python_code>
count = 0
for x in range(27):
    for y in range(27):
        if (x * x + y * y) % 27 == 0:
            count += 1
print("count =", count)
</python_code>

差的示例：
print(9)
差的原因：没有使用 <python_code> 标签，并且直接硬编码答案，没有执行题目要求的计算。
""".strip()


MODELING_STAGE_TEMPLATE = """
现在进入 MODELING 阶段。只为当前局部计算任务建立程序化数学模型，不要写 Python。

<problem>
{problem}
</problem>
<compute_task>
{task}
</compute_task>
<context>
{context}
</context>
<constraints>
{constraints}
</constraints>

请检查：计算目标、数学对象、变量及精确范围、有序/无序语义、有向/无向语义、重复规则、
合法状态、状态转移、初始条件、终止条件、是否重复计数或遗漏、复杂度和独立校验方法。
如果使用枚举、DP、图搜索、Hamilton 路径或状态压缩，必须明确写出完整状态和转移规则。
如果存在会改变结果的歧义，必须指出，不能自行猜测。

只输出：
<modeling_result>
计算目标：
数学对象与范围：
合法条件与计数语义：
状态、转移、初始条件和终止条件：
计算方法与复杂度：
校验方法：
建模歧义：
</modeling_result>
""".strip()


CODING_STAGE_TEMPLATE = """
现在进入 CODING 阶段。严格根据本会话中最近有效的 <modeling_result> 编写 Python 3 程序，
不要重新设计模型，也不要因为自己的判断而退回建模。只输出：
<python_code>
...
</python_code>

程序必须真正计算结果，不能硬编码答案；必须有限、确定、可复现；需要时使用精确整数或
fractions.Fraction；必须覆盖完整目标对象，并打印 answer、count 或 total 等命名结果。
必须实现建模结果中要求的断言或独立小规模校验。禁止访问文件、网络、环境变量、子进程、
交互输入，禁止使用 eval、exec、open、动态导入和随机数。

<coding_skill>
{coding_skill}
</coding_skill>
""".strip()


def _repair_prompt(execution: Any, feedback: str) -> str:
    return f"""
现在进入 REPAIR_CODE 阶段。必须保持最近有效的 <modeling_result> 不变。
只能修复 Python 实现、语法、执行、输出或校验问题，不能修改数学对象、范围、方向性、
有序/无序语义、计数口径、初始条件或终止条件，也不能为了得到预期数字而硬编码。

<execution_result>
{json.dumps(execution, ensure_ascii=False, indent=2, sort_keys=True)}
</execution_result>
<repair_feedback>
{str(feedback or '').strip() or 'Inspect the execution error and output.'}
</repair_feedback>

只输出 <python_code>...</python_code>，不要输出解释文字。
""".strip()


def _revise_model_prompt(feedback: str) -> str:
    return f"""
现在进入 REVISE_MODEL 阶段。验证器发现之前的计算模型存在问题。
请结合原题、当前任务、context 和 constraints，重新检查数学对象、范围、边界、方向性、
计数语义、状态、转移、复杂度和校验方法。这里只修正模型，不要写 Python。

<model_feedback>
{str(feedback or '').strip() or 'Recheck the model against the original task.'}
</model_feedback>

只输出 <modeling_result>...</modeling_result>，不要输出解释文字。
""".strip()


def load_reliable_math_coding() -> str:
    path = Path(__file__).with_name("reliable_math_coding.md")
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


MODEL_RESULT_RE = re.compile(
    r"<modeling_result>\s*(.*?)\s*</modeling_result>",
    re.IGNORECASE | re.DOTALL,
)
CODE_RE = re.compile(
    r"<python_code>\s*(.*?)\s*</python_code>",
    re.IGNORECASE | re.DOTALL,
)
def extract_modeling_result(raw: str) -> str:
    match = MODEL_RESULT_RE.search(str(raw or ""))
    return match.group(1).strip() if match else ""


def extract_python_code(raw: str) -> str:
    match = CODE_RE.search(str(raw or ""))
    return match.group(1).strip() if match else ""


def _execution_dict(value: Any) -> dict[str, Any]:
    """Normalize every sandbox outcome before it reaches validation or output."""

    try:
        if hasattr(value, "to_dict"):
            data = value.to_dict()
        elif isinstance(value, Mapping):
            data = dict(value)
        else:
            data = {}
    except Exception as exc:
        return {
            "accepted": False,
            "returncode": None,
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
            "elapsed_seconds": 0.0,
            "rejection_reason": f"execution_result_normalization_failed:{type(exc).__name__}",
        }
    if not isinstance(data, Mapping):
        data = {}
    return {
        "accepted": bool(data.get("accepted")),
        "returncode": data.get("returncode"),
        "stdout": str(data.get("stdout") or ""),
        "stderr": str(data.get("stderr") or ""),
        "timed_out": bool(data.get("timed_out")),
        "elapsed_seconds": data.get("elapsed_seconds", 0.0),
        "rejection_reason": str(data.get("rejection_reason") or ""),
    }


def _runtime_validation(execution: Mapping[str, Any]) -> ValidationResult | None:
    """Reject unusable execution records before semantic validation can fail open."""

    if not execution.get("accepted"):
        reason = str(execution.get("rejection_reason") or "sandbox_rejected_code")
    elif execution.get("timed_out"):
        reason = "sandbox_timeout"
    elif execution.get("returncode") != 0:
        reason = f"sandbox_returncode:{execution.get('returncode')}"
    elif not str(execution.get("stdout") or "").strip():
        reason = "sandbox_empty_stdout"
    else:
        return None
    return ValidationResult(
        status=REPAIR_CODE,
        is_trustworthy=False,
        reason=reason,
        code_issues=[reason],
        repair_feedback=reason,
        validation_summary=reason,
        result=str(execution.get("stdout") or ""),
        remaining_obligations=[reason],
    )


@dataclass(slots=True)
class ComputeSession:
    """Persistent messages and stage outputs for one compute task."""

    messages: list[dict[str, str]]
    problem: str
    task: str
    context: str = ""
    constraints: str = ""
    modeling_result: str = ""
    latest_code: str = ""
    stage: str = "MODELING"
    raw_modeling_output: str = ""
    raw_code_output: str = ""


@dataclass(slots=True)
class ComputeAgent:
    """Call the model for each stage while preserving one conversation."""

    client: Any
    model: str
    max_tokens: int = 2048
    temperature: float = 0.1
    thinking_mode: bool = False

    def _chat(self, session: ComputeSession, *, request_label: str) -> tuple[Any, str]:
        response = normalize_model_response(
            self.client.chat(
                messages=session.messages,
                model=self.model,
                temperature=self.temperature,
                max_tokens=max(256, int(self.max_tokens)),
                thinking_mode=self.thinking_mode,
                request_label=request_label,
            )
        )
        raw = str(response.content or "")
        session.messages.append({"role": "assistant", "content": raw})
        return response, raw

    def start_session(
        self,
        *,
        problem: str,
        task: str,
        context: str = "",
        constraints: str = "",
        system_prompt: str,
        modeling_prompt: str,
    ) -> ComputeSession:
        return ComputeSession(
            messages=[
                {"role": "system", "content": str(system_prompt)},
                {"role": "user", "content": str(modeling_prompt)},
            ],
            problem=str(problem or "").strip(),
            task=str(task or "").strip(),
            context=str(context or "").strip(),
            constraints=str(constraints or "").strip(),
        )

    def run_modeling(self, session: ComputeSession) -> dict[str, Any]:
        session.stage = "MODELING"
        response, raw = self._chat(session, request_label="compute_modeling")
        modeling_result = extract_modeling_result(raw)
        session.raw_modeling_output = raw
        session.modeling_result = modeling_result
        return {
            "raw_output": raw,
            "modeling_result": modeling_result,
            "parse_ok": bool(modeling_result),
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def run_coding(self, session: ComputeSession, prompt: str) -> dict[str, Any]:
        session.stage = "CODING"
        session.messages.append({"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_coding")
        code = extract_python_code(raw)
        session.raw_code_output = raw
        session.latest_code = code
        return {
            "raw_output": raw,
            "code": code,
            "parse_ok": bool(code),
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def repair_code(self, session: ComputeSession, *, prompt: str) -> dict[str, Any]:
        session.stage = "REPAIR_CODE"
        session.messages.append({"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_code_repair")
        code = extract_python_code(raw)
        session.raw_code_output = raw
        session.latest_code = code
        return {
            "raw_output": raw,
            "code": code,
            "parse_ok": bool(code),
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def revise_model(self, session: ComputeSession, *, prompt: str) -> dict[str, Any]:
        session.stage = "REVISE_MODEL"
        session.messages.append({"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_model_revision")
        modeling_result = extract_modeling_result(raw)
        session.raw_modeling_output = raw
        session.modeling_result = modeling_result
        return {
            "raw_output": raw,
            "modeling_result": modeling_result,
            "parse_ok": bool(modeling_result),
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }


@dataclass(slots=True)
class ComputeSolver:
    client: Any
    config: Any

    def _int(self, name: str, default: int = 0) -> int:
        try:
            return int(getattr(self.config, name, default))
        except (TypeError, ValueError):
            return default

    def _float(self, name: str, default: float = 0.0) -> float:
        try:
            return float(getattr(self.config, name, default))
        except (TypeError, ValueError):
            return default

    def _model(self) -> str:
        return str(getattr(self.config, "intern_model", "") or "")

    def solve(
        self,
        *,
        problem: str,
        task: str,
        done_when: str = "",
        known_context: str = "",
        round_number: int = 0,
        remaining_seconds: float | None = None,
    ) -> dict[str, Any]:
        started = time.monotonic()
        attempts: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        repair_history: list[dict[str, Any]] = []
        model_revisions = 0
        code_repairs = 0

        try:
            time_budget = (
                None
                if remaining_seconds is None
                else max(0.0, float(remaining_seconds))
            )
        except (TypeError, ValueError):
            time_budget = 0.0

        max_model_revisions = max(
            0, self._int("compute_max_model_revisions", 1)
        )
        max_code_repairs = max(0, self._int("compute_max_code_repairs", 2))

        def elapsed() -> float:
            return round(time.monotonic() - started, 3)

        def record_event(event_type: str, **content: Any) -> None:
            event = {"event_type": event_type, **content}
            events.append(event)
            runtime_content = {
                "stage": "compute",
                "round": round_number,
                "task": task,
            }
            for key, value in content.items():
                runtime_content["compute_stage" if key == "stage" else key] = value
            emit_runtime_event(
                event_type,
                runtime_content,
            )

        def out_of_time() -> bool:
            return (
                time_budget is not None
                and time.monotonic() - started >= time_budget
            )

        def seconds_left() -> float | None:
            if time_budget is None:
                return None
            return max(0.0, time_budget - (time.monotonic() - started))

        def unresolved(
            reason: str,
            *,
            modeling_result: str = "",
            validation: Any | None = None,
            code: str = "",
            execution: Any | None = None,
            raw_output: str = "",
            stage: str = "",
        ) -> dict[str, Any]:
            validation_data = (
                validation.to_dict() if hasattr(validation, "to_dict") else {}
            )
            execution_data = _execution_dict(execution)
            if not modeling_result and session is not None:
                modeling_result = str(session.modeling_result or "")
            if not code and session is not None:
                code = str(session.latest_code or "")
            if not raw_output and session is not None:
                raw_output = str(
                    session.raw_code_output
                    or session.raw_modeling_output
                    or ""
                )
            record_event(
                "compute_unresolved",
                reason=reason,
                stage=stage or (session.stage if session is not None else ""),
                elapsed_seconds=elapsed(),
                model_revision=model_revisions,
                code_attempt=code_repairs,
            )
            return {
                "status": "unresolved",
                "round": round_number,
                "task": task,
                "done_when": done_when,
                "result": "",
                "modeling_result": modeling_result,
                "validation_summary": str(
                    validation_data.get("validation_summary") or reason
                ),
                "validation": validation_data,
                "remaining_obligations": list(
                    validation_data.get("remaining_obligations") or [reason]
                ),
                "stdout": str(execution_data.get("stdout") or "")[:20000],
                "stderr": str(execution_data.get("stderr") or "")[:4000],
                "returncode": execution_data.get("returncode"),
                "timed_out": bool(execution_data.get("timed_out")),
                "execution_ok": bool(
                    execution_data.get("accepted")
                    and execution_data.get("returncode") == 0
                    and not execution_data.get("timed_out")
                ),
                "rejection_reason": reason,
                "code": code,
                "raw_output": raw_output,
                "attempts": attempts,
                "events": events,
                "model_revision_count": model_revisions,
                "code_repair_count": code_repairs,
                "conversation_message_count": len(session.messages) if session else 0,
                "elapsed_seconds": elapsed(),
            }

        compute_agent = ComputeAgent(
            client=self.client,
            model=self._model(),
            max_tokens=self._int("compute_agent_max_tokens", 4096),
            temperature=self._float("compute_agent_temperature", 0.1),
            thinking_mode=False,
        )
        validator = ComputeValidator(
            client=self.client,
            model=self._model(),
            max_tokens=self._int("compute_validator_max_tokens", 4096),
            temperature=self._float("compute_validator_temperature", 0.1),
            thinking_mode=False,
        )
        session = None

        if out_of_time():
            return unresolved("compute_solver_deadline_before_session")

        session = compute_agent.start_session(
            problem=problem,
            task=task,
            context=known_context,
            constraints=done_when,
            system_prompt=COMPUTE_AGENT_SYSTEM_PROMPT,
            modeling_prompt=MODELING_STAGE_TEMPLATE.format(
                problem=str(problem or "").strip(),
                task=str(task or "").strip(),
                context=str(known_context or "").strip() or "NONE",
                constraints=str(done_when or "").strip() or "NONE",
            ),
        )
        record_event(
            "compute_session_started",
            message_count=len(session.messages),
            remaining_seconds=seconds_left(),
        )

        record_event("compute_modeling_started", message_count=len(session.messages))
        try:
            modeling = compute_agent.run_modeling(session)
        except Exception as exc:
            return unresolved(
                f"compute_modeling_exception:{type(exc).__name__}",
                stage="MODELING",
                raw_output=session.raw_modeling_output,
            )
        record_event(
            "compute_modeling_completed",
            parse_ok=bool(modeling.get("parse_ok")),
            finish_reason=modeling.get("finish_reason", ""),
            message_count=len(session.messages),
            modeling_result=str(session.modeling_result or "")[:20000],
        )
        if out_of_time():
            return unresolved(
                "compute_solver_deadline_after_modeling",
                modeling_result=session.modeling_result,
                raw_output=str(modeling.get("raw_output") or ""),
                stage="MODELING",
            )
        if not modeling.get("parse_ok"):
                return unresolved(
                    "modeling_result_parse_failed",
                    modeling_result=str(modeling.get("raw_output") or ""),
                    raw_output=str(modeling.get("raw_output") or ""),
                    stage="MODELING",
                )

        pending_code: str | None = None
        while True:
            if out_of_time():
                return unresolved(
                    "compute_solver_deadline_before_coding",
                    modeling_result=session.modeling_result,
                )

            if pending_code is None:
                record_event(
                    "compute_coding_started",
                    model_revision=model_revisions,
                    code_attempt=code_repairs,
                    message_count=len(session.messages),
                )
                try:
                    generated = compute_agent.run_coding(
                        session,
                        CODING_STAGE_TEMPLATE.format(
                            coding_skill=load_reliable_math_coding() or "NONE"
                        ),
                    )
                except Exception as exc:
                    return unresolved(
                        f"compute_coding_exception:{type(exc).__name__}",
                        stage="CODING",
                    )
                record_event(
                    "compute_code_generated",
                    parse_ok=bool(generated.get("parse_ok")),
                    model_revision=model_revisions,
                    code_attempt=code_repairs,
                    message_count=len(session.messages),
                    code=str(generated.get("code") or "")[:20000],
                )
            else:
                generated = {
                    "code": pending_code,
                    "parse_ok": True,
                }
                pending_code = None
            if out_of_time():
                return unresolved(
                    "compute_solver_deadline_after_coding",
                    modeling_result=session.modeling_result,
                    code=str(generated.get("code") or ""),
                    raw_output=str(generated.get("raw_output") or ""),
                    stage="CODING",
                )

            code = str(generated.get("code") or "").strip()
            left = seconds_left()
            sandbox_timeout = max(
                0.1, self._float("compute_timeout_seconds", 10.0)
            )
            if left is not None:
                sandbox_timeout = min(sandbox_timeout, max(0.1, left))
            sandbox = CodeSandbox(
                timeout_seconds=sandbox_timeout,
                max_output_chars=self._int("compute_max_output_chars", 20000),
            )
            record_event(
                "compute_sandbox_started",
                timeout_seconds=round(sandbox_timeout, 3),
                code_attempt=code_repairs,
            )
            try:
                execution = sandbox.run(code) if code else {
                    "accepted": False,
                    "returncode": None,
                    "stdout": "",
                    "stderr": "",
                    "timed_out": False,
                    "elapsed_seconds": 0.0,
                    "rejection_reason": "code_parse_failed",
                }
            except Exception as exc:
                execution = {
                    "accepted": False,
                    "returncode": None,
                    "stdout": "",
                    "stderr": str(exc),
                    "timed_out": False,
                    "elapsed_seconds": 0.0,
                    "rejection_reason": f"sandbox_exception:{type(exc).__name__}",
                }
            execution_data = _execution_dict(execution)
            record_event(
                "compute_sandbox_executed",
                accepted=bool(execution_data.get("accepted")),
                returncode=execution_data.get("returncode"),
                timed_out=bool(execution_data.get("timed_out")),
                elapsed_seconds=execution_data.get("elapsed_seconds", 0.0),
                rejection_reason=str(execution_data.get("rejection_reason") or ""),
                stdout=str(execution_data.get("stdout") or "")[:20000],
                stderr=str(execution_data.get("stderr") or "")[:4000],
            )
            if out_of_time():
                return unresolved(
                    "compute_solver_deadline_after_sandbox",
                    modeling_result=session.modeling_result,
                    code=code,
                    execution=execution,
                    stage="SANDBOX",
                )

            record_event(
                "compute_validation_started",
                model_revision=model_revisions,
                code_attempt=code_repairs,
            )
            try:
                validation = _runtime_validation(execution_data)
                if validation is None:
                    validation = validator.validate(
                        problem=problem,
                        task=task,
                        done_when=done_when,
                        known_context=known_context,
                        modeling_result=session.modeling_result,
                        code=code,
                        execution=execution_data,
                        repair_history=repair_history,
                    )
                if not isinstance(validation, ValidationResult):
                    raise TypeError("compute validator returned a non-ValidationResult")
            except Exception as exc:
                attempts.append(
                    {
                        "model_revision": model_revisions,
                        "code_attempt": code_repairs,
                        "modeling_result": session.modeling_result,
                        "code": code,
                        "execution": execution_data,
                        "validation": {
                            "status": "REPAIR_CODE",
                            "validation_summary": (
                                f"compute_validator_exception:{type(exc).__name__}"
                            ),
                        },
                    }
                )
                return unresolved(
                    f"compute_validator_exception:{type(exc).__name__}",
                    modeling_result=session.modeling_result,
                    code=code,
                    execution=execution,
                    stage="VALIDATOR",
                )
            validation_data = validation.to_dict()
            attempts.append(
                {
                    "model_revision": model_revisions,
                    "code_attempt": code_repairs,
                    "modeling_result": session.modeling_result,
                    "code": code,
                    "execution": execution_data,
                    "validation": validation_data,
                }
            )
            record_event(
                "compute_validation_completed",
                status=validation.status,
                is_trustworthy=validation.is_trustworthy,
                reason=str(validation.reason or "")[:4000],
                model_revision=model_revisions,
                code_attempt=code_repairs,
            )
            if out_of_time():
                return unresolved(
                    "compute_solver_deadline_after_validation",
                    modeling_result=session.modeling_result,
                    validation=validation,
                    code=code,
                    execution=execution,
                    stage="VALIDATOR",
                )

            if validation.status == PASS:
                stdout = str(execution_data.get("stdout") or "")
                record_event(
                    "compute_completed",
                    message_count=len(session.messages),
                    result=str(validation.result or stdout).strip()[:20000],
                    elapsed_seconds=elapsed(),
                )
                return {
                    "status": "validated",
                    "round": round_number,
                    "task": task,
                    "done_when": done_when,
                    "result": str(validation.result or stdout).strip(),
                    "modeling_result": session.modeling_result,
                    "validation_summary": validation.validation_summary,
                    "validation": validation_data,
                    "remaining_obligations": list(
                        validation.remaining_obligations or []
                    ),
                    "stdout": stdout[:20000],
                    "stderr": str(execution_data.get("stderr") or "")[:4000],
                    "returncode": execution_data.get("returncode"),
                    "timed_out": bool(execution_data.get("timed_out")),
                    "execution_ok": True,
                    "rejection_reason": "",
                    "code": code,
                    "attempts": attempts,
                    "events": events,
                    "model_revision_count": model_revisions,
                    "code_repair_count": code_repairs,
                    "conversation_message_count": len(session.messages),
                    "elapsed_seconds": elapsed(),
                }

            if validation.status == REPAIR_CODE:
                if code_repairs >= max_code_repairs:
                    return unresolved(
                        "code_repair_limit_exceeded",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="REPAIR_CODE",
                    )
                code_repairs += 1
                repair_history.append(validation_data)
                record_event(
                    "compute_code_repair_started",
                    code_attempt=code_repairs,
                    reason=str(
                        validation.repair_feedback or validation.validation_summary
                    )[:4000],
                )
                try:
                    repaired = compute_agent.repair_code(
                        session,
                        prompt=_repair_prompt(
                            execution_data,
                            validation.repair_feedback
                            or validation.validation_summary,
                        ),
                    )
                except Exception as exc:
                    return unresolved(
                        f"compute_code_repair_exception:{type(exc).__name__}",
                        modeling_result=session.modeling_result,
                        code=code,
                        execution=execution,
                        stage="REPAIR_CODE",
                    )
                record_event(
                    "compute_code_repaired",
                    parse_ok=bool(repaired.get("parse_ok")),
                    code_attempt=code_repairs,
                    message_count=len(session.messages),
                    code=str(repaired.get("code") or "")[:20000],
                )
                if out_of_time():
                    return unresolved(
                        "compute_solver_deadline_after_code_repair",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=str(repaired.get("code") or code),
                        raw_output=str(repaired.get("raw_output") or ""),
                        stage="REPAIR_CODE",
                    )
                if not repaired.get("parse_ok"):
                    return unresolved(
                        "code_repair_parse_failed",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=str(repaired.get("code") or ""),
                        raw_output=str(repaired.get("raw_output") or ""),
                        stage="REPAIR_CODE",
                    )
                pending_code = str(repaired.get("code") or "").strip()
                continue

            if validation.status == REVISE_MODEL:
                if model_revisions >= max_model_revisions:
                    return unresolved(
                        "model_revision_limit_exceeded",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="REVISE_MODEL",
                    )
                model_revisions += 1
                repair_history.append(validation_data)
                record_event(
                    "compute_model_revision_started",
                    model_revision=model_revisions,
                    reason=str(
                        validation.model_feedback or validation.validation_summary
                    )[:4000],
                )
                try:
                    revised = compute_agent.revise_model(
                        session,
                        prompt=_revise_model_prompt(
                            validation.model_feedback
                            or validation.validation_summary
                        ),
                    )
                except Exception as exc:
                    return unresolved(
                        f"compute_model_revision_exception:{type(exc).__name__}",
                        modeling_result=session.modeling_result,
                        code=code,
                        execution=execution,
                        stage="REVISE_MODEL",
                    )
                record_event(
                    "compute_model_revised",
                    parse_ok=bool(revised.get("parse_ok")),
                    model_revision=model_revisions,
                    message_count=len(session.messages),
                    modeling_result=str(revised.get("modeling_result") or "")[:20000],
                )
                if out_of_time():
                    return unresolved(
                        "compute_solver_deadline_after_model_revision",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        raw_output=str(revised.get("raw_output") or ""),
                        stage="REVISE_MODEL",
                    )
                if not revised.get("parse_ok"):
                    return unresolved(
                        "model_revision_parse_failed",
                        modeling_result=str(revised.get("raw_output") or ""),
                        validation=validation,
                        code=code,
                        execution=execution,
                        raw_output=str(revised.get("raw_output") or ""),
                        stage="REVISE_MODEL",
                    )
                continue

            return unresolved(
                "compute_validation_unresolved",
                modeling_result=session.modeling_result,
                validation=validation,
                code=code,
                execution=execution,
                stage="VALIDATOR",
            )


__all__ = [
    "COMPUTE_AGENT_SYSTEM_PROMPT",
    "ComputeAgent",
    "ComputeSession",
    "ComputeSolver",
    "extract_modeling_result",
    "extract_python_code",
]
