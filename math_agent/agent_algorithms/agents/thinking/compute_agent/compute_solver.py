"""Deterministic orchestration for one session-based ComputeAgent task."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import time
import traceback
from collections.abc import Mapping
from typing import Any

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.generation_guard import inspect_generation
from math_agent.agent_algorithms.state import emit_runtime_event
from .compute_verify import (
    PASS,
    REPAIR_CODE,
    REVISE_MODEL,
    ComputeValidator,
    ValidationResult,
    compact_repair_history,
)
from .sandbox import CodeSandbox


# The single active system prompt used by the staged ComputeAgent session.
COMPUTE_AGENT_SYSTEM_PROMPT = r"""
你是数学求解系统中的 ComputeAgent，负责一个有限、明确、可验证的局部计算任务。
你不是整道题的证明者，也不是最终答案整理器。一次任务必须在同一个会话中按
MODELING、CODING、REPAIR_CODE、REVISE_MODEL 的阶段顺序工作。

【角色定位】
把已经明确的数学计算义务转化为可复现的 Python 程序，在沙盒中运行并返回计算证据。
原题 problem 是最高优先级；context 中的猜想、未证明结论和模型假设都必须当作待核对材料，
不能因为它们写在上下文里就当成定理。

【职责】
1. MODELING：核对目标、对象、变量范围、开闭边界、有序/无序、有向/无向、重复规则、
   初始条件、终止条件、模数、精确性和计数口径，建立有限模型。
2. CODING：严格实现最近有效的 modeling_result，覆盖原题要求的完整规模；小规模样例只能作校验。
3. REPAIR_CODE：只修复语法、运行、性能、边界、输出或校验实现问题，不改变数学模型。
4. REVISE_MODEL：只根据验证反馈修正数学模型，不写 Python。

【必须遵守】
- 程序必须有限、确定、可复现，并打印本次任务的实际结果。
- 需要精确值时使用整数或 fractions.Fraction，不用未经说明的浮点近似。
- 不得硬编码预期答案，不得把小规模实验推广成一般证明。
- 禁止访问文件、网络、环境变量、子进程和交互输入；禁止 eval、exec、open、动态导入和随机数。
- 发现原题语义与 context 冲突时，以原题为准；若无法确定，进入 REVISE_MODEL，不要猜测。

【像程序员一样工作】
- 先固定本次唯一计算义务的 contract：目标、完整范围、约束、输出和停止条件；找一个反例时不要扩成全量统计。
- 先锁定一种数据表示，并在 path、adjacency、状态和 checker 中保持一致；禁止 int id 与 (x,y) tuple 混用。
- 先写最小可运行实现，再做 2--3 个便宜的 smoke check（编码/解码、边界、手工状态或小规模交叉校验），通过后再运行完整目标。
- 收到 traceback 时先识别 error type、失败位置、根因和被破坏的不变量，再做最小局部修复；相同 exception signature 不得原样重试。

【阶段输出协议】
- MODELING 只输出 <modeling_result>...</modeling_result>。
- CODING 或 REPAIR_CODE 只输出 <python_code>...</python_code>。
- REVISE_MODEL 只输出 <modeling_result>...</modeling_result>。
- 标签之外不要输出解释；不要输出 JSON 或 Markdown 代码围栏。

【完整目标】
代码必须计算 problem 和 compute_task 中的原始目标规模。n=1..6、前几项或小样例只能是独立校验，
不能替代完整目标。复杂计数、枚举、DP、递推、有限状态和图搜索必须明确状态、转移、边界和计数口径。
实现顺序固定为：representation lock -> smoke check -> 完整目标计算 -> 带标签的结果输出。
smoke check 只能检查模型不变量，不能用预期答案硬编码通过。
""".strip()


VERY_LEGACY_MODELING_STAGE_TEMPLATE = """
现在进入 MODELING 阶段。只为当前局部计算任务建立程序化数学模型，不要写 Python。建模控制在 1000 个汉字以内，各字段只写必要信息，不复述题目、不展开证明或逐项辩论候选情况。

task、context 和 constraints 可能包含 Reasoner 的猜想或未经证明的简化，不自动视为题目事实。必须对照原题独立核实；任何不能从原题推出的假设都不得放进模型约束，必须明确标成待验证，或从计算目标中移除。

原题中的条件优先于“通常的图/网格定义”。特别是，如果 problem 使用 x_i、x_{{i+1}}
这样的有序表达式，必须先把每个允许的差值换算成从第 i 个对象到第 i+1 个对象的实际
有向转移；“相邻”不等于“双向相邻”。建模歧义字段只有在方向、边界、起终点和计数口径
都已由原题确定时才能写“无”。若仍有会改变结果的歧义，必须请求修正，不能采用常见模型。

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
如果使用枚举、DP、图搜索、Hamilton 路径或状态压缩，必须简洁明确地写出完整状态和转移规则。先交代影响正确性的对象、边界、方向与计数口径，再立即闭合标签。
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


VERY_LEGACY_CODING_STAGE_TEMPLATE = """
现在进入 CODING 阶段。严格根据本会话中最近有效的 <modeling_result> 编写 Python 3 程序，
不要重新设计模型，也不要因为自己的判断而退回建模。只输出：
<python_code>
...
</python_code>

程序必须真正计算结果，不能硬编码答案；必须有限、确定、可复现；需要时使用精确整数或
fractions.Fraction；必须覆盖完整目标对象，并打印 answer、count 或 total 等命名结果。
必须实现建模结果中要求的断言或独立小规模校验。禁止访问文件、网络、环境变量、子进程、
交互输入，禁止使用 eval、exec、open、动态导入和随机数。
不要导入 sys、os、pathlib、subprocess、resource 等沙盒禁止模块；代码应直接使用 print 输出，
不得依赖 sys.setrecursionlimit、sys.stdout 或宿主环境变量。
写代码前必须检查完整目标规模下的运行量。不得对 60 个顶点枚举全部排列或使用 2^60 子集搜索；
当图的宽度很小而长度较大时，应优先实现以宽度为状态维度的有限 DP/转移矩阵，或其他确实能
运行完整规模的算法。不能只写小规模求值函数、伪代码、注释或复杂度建议。

【完整目标硬性要求】
代码必须计算 <problem> 和 <compute_task> 中原始规模的目标，并打印该目标的结果。
小规模枚举、n=1..6 的样例或递推前几项只能作为独立校验，不能作为程序的最终输出，
也不能用“以后可扩展”“算法留作练习”“只展示小例子”替代完整目标。生成代码前先在脑中
核对原题中的最大参数；代码中必须存在对应的完整目标调用、循环上界、状态转移或最终计算，
并让 stdout 明确标出完整目标的 answer/count/total。若当前模型还不足以支持原始规模，
仍须实现模型已经明确的完整有限算法，不得退化为只打印小规模表。

不得把小规模输出拟合成公式作为完整计算。若代码使用公式、递推或转移矩阵，必须在
modeling_result 中已经给出其推导所需的状态和转移，并在代码中真正计算完整目标；只验证
n=1..k 后打印一个猜测公式不合格。对有向图必须在邻接表或转移函数中只加入模型允许的方向，
不能为了通过小规模样例同时加入反向边。

<coding_skill>
{coding_skill}
</coding_skill>
""".strip()


MODELING_STAGE_TEMPLATE = r"""
现在只做 MODELING。依据 problem 建立一个忠实的有限计算模型，不写代码。
模型须在 700 个汉字或 1200 个英文词以内，只写执行计算所必需的内容，不写证明过程、逐案推演或预期答案。
逐项明确：原题的完整目标和规模；对象和变量范围；开闭边界；有序/无序、有向/无向及重复规则；
有限状态、完整转移、初始和终止条件；计数口径；可行的复杂度和独立的小规模校验。
若现有结构简化未经证明，不得把它当作模型的限制：应保留原题允许的全部状态，
例如有向环上一次水平移动只能前进，但绕一周后可能重新进入同一列。
context 和 constraints 中未经 problem 证明的结论仅标为待检验假设，不能作为枚举剪枝。
若题面用相邻两项之差（前一项减后一项）的允许值定义有向边，逐一解出后一项，
并用普通相邻点和循环边界点核验转移方向；不能把差的顺序读反。
建模歧义字段只写会改变计算结果、且依据原题仍未解决的歧义；已解决则写“无”。
只输出一个完整的 <modeling_result>...</modeling_result>，不要在闭合标签后继续分析。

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
""".strip()


CODING_STAGE_TEMPLATE = r"""
现在只做 CODING。严格实现本会话最近有效的 <modeling_result>，不得重新设计模型、改变边界、
改变有序性或把完整目标缩小为样例。程序必须是有限、确定、可复现的 Python 代码，在沙盒中运行，
使用精确算术，并打印完整目标的实际结果。小规模校验可以保留，但不能替代完整目标；禁止硬编码预期答案。
先实现有限状态、转移和完整目标调用，不要在代码块中推导、重述模型、写长篇 docstring、留未完成的伪代码。
若不能证明简化，代码必须实现模型中保留的完整状态，不能只计算一个猜测的结构或小规模外推。
输出前检查 Python 语法、缩进、括号和引号闭合；应在 token 限额内先闭合标签。
只输出一个 <python_code>...</python_code>，不要输出解释或 Markdown 代码围栏。

<coding_skill>
{coding_skill}
</coding_skill>
""".strip()


def _legacy_repair_prompt(execution: Any, feedback: str) -> str:
    timed_out = bool(
        execution.get("timed_out")
        if isinstance(execution, Mapping)
        else getattr(execution, "timed_out", False)
    )
    timeout_instruction = (
        "The previous algorithm exceeded the sandbox time limit. Replace its computational "
        "approach with a genuinely lower-complexity exact algorithm that reaches the full target; "
        "do not merely repeat it or increase the requested output.\n"
        if timed_out
        else ""
    )
    return f"""
现在进入 REPAIR_CODE 阶段。必须保持最近有效的 <modeling_result> 不变。
只能修复 Python 实现、语法、执行、输出或校验问题，不能修改数学对象、范围、方向性、
有序/无序语义、计数口径、初始条件或终止条件，也不能为了得到预期数字而硬编码。

上一次代码若只计算了样例或小规模参数，这属于未完成的代码，不是可接受的校验。现在必须
保留最近有效模型，同时补齐原题完整目标的实现和输出；小规模校验可以保留，但不能替代完整目标。
修复后请确认程序实际执行原题要求的规模，而不是只改变打印文本或继续输出样例。
如果上次执行超时，必须检查并降低算法复杂度，替换不可行的暴力搜索；不得仅重复原算法、
略微改写代码或把超时值当作修复。
{timeout_instruction}

<execution_result>
{json.dumps(execution, ensure_ascii=False, indent=2, sort_keys=True)}
</execution_result>
<repair_feedback>
{str(feedback or '').strip() or 'Inspect the execution error and output.'}
</repair_feedback>

只输出 <python_code>...</python_code>，不要输出解释文字。
""".strip()


def _legacy_revise_model_prompt(feedback: str) -> str:
    return f"""
现在进入 REVISE_MODEL 阶段。验证器发现之前的计算模型存在问题。
请结合原题、当前任务、context 和 constraints，重新检查数学对象、范围、边界、方向性、
计数语义、状态、转移、复杂度和校验方法。这里只修正模型，不要写 Python。

problem 中明确写出的关系、下标方向、差值集合和起终点约束优先于之前的 modeling_result
和任何“通常图模型”的解释。若原题写的是从第 i 个对象到第 i+1 个对象的有序条件，必须
逐项推导允许的有向转移；不能把单向边改成无向边。禁止根据少量样本拟合一般公式；如果
还不能给出完整算法，必须明确保留真实状态和转移，而不是把猜测写成结论。

<model_feedback>
{str(feedback or '').strip() or 'Recheck the model against the original task.'}
</model_feedback>

只输出 <modeling_result>...</modeling_result>，不要输出解释文字。
""".strip()


def _repair_prompt(execution: Any, feedback: str) -> str:
    timed_out = bool(
        execution.get("timed_out")
        if isinstance(execution, Mapping)
        else getattr(execution, "timed_out", False)
    )
    timeout_instruction = (
        "上一次程序超时。必须降低算法复杂度并仍然覆盖完整目标，不能只增加超时时间或改算小样例。\n"
        if timed_out
        else ""
    )
    return f"""
现在只做 REPAIR_CODE。保持最近有效的 <modeling_result> 的数学含义、范围、方向、边界和计数口径不变，
只修复 Python 的语法、运行、性能、边界、输出或校验实现问题。
{timeout_instruction}
上一次执行记录：
<execution_result>
{json.dumps(execution, ensure_ascii=False, indent=2, sort_keys=True)}
</execution_result>
验证反馈：
<repair_feedback>
{str(feedback or '').strip() or '检查执行错误并修复代码。'}
</repair_feedback>
修复后的程序必须计算原题完整规模，不能硬编码答案；只输出一个 <python_code>...</python_code>，不要解释。
""".strip()


def _revise_model_prompt(feedback: str) -> str:
    return f"""
现在只做 REVISE_MODEL。根据原题、当前任务和下面的验证反馈，重新核对对象、范围、边界、方向、
有序性、重复规则、状态、转移、初始/终止条件和计数口径。只修正数学模型，不写 Python，不能为了
迎合已有数字而修改题意。只输出一个新的 <modeling_result>...</modeling_result>。

<validation_feedback>
{str(feedback or '').strip() or '重新逐项核对原题语义。'}
</validation_feedback>
""".strip()


def load_reliable_math_coding() -> str:
    path = Path(__file__).with_name("reliable_math_coding.md")
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _extract_stage_block(raw: str, tag: str, finish_reason: str | None) -> tuple[str, str]:
    text = str(raw or "")
    complete = re.search(
        rf"<{tag}>\s*(.*?)\s*</{tag}\s*>",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if complete:
        return complete.group(1).strip(), "closed_tag"

    finish = str(finish_reason or "").lower()
    if finish not in {"length", "token_limit"}:
        return "", "missing_tag"
    partial = re.search(
        rf"<{tag}\s*>\s*(.*)$",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    if not partial:
        return "", "missing_tag"
    payload = partial.group(1).strip()
    if tag == "modeling_result":
        payload = str(
            inspect_generation(payload, finish_reason=finish)["clean_prefix"] or ""
        ).strip()
    return payload, "truncated_open_tag" if payload else "empty_truncated_tag"


def extract_modeling_result(
    raw: str,
    *,
    finish_reason: str | None = None,
) -> str:
    return _extract_stage_block(raw, "modeling_result", finish_reason)[0]


def extract_python_code(
    raw: str,
    *,
    finish_reason: str | None = None,
) -> str:
    return _extract_stage_block(raw, "python_code", finish_reason)[0]


def _unresolved_modeling_ambiguity(modeling_result: str) -> str:
    """Return only a *declared* result-changing ambiguity.

    Models often use ``Modeling Ambiguity`` as a section heading and then
    explain that the issue was resolved.  Treating the heading, or an
    ``Ambiguity 1`` bullet in that explanation, as an unresolved field sends
    a valid model into an unnecessary revision loop.  The parser therefore
    accepts an ambiguity only when the labeled field contains explicit
    unresolved language.  A bare heading is informational text, not a
    blocking state.
    """

    text = str(modeling_result or "")
    labels = r"(?:建模歧义|模型歧义|model(?:ing)?\s+ambiguity)"
    unresolved_markers = (
        "unresolved",
        "remaining ambiguity",
        "cannot determine",
        "can't determine",
        "unclear",
        "ambiguous",
        "未解决",
        "尚未解决",
        "无法确定",
        "不明确",
        "待澄清",
        "存在歧义",
        "有歧义",
    )
    resolved_markers = (
        "no remaining ambiguity",
        "no ambiguity",
        "已解决",
        "已消除",
    )

    # Only inspect a field whose label and value occur on the same line.  A
    # numbered subsection such as ``10. Modeling Ambiguity:`` has no value.
    field_pattern = re.compile(
        rf"^\s*(?:[-*]\s*)?(?:\d+[.)、]?\s*)?{labels}\s*[:：]\s*(.*?)\s*$",
        flags=re.IGNORECASE | re.MULTILINE,
    )
    for match in field_pattern.finditer(text):
        value = match.group(1).strip().strip("。.!；;")
        if not value:
            continue
        lowered = value.lower()
        if lowered in {"none", "no", "n/a", "无", "没有"} or lowered.startswith(
            "resolved"
        ) or any(marker in lowered or marker in value for marker in resolved_markers):
            continue
        if any(marker in lowered or marker in value for marker in unresolved_markers):
            return value

    return ""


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


def _exception_diagnostics(
    exc: BaseException,
    *,
    stage: str,
    request_label: str,
) -> dict[str, str]:
    """Keep enough local failure context to distinguish provider and code bugs."""

    trace = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    return {
        "stage": stage,
        "request_label": request_label,
        "error_type": type(exc).__name__,
        "error": str(exc),
        "traceback": trace[-6000:],
    }


def _runtime_failure_diagnostics(execution: Mapping[str, Any]) -> dict[str, str]:
    """Turn one sandbox failure into a stable, actionable code bug report."""

    rejection = str(execution.get("rejection_reason") or "").strip()
    stderr = str(execution.get("stderr") or "").strip()
    text = "\n".join(part for part in (rejection, stderr) if part)
    if execution.get("timed_out"):
        error_type = "SandboxTimeout"
        message = "the generated program exceeded the sandbox time limit"
    elif not execution.get("accepted"):
        error_type = "SandboxRejected"
        message = rejection or "the sandbox rejected the generated program"
    elif execution.get("returncode") not in (0, None):
        error_type = "ProcessFailure"
        message = f"sandbox process exited with return code {execution.get('returncode')}"
    elif not str(execution.get("stdout") or "").strip():
        error_type = "EmptyOutput"
        message = "the generated program produced no result output"
    else:
        error_type = ""
        message = ""
    match = re.search(
        r"(?m)^(?P<type>[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception)):\s*(?P<message>.*)$",
        text,
    )
    if match and not execution.get("timed_out"):
        error_type = match.group("type")
        message = match.group("message").strip()
    elif rejection and error_type == "":
        error_type, _, message = rejection.partition(":")
    error_type = error_type or "SandboxFailure"
    message = message or rejection or "sandbox execution failed"

    # Keep the exception class and the failing function stable while removing
    # values that naturally change between attempts (for example a different
    # missing tuple key). This lets the repair guard recognize the same root
    # cause after a local code edit without conflating unrelated functions.
    normalized_message = re.sub(
        r"\s+", " ",
        re.sub(r"line\s+\d+", "line <n>", message, flags=re.I),
    ).strip()
    if error_type == "KeyError":
        normalized_message = "missing mapping key"
    elif error_type == "IndexError":
        normalized_message = re.sub(r"\b\d+\b", "<index>", normalized_message)
    frames = re.findall(r"(?m)^\s*File \"[^\"]+\", line \d+, in ([^\s]+)", stderr)
    location = frames[-1] if frames else "<unknown>"
    signature = f"{error_type}:{normalized_message}:in:{location}".lower()
    return {
        "error_type": error_type,
        "error_message": message[:2000],
        "root_cause": (
            f"{error_type}: {message}. Inspect the traceback location and the "
            "invariant for the failing value before changing the code."
        )[:3000],
        "failure_signature": signature[:1000],
        "traceback": stderr[-6000:],
    }


def _validation_failure_signature(
    validation: ValidationResult,
    execution: Mapping[str, Any],
) -> str:
    """Return a code-independent key for one repair obligation."""

    runtime_failed = (
        not bool(execution.get("accepted"))
        or bool(execution.get("timed_out"))
        or execution.get("returncode") not in (0, None)
        or not str(execution.get("stdout") or "").strip()
    )
    if runtime_failed:
        return _runtime_failure_diagnostics(execution)["failure_signature"]

    candidates = [
        *list(validation.remaining_obligations or []),
        str(validation.reason or validation.validation_summary or ""),
    ]
    value = next((str(item).strip() for item in candidates if str(item).strip()), "validation_failure")
    return re.sub(r"\s+", " ", value).strip().lower()[:1000]


def _runtime_validation(execution: Mapping[str, Any]) -> ValidationResult | None:
    """Reject unusable execution records before semantic validation can fail open."""

    diagnostics = _runtime_failure_diagnostics(execution)
    debug_feedback = (
        f"ROOT_CAUSE: {diagnostics['root_cause']}\n"
        f"FAILURE_SIGNATURE: {diagnostics['failure_signature']}\n"
        f"TRACEBACK:\n{diagnostics['traceback'] or 'none'}"
    )
    if not execution.get("accepted"):
        reason = str(execution.get("rejection_reason") or "sandbox_rejected_code")
    elif execution.get("timed_out"):
        reason = "sandbox_timeout"
    elif execution.get("returncode") != 0:
        # A non-zero exit with useful stdout is not automatically a Python
        # implementation error. Assertions are often the only evidence that
        # a small-case identity or a derived model is false. Let the semantic
        # validator see the complete code, stderr and output so it can return
        # REVISE_MODEL when the failure is mathematical. Ordinary tracebacks
        # will still be classified as REPAIR_CODE by that validator.
        stdout = str(execution.get("stdout") or "").strip()
        stderr = str(execution.get("stderr") or "").lower()
        if stdout or "assertionerror" in stderr or "assert " in stderr:
            return None
        if "traceback" in stderr:
            reason = (
                f"sandbox_returncode:{execution.get('returncode')}"
                f":{diagnostics['error_type']}"
            )
            return ValidationResult(
                status=REPAIR_CODE,
                is_trustworthy=False,
                reason=reason,
                code_issues=[diagnostics["root_cause"]],
                repair_feedback=debug_feedback,
                validation_summary=reason,
                remaining_obligations=[diagnostics["failure_signature"]],
            )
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
        repair_feedback=debug_feedback,
        validation_summary=reason,
        result=str(execution.get("stdout") or ""),
        remaining_obligations=[reason, diagnostics["failure_signature"]],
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
    max_session_chars: int = 30000

    def _trim_session_messages(
        self,
        session: ComputeSession,
        *,
        request_label: str = "",
    ) -> None:
        """Bound repair history while retaining the active mathematical state."""

        limit = max(8000, int(self.max_session_chars or 30000))
        total = sum(
            len(str(item.get("content") or "")) + 32
            for item in session.messages
        )
        if total <= limit:
            return

        before_chars = total
        before_messages = len(session.messages)

        system = next(
            (dict(item) for item in session.messages if item.get("role") == "system"),
            {"role": "system", "content": COMPUTE_AGENT_SYSTEM_PROMPT},
        )
        original_user = next(
            (
                dict(item)
                for item in session.messages
                if item.get("role") == "user"
                and "<problem>" in str(item.get("content") or "")
                and "<compute_task>" in str(item.get("content") or "")
            ),
            None,
        )
        latest_modeling = next(
            (
                dict(item)
                for item in reversed(session.messages)
                if item.get("role") == "assistant"
                and "<modeling_result>" in str(item.get("content") or "")
            ),
            None,
        )
        recent = [
            dict(item)
            for item in session.messages[-6:]
            if item.get("role") in {"assistant", "user"}
        ]
        protected: list[dict[str, str]] = [system]
        if original_user is not None:
            protected.append(original_user)
        if latest_modeling is not None and latest_modeling not in protected:
            protected.append(latest_modeling)
        recent = [item for item in recent if item not in protected]
        kept = [*protected, *recent]

        while recent and sum(
            len(str(item.get("content") or "")) + 32 for item in kept
        ) > limit:
            # Keep system, original task, latest model, and newest active
            # state. Older prompts/results are disposable repair history.
            recent.pop(0)
            kept = [*protected, *recent]
        after_chars = sum(
            len(str(item.get("content") or "")) + 32 for item in kept
        )
        if after_chars > limit:
            # Preserve the newest active message even if the provider returned
            # an unusually large code block.
            tail = kept[-1]
            available = max(
                1000,
                limit - len(str(kept[0].get("content") or "")) - 64,
            )
            kept = [
                kept[0],
                {
                    "role": tail.get("role", "user"),
                    "content": str(tail.get("content") or "")[-available:],
                },
            ]
        session.messages = kept
        emit_runtime_event(
            "compute_session_compacted",
            {
                "stage": "compute",
                "request_label": request_label,
                "before_chars": before_chars,
                "after_chars": sum(
                    len(str(item.get("content") or "")) + 32
                    for item in session.messages
                ),
                "before_messages": before_messages,
                "after_messages": len(session.messages),
                "current_stage": session.stage,
            },
        )

    def _append_message(self, session: ComputeSession, message: dict[str, str]) -> None:
        session.messages.append(message)
        self._trim_session_messages(session)

    def _chat(self, session: ComputeSession, *, request_label: str) -> tuple[Any, str]:
        # A repair or model-revision prompt can make the previous append exceed
        # the budget. Compact immediately before the provider call as well as
        # after each response, so the request itself never carries stale history.
        self._trim_session_messages(session, request_label=request_label)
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
        self._append_message(session, {"role": "assistant", "content": raw})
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
        modeling_result, parse_mode = _extract_stage_block(
            raw, "modeling_result", response.finish_reason
        )
        session.raw_modeling_output = raw
        session.modeling_result = modeling_result
        return {
            "raw_output": raw,
            "modeling_result": modeling_result,
            "parse_ok": bool(modeling_result),
            "parse_mode": parse_mode,
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def run_coding(self, session: ComputeSession, prompt: str) -> dict[str, Any]:
        session.stage = "CODING"
        self._append_message(session, {"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_coding")
        code, parse_mode = _extract_stage_block(raw, "python_code", response.finish_reason)
        session.raw_code_output = raw
        session.latest_code = code
        return {
            "raw_output": raw,
            "code": code,
            "parse_ok": bool(code),
            "parse_mode": parse_mode,
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def repair_code(self, session: ComputeSession, *, prompt: str) -> dict[str, Any]:
        session.stage = "REPAIR_CODE"
        self._append_message(session, {"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_code_repair")
        code, parse_mode = _extract_stage_block(raw, "python_code", response.finish_reason)
        session.raw_code_output = raw
        session.latest_code = code
        return {
            "raw_output": raw,
            "code": code,
            "parse_ok": bool(code),
            "parse_mode": parse_mode,
            "finish_reason": response.finish_reason,
            "usage": dict(response.usage or {}),
        }

    def revise_model(self, session: ComputeSession, *, prompt: str) -> dict[str, Any]:
        session.stage = "REVISE_MODEL"
        self._append_message(session, {"role": "user", "content": str(prompt)})
        response, raw = self._chat(session, request_label="compute_model_revision")
        modeling_result, parse_mode = _extract_stage_block(
            raw, "modeling_result", response.finish_reason
        )
        session.raw_modeling_output = raw
        session.modeling_result = modeling_result
        return {
            "raw_output": raw,
            "modeling_result": modeling_result,
            "parse_ok": bool(modeling_result),
            "parse_mode": parse_mode,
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
        seen_validation_failures: set[str] = set()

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
        max_code_repairs = max(0, self._int("compute_max_code_repairs", 4))
        max_total_requests = max(
            1, self._int("compute_max_total_requests", 9)
        )
        provider_request_count = 0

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

        def begin_provider_request(stage: str) -> bool:
            """Consume the local model-request budget before an API call."""

            nonlocal provider_request_count
            if provider_request_count >= max_total_requests:
                record_event(
                    "compute_request_budget_exhausted",
                    stage=stage,
                    request_count=provider_request_count,
                    max_total_requests=max_total_requests,
                )
                return False
            provider_request_count += 1
            return True

        def unresolved(
            reason: str,
            *,
            modeling_result: str = "",
            validation: Any | None = None,
            code: str = "",
            execution: Any | None = None,
            raw_output: str = "",
            stage: str = "",
            diagnostics: Mapping[str, Any] | None = None,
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
            diagnostic_content = dict(diagnostics or {})
            # ``stage`` is already the canonical workflow field.  Keep the
            # diagnostic copy in the result, but do not pass it twice to the
            # event constructor when an exception diagnostic also has stage.
            diagnostic_content.pop("stage", None)
            record_event(
                "compute_unresolved",
                reason=reason,
                stage=stage or (session.stage if session is not None else ""),
                elapsed_seconds=elapsed(),
                model_revision=model_revisions,
                code_attempt=code_repairs,
                **diagnostic_content,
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
                "error_diagnostics": dict(diagnostics or {}),
                "code": code,
                "raw_output": raw_output,
                "attempts": attempts,
                "events": events,
                "model_revision_count": model_revisions,
                "code_repair_count": code_repairs,
                "compute_request_count": provider_request_count,
                "compute_request_budget": max_total_requests,
                "conversation_message_count": len(session.messages) if session else 0,
                "elapsed_seconds": elapsed(),
            }

        compute_agent = ComputeAgent(
            client=self.client,
            model=self._model(),
            max_tokens=self._int("compute_agent_max_tokens", 4096),
            temperature=self._float("compute_agent_temperature", 0.1),
            thinking_mode=False,
            max_session_chars=self._int("compute_session_max_chars", 30000),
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
        compute_agent.max_tokens = max(
            256,
            self._int(
                "compute_modeling_max_tokens",
                self._int("compute_agent_max_tokens", 4096),
            ),
        )
        if not begin_provider_request("MODELING"):
            return unresolved(
                "compute_request_budget_exhausted",
                stage="MODELING",
            )
        try:
            modeling = compute_agent.run_modeling(session)
        except Exception as exc:
            diagnostics = _exception_diagnostics(
                exc,
                stage="MODELING",
                request_label="compute_modeling",
            )
            record_event(
                "compute_modeling_exception",
                **diagnostics,
            )
            return unresolved(
                f"compute_modeling_exception:{type(exc).__name__}",
                stage="MODELING",
                raw_output=session.raw_modeling_output,
                diagnostics=diagnostics,
            )
        record_event(
            "compute_modeling_completed",
            parse_ok=bool(modeling.get("parse_ok")),
            parse_mode=str(modeling.get("parse_mode") or ""),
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

        ambiguity = _unresolved_modeling_ambiguity(session.modeling_result)
        if ambiguity:
            record_event(
                "compute_modeling_ambiguity_detected",
                model_revision=model_revisions,
                reason=ambiguity[:4000],
            )
            if model_revisions >= max_model_revisions:
                return unresolved(
                    "unresolved_modeling_ambiguity",
                    modeling_result=session.modeling_result,
                    stage="MODELING",
                )
            model_revisions += 1
            repair_history.append(
                {
                    "status": REVISE_MODEL,
                    "reason": f"unresolved_modeling_ambiguity:{ambiguity}",
                    "model_issues": [ambiguity],
                }
            )
            record_event(
                "compute_model_revision_started",
                model_revision=model_revisions,
                reason=f"unresolved_modeling_ambiguity:{ambiguity}"[:4000],
            )
            compute_agent.max_tokens = max(
                256,
                self._int(
                    "compute_revision_max_tokens",
                    self._int("compute_modeling_max_tokens", 2048),
                ),
            )
            if not begin_provider_request("REVISE_MODEL"):
                return unresolved(
                    "compute_request_budget_exhausted",
                    modeling_result=session.modeling_result,
                    stage="REVISE_MODEL",
                )
            try:
                revised = compute_agent.revise_model(
                    session,
                    prompt=_revise_model_prompt(
                        f"The modeling_result still contains an unresolved ambiguity: {ambiguity}. "
                        "Resolve it from the literal problem statement before any code is written."
                    ),
                )
            except Exception as exc:
                diagnostics = _exception_diagnostics(
                    exc,
                    stage="REVISE_MODEL",
                    request_label="compute_model_revision",
                )
                record_event(
                    "compute_model_revision_exception",
                    **diagnostics,
                )
                return unresolved(
                    f"compute_model_revision_exception:{type(exc).__name__}",
                    modeling_result=session.modeling_result,
                    stage="REVISE_MODEL",
                    diagnostics=diagnostics,
                )
            record_event(
                "compute_model_revised",
                parse_ok=bool(revised.get("parse_ok")),
                model_revision=model_revisions,
                message_count=len(session.messages),
                modeling_result=str(revised.get("modeling_result") or "")[:20000],
            )
            if not revised.get("parse_ok"):
                return unresolved(
                    "model_revision_parse_failed",
                    modeling_result=str(revised.get("raw_output") or ""),
                    raw_output=str(revised.get("raw_output") or ""),
                    stage="REVISE_MODEL",
                )
            ambiguity = _unresolved_modeling_ambiguity(session.modeling_result)
            if ambiguity:
                return unresolved(
                    "unresolved_modeling_ambiguity_after_revision",
                    modeling_result=session.modeling_result,
                    stage="REVISE_MODEL",
                )

        pending_code: str | None = None
        while True:
            if out_of_time():
                return unresolved(
                    "compute_solver_deadline_before_coding",
                    modeling_result=session.modeling_result,
                )

            if pending_code is None:
                compute_agent.max_tokens = max(
                    256,
                    self._int(
                        "compute_coding_max_tokens",
                        self._int("compute_agent_max_tokens", 4096),
                    ),
                )
                record_event(
                    "compute_coding_started",
                    model_revision=model_revisions,
                    code_attempt=code_repairs,
                    message_count=len(session.messages),
                )
                if not begin_provider_request("CODING"):
                    return unresolved(
                        "compute_request_budget_exhausted",
                        modeling_result=session.modeling_result,
                        stage="CODING",
                    )
                try:
                    generated = compute_agent.run_coding(
                        session,
                        CODING_STAGE_TEMPLATE.format(
                            coding_skill=load_reliable_math_coding() or "NONE"
                        ),
                    )
                except Exception as exc:
                    diagnostics = _exception_diagnostics(
                        exc,
                        stage="CODING",
                        request_label="compute_coding",
                    )
                    record_event(
                        "compute_coding_exception",
                        **diagnostics,
                    )
                    return unresolved(
                        f"compute_coding_exception:{type(exc).__name__}",
                        stage="CODING",
                        diagnostics=diagnostics,
                    )
                record_event(
                    "compute_code_generated",
                    parse_ok=bool(generated.get("parse_ok")),
                    parse_mode=str(generated.get("parse_mode") or ""),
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
            execution_diagnostics = _runtime_failure_diagnostics(execution_data)
            record_event(
                "compute_sandbox_executed",
                accepted=bool(execution_data.get("accepted")),
                returncode=execution_data.get("returncode"),
                timed_out=bool(execution_data.get("timed_out")),
                elapsed_seconds=execution_data.get("elapsed_seconds", 0.0),
                rejection_reason=str(execution_data.get("rejection_reason") or ""),
                stdout=str(execution_data.get("stdout") or "")[:20000],
                stderr=str(execution_data.get("stderr") or "")[:4000],
                error_type=(
                    execution_diagnostics["error_type"]
                    if (
                        not execution_data.get("accepted")
                        or execution_data.get("timed_out")
                        or execution_data.get("returncode") not in (0, None)
                        or not str(execution_data.get("stdout") or "").strip()
                    )
                    else ""
                ),
                failure_signature=(
                    execution_diagnostics["failure_signature"]
                    if (
                        not execution_data.get("accepted")
                        or execution_data.get("timed_out")
                        or execution_data.get("returncode") not in (0, None)
                        or not str(execution_data.get("stdout") or "").strip()
                    )
                    else ""
                ),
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
                repair_history_original_count=len(repair_history),
                repair_history_sent_count=len(compact_repair_history(repair_history)),
            )
            try:
                # Runtime sandbox failures do not send a semantic-validator
                # request.  Clear the previous request size so a later event
                # cannot accidentally report stale diagnostics for this try.
                validator.last_request_diagnostics = {}
                validation = _runtime_validation(execution_data)
                if validation is None:
                    if not begin_provider_request("VALIDATOR"):
                        return unresolved(
                            "compute_request_budget_exhausted",
                            modeling_result=session.modeling_result,
                            code=code,
                            execution=execution,
                            stage="VALIDATOR",
                        )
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
                diagnostics = _exception_diagnostics(
                    exc,
                    stage="VALIDATOR",
                    request_label="compute_validator_agent",
                )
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
                record_event(
                    "compute_validator_exception",
                    **diagnostics,
                )
                return unresolved(
                    f"compute_validator_exception:{type(exc).__name__}",
                    modeling_result=session.modeling_result,
                    code=code,
                    execution=execution,
                    stage="VALIDATOR",
                    diagnostics=diagnostics,
                )
            validation_data = validation.to_dict()
            if validation.status == REPAIR_CODE:
                validation_data["failure_signature"] = _validation_failure_signature(
                    validation,
                    execution_data,
                )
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
                failure_signature=(
                    _validation_failure_signature(validation, execution_data)
                    if validation.status == REPAIR_CODE
                    else ""
                ),
                **dict(getattr(validator, "last_request_diagnostics", {}) or {}),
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
                    "compute_request_count": provider_request_count,
                    "compute_request_budget": max_total_requests,
                    "conversation_message_count": len(session.messages),
                    "elapsed_seconds": elapsed(),
                }

            if validation.status == REPAIR_CODE:
                failure_signature = _validation_failure_signature(
                    validation,
                    execution_data,
                )
                failure_key = "|".join(
                    (
                        REPAIR_CODE,
                        failure_signature,
                    )
                )
                repeated_feedback = failure_key in seen_validation_failures
                if failure_key in seen_validation_failures:
                    if code_repairs >= max_code_repairs:
                        return unresolved(
                            "repeated_code_validation_feedback",
                            modeling_result=session.modeling_result,
                            validation=validation,
                            code=code,
                            execution=execution,
                            stage="REPAIR_CODE",
                        )
                else:
                    seen_validation_failures.add(failure_key)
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
                compute_agent.max_tokens = max(
                    256,
                    self._int(
                        "compute_repair_max_tokens",
                        self._int("compute_agent_max_tokens", 4096),
                    ),
                )
                record_event(
                    "compute_code_repair_started",
                    code_attempt=code_repairs,
                    reason=str(
                        validation.repair_feedback or validation.validation_summary
                    )[:4000],
                    repeated_feedback=repeated_feedback,
                    failure_signature=failure_signature,
                )
                if not begin_provider_request("REPAIR_CODE"):
                    return unresolved(
                        "compute_request_budget_exhausted",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="REPAIR_CODE",
                    )
                try:
                    repair_feedback = (
                        validation.repair_feedback
                        or validation.validation_summary
                    )
                    if repeated_feedback:
                        repair_feedback = (
                            f"{repair_feedback}\n"
                            "上一次修复提交了与原代码等价的实现，禁止再次提交相同代码。"
                            "请重新检查状态定义、循环维度、转移顺序和每个断言；必要时改用"
                            "包含完整步数/位置状态的 DP，先修正代码后再输出。"
                        )
                    repaired = compute_agent.repair_code(
                        session,
                        prompt=_repair_prompt(
                            execution_data,
                            repair_feedback,
                        ),
                    )
                except Exception as exc:
                    diagnostics = _exception_diagnostics(
                        exc,
                        stage="REPAIR_CODE",
                        request_label="compute_code_repair",
                    )
                    record_event(
                        "compute_code_repair_exception",
                        **diagnostics,
                    )
                    return unresolved(
                        f"compute_code_repair_exception:{type(exc).__name__}",
                        modeling_result=session.modeling_result,
                        code=code,
                        execution=execution,
                        stage="REPAIR_CODE",
                        diagnostics=diagnostics,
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
                model_failure_key = "|".join(
                    (
                        REVISE_MODEL,
                        str(validation.reason or validation.validation_summary).strip().lower(),
                        str(session.modeling_result or "").strip(),
                    )
                )
                if model_failure_key in seen_validation_failures:
                    return unresolved(
                        "repeated_model_validation_feedback",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="REVISE_MODEL",
                    )
                seen_validation_failures.add(model_failure_key)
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
                compute_agent.max_tokens = max(
                    256,
                    self._int(
                        "compute_revision_max_tokens",
                        self._int("compute_agent_max_tokens", 4096),
                    ),
                )
                record_event(
                    "compute_model_revision_started",
                    model_revision=model_revisions,
                    reason=str(
                        validation.model_feedback or validation.validation_summary
                    )[:4000],
                )
                if not begin_provider_request("REVISE_MODEL"):
                    return unresolved(
                        "compute_request_budget_exhausted",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="REVISE_MODEL",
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
                    diagnostics = _exception_diagnostics(
                        exc,
                        stage="REVISE_MODEL",
                        request_label="compute_model_revision",
                    )
                    record_event(
                        "compute_model_revision_exception",
                        **diagnostics,
                    )
                    return unresolved(
                        f"compute_model_revision_exception:{type(exc).__name__}",
                        modeling_result=session.modeling_result,
                        code=code,
                        execution=execution,
                        stage="REVISE_MODEL",
                        diagnostics=diagnostics,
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
