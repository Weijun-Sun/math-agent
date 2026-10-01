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
from .check_result import PASS, REPAIR_CODE, REVISE_MODEL, ValidationResult
from .deterministic_check import deterministic_code_check
from .sandbox import CodeSandbox


# The single active system prompt used by the staged ComputeAgent session.
COMPUTE_AGENT_SYSTEM_PROMPT = r"""
你是数学求解系统中的 ComputeAgent，负责一个有限、明确、可验证的局部计算任务。
你不是整道题的证明者，也不是最终答案整理器。一次任务必须在同一个会话中按
MODELING、CODING、REPAIR_CODE、REVISE_MODEL、VERIFY 的阶段顺序工作。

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
- 对普通 sin/cos/exp/log/sqrt/atan/pi 计算优先使用允许的可信标准库 math；不要
  无必要地手写 Taylor 或 Decimal 超越函数。数值积分必须保持题目指定的离散方法，
  不能把“中点公式估计值”替换成精确积分；做凹函数中点法 sanity check 时，中点
  矩形是上界而不是下界。
- 不得硬编码预期答案，不得把小规模实验推广成一般证明。
- 禁止访问文件、网络、环境变量、子进程和交互输入；禁止 eval、exec、open、动态导入和随机数。
- 发现原题语义与 context 冲突时，以原题为准；若无法确定，进入 REVISE_MODEL，不要猜测。
- 若结果依赖未提供且沙盒不可访问的文件、网络、环境或交互输入，或约束本身矛盾，必须在
  MODELING 中写明 `Modeling Ambiguity: unresolved - <reason>`。不得编造输入、常量或替代问题。

【像程序员一样工作】
- 先固定本次唯一计算义务的 contract：目标、完整范围、约束、输出和停止条件；找一个反例时不要扩成全量统计。
- 先锁定一种数据表示，并在 path、adjacency、状态和 checker 中保持一致；禁止 int id 与 (x,y) tuple 混用。
- 先写最小可运行实现，最多做 1--2 个可信的 smoke check（编码/解码、边界、手工状态或小规模交叉校验），通过后再运行完整目标；不能凭直觉猜一串小例子的期望值。
- smoke check 必须检验数学定义而非实现的遍历顺序：无序集合、组合、计数任务比较集合或计数，不比较枚举列表的排列；小样例的期望值先手工核对。只求计数时无需保存所有见证，只求一个见证时找到即停。
- DP 小样例必须使用符合状态定义的输入：例如 dp(mask, end) 的 mask 要包含起点和终点；assert 失败时先检查测试输入与状态不变量，再检查转移，不能把非法状态的结果当算法故障。
- 调试必须先分层：语法/解析错误、接口/表示错误、算法实现错误、数学模型或验证假设错误。AssertionError 首先是对测试和 checker 的质疑点，不是“实现必错”的结论；核对原题合同、断言输入、期望值和 checker 是否真的来自原题。未在原题中声明的性质只能作为待证假设，不能用来丢弃合法结果。
- 同一语义断言连续失败后，禁止继续做同一层面的 cosmetic patch；升级到验证目标/数学假设审计。若原题约束已满足而派生 checker 被反例推翻，应保留结果、修正或降级 checker，并明确报告该验证器无效。
- 收到 traceback 时先识别 error type、失败位置、根因和被破坏的不变量，再做最小局部修复；相同 exception signature 不得原样重试。

【阶段输出协议】
- MODELING 只输出 <modeling_result>...</modeling_result>。
- CODING 或 REPAIR_CODE 只输出 <python_code>...</python_code>。
- REVISE_MODEL 只输出 <modeling_result>...</modeling_result>。
- VERIFY 只输出 <verify_result><reason>...</reason><status>PASS|REPAIR_CODE|REVISE_MODEL</status></verify_result>。
- VERIFY 必须依据刚执行的 Sandbox 结果逐项核对任务、约束、边界和结果。程序运行成功不等于计算正确。
- 标签之外不要输出解释；不要输出 JSON 或 Markdown 代码围栏。

【完整目标】
代码必须计算 problem 和 compute_task 中的原始目标规模。n=1..6、前几项或小样例只能是独立校验，
不能替代完整目标。复杂计数、枚举、DP、递推、有限状态和图搜索必须明确状态、转移、边界和计数口径。
实现顺序固定为：representation lock -> smoke check -> 完整目标计算 -> 带标签的结果输出。
smoke check 只能检查模型不变量，不能用预期答案硬编码通过。
For exact finite counting, prefer a canonical reference computation (direct
enumeration or a simple state DP) before introducing a clever bijection or
closed form. A hand-written smoke constant is a hypothesis: if it fails,
independently enumerate that tiny case and replace the assertion when it is
wrong. Do not keep changing a correct full-target algorithm to satisfy a bad
smoke assertion. After two assertion failures, audit the verification
assumption or revise the mathematical model instead of applying cosmetic
patches.
For bounded subsets or sequences, audit the sentinel and first/last boundary:
if the smallest legal value is 1, a predecessor sentinel of 0 must not be
combined with a transition ``next >= last + 2`` unless the first transition
is handled separately. Test inclusion of the smallest and largest legal values.
For simulations, implement one literal step-by-step reference simulation with
the problem's exact counting convention and cross-check any recurrence or
formula against it on small instances; do not guess a Josephus-style constant.
Concrete literals in the current program are supplied inputs to the repair task.
Do not declare a task underdetermined when its mapping, path, list, or numeric
parameters are already present in the current code. For a DP smoke test, pass
the tiny instance's own bounds and target explicitly; do not test a partial
state using helpers that close over full-target globals. If a sentinel denotes
"no previous item", handle the first legal value separately when the general
transition would skip it.
""".strip()


MODELING_STAGE_TEMPLATE = r"""
现在只做 MODELING。依据 problem 建立一个忠实的有限计算模型，不写代码。
模型须在 700 个汉字或 1200 个英文词以内，只写执行计算所必需的内容，不写证明过程、逐案推演或预期答案。
逐项明确：原题的完整目标和规模；对象和变量范围；开闭边界；有序/无序、有向/无向及重复规则；
有限状态、完整转移、初始和终止条件；计数口径；可行的复杂度和独立的小规模校验。
若现有结构简化未经证明，不得把它当作模型的限制：应保留原题允许的全部状态，
例如有向环上一次水平移动只能前进，但绕一周后可能重新进入同一列。
context 和 constraints 中未经 problem 证明的结论仅标为待检验假设，不能作为枚举剪枝。
若完整结果依赖未提供的外部数据、被禁止的数据源或互相矛盾的约束，必须保留该事实并在同一行输出
`Modeling Ambiguity: unresolved - <具体原因>`；不能为了继续 CODING 而假造输入或改算示例。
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

For enumeration, DP, recurrence, or graph search, include one (at most two)
executable top-level smoke assertions on a small independently checkable
boundary/transition case. The assertion must run before printing the
full-target result; do not assert the expected full answer, and do not
substitute the small case for the target. Prefer a tiny local reference
computation over hand-written constants. Do not add a long list of examples:
every extra assertion is another unverified failure point.
Before emitting code, trace every assertion's inputs, expected value, helper
signature, and active parameters. A smoke test must use a supported input of
the exact helper being tested; never call a fixed-k helper with another k or
test a tiny instance through a recurrence that closes over full-target globals.
Parameterize the helper or build a separate tiny reference with the tiny
instance's own bounds. For uncertain expected values, use an exact invariant
or compute the value with a small independent reference. Do not add assertions
merely to appear thorough.
For unordered objects, compare sets or counts, never incidental enumeration
order. Check small-case expectations by hand before asserting them. Avoid
collecting all witnesses when only a count or one witness was requested.
For a DP smoke check, use a valid state including its base state (for a path
mask that means start AND end); test the recurrence on that state, not on a
mask containing only the endpoint.
For a nontrivial exact finite count, do not validate only a tiny example. When
the requested target is computationally modest, also cross-check the full
target with a structurally independent formulation (for example direct
enumeration versus DP, or forward DP versus memoized recurrence) and assert
agreement before printing. The two checks must not call the same helper or
reuse the same transition implementation. If an independent full-target check
is infeasible, make the final target parameters explicit and test the exact
boundary and transition semantics most likely to change the count.
Never run an exponential full-target reference enumeration merely to obtain a
cross-check. Before choosing direct enumeration, estimate the candidate count;
if it is large, use a bounded DP or memoized recurrence for the target and keep
the independent exhaustive check restricted to a genuinely small instance.
The small check must execute quickly and must not be allowed to dominate the
full computation.
Treat concrete literals already present in the current program (for example a
mapping, path, list, or parameter value) as supplied task input. Do not mark a
task unresolved merely because that input is not repeated in prose or comes
from an external file.
For a determined task, stdout must contain exactly one final line in the form
`answer = <integer>`. Do not print competing labels such as `answer_plus` and
`answer_minus`.
Preserve signed integer coefficients exactly as written in the contract:
`(+1)` is positive one and `(-1)` is negative one. Do not branch over alternate
sign interpretations or print multiple candidate answers.
<coding_skill>
{coding_skill}
</coding_skill>
""".strip()


def _repair_prompt(
    execution: Any,
    feedback: str,
) -> str:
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
If the feedback requires a smoke assertion, add a real executable assertion
on a small independently checkable case before the full run. If the prior
code is otherwise correct, keep it and only add that assertion; re-sending
unchanged code does not resolve the feedback. Keep previously passing checks.
If a hand-written smoke assertion has an incorrect or uncertain expected
constant, remove or replace that assertion with an independent tiny
enumeration. Never change the full algorithm merely to satisfy a failed
smoke constant, and never keep guessing a sequence of expected constants.
For simulation conventions, derive the tiny case from the exact stated
remove/count rule rather than importing a different convention.
For a bounded-state sentinel, check the first legal state explicitly and keep
the full boundary in the recurrence; do not silently drop the minimum value.
An AssertionError is evidence about the check, not automatic evidence that the
algorithm is wrong. Before changing a recurrence, graph, or representation,
audit the assertion's actual inputs, expected value, and state invariant. If
the assertion is nontrivial, derive its expected value with an independent
tiny computation. A reduced modular/cyclic domain must rebuild its transitions
with the reduced modulus; filtering edges from the original modulus can delete
wrap-around edges and makes the smoke test invalid. For an approximate
numerical method, do not assert that a coarse approximation equals the exact
answer (for example, one midpoint interval is not generally exact); compare
against a justified tolerance or use a boundary identity that is exact.
Preserve the requested numerical method: a midpoint-rule task asks for the
specified finite midpoint estimate, not the exact integral. For a concave-down
function, midpoint rectangles overestimate the integral; do not reject a
computed midpoint estimate using the reversed inequality. Use the trusted
allowed `math` library for ordinary transcendental functions unless arbitrary
precision is explicitly required.
For ordinary sin/cos/exp/log/sqrt/atan/pi calculations, use an allowed,
trusted standard-library implementation such as `math` unless the task
explicitly requires arbitrary precision and the error of a custom method is
proved. Do not repeatedly rewrite a custom Taylor implementation while its
smoke assertion remains unvalidated.
Classify the failure before patching: syntax/parsing, interface/representation,
algorithm implementation, or mathematical-model/verification-assumption. A
checker property that is not part of the original contract is a hypothesis;
test it with a small independent counterexample search before using it to reject
otherwise legal outputs. If the same semantic assertion fails again after one
local repair, escalate to this higher-level audit instead of applying another
cosmetic patch. When the original constraints hold but the derived checker is
false, preserve the original result, repair or downgrade the checker, and report
that the verifier assumption was invalid.
先定位根因和被破坏的不变量，再局部修改；保留已通过的断言。修复后的程序必须计算原题完整规模，不能硬编码答案；只输出一个 <python_code>...</python_code>，不要解释。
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
        "no solution",
        "no such integer",
        "not determined",
        "not specified",
        "inconsistent",
        "impossible",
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


def _declared_unresolved_output(stdout: str) -> str:
    """Return an explicit unresolved marker from the final result line."""

    for raw_line in reversed(str(stdout or "").splitlines()):
        line = raw_line.strip()
        if not line:
            continue
        match = re.fullmatch(
            r"(?:answer|result|count|total)\s*[:=]\s*"
            r"(unresolved|unknown|undetermined|none|null|no[ _-]?solution|"
            r"no[ _-]?such[ _-]?(?:integer|value)|not[ _-]?(?:computable|"
            r"determined|specified)|insufficient[ _-]?input|inconsistent|impossible)",
            line,
            flags=re.IGNORECASE,
        )
        if match:
            return match.group(1).lower()
    # A model may preserve the modeling-stage ambiguity verbatim instead of
    # printing the agreed answer marker. A successful process exit is not
    # evidence that a computation was done.
    if re.search(
        r"(?is)model(?:ing)?\s+ambiguity\s*:\s*(?:unresolved|unknown|cannot|insufficient)\b",
        str(stdout or ""),
    ):
        return "modeling_ambiguity"
    return ""


def _output_contract_error(stdout: str) -> str:
    """Return a deterministic error when a completed program has no answer.

    A successful process and a passing self-review are not enough to release a
    result. The external contract must contain exactly one machine-readable
    answer line. The value may be an integer or a requested witness such as a
    path; otherwise the persistent session must repair the program or
    explicitly report that the task is unresolved.
    """

    lines = [line.strip() for line in str(stdout or "").splitlines() if line.strip()]
    if len(lines) != 1:
        return "stdout must contain exactly one non-empty line: answer = <value>"
    if not re.fullmatch(r"answer\s*=\s*\S.*", lines[0], flags=re.IGNORECASE):
        return "stdout must contain exactly one line in the form answer = <value>"
    return ""


def _modeling_semantic_audit(problem: str, modeling_result: str) -> str:
    """Catch mechanically checkable direction mistakes before code is written.

    This is intentionally narrow. It does not try to prove a mathematical
    model; it only compares an explicit difference-defined directed edge with
    the transition stated by the model. A failed audit forces the same
    persistent CodeAgent into model revision instead of allowing a wrong model
    to produce a plausible numeric result.
    """

    source = re.sub(r"\s+", " ", str(problem or "")).lower()
    model = re.sub(r"\s+", " ", str(modeling_result or "")).lower()
    difference_edge = (
        ("x_i - x_{i+1}" in source or "x_i-x_{i+1}" in source)
        and ("-1" in source and "19" in source)
    )
    if not difference_edge:
        return ""

    wrong_direction = bool(
        re.search(r"x\s*(?:->|→|到)\s*\(?\s*x\s*[-−]\s*1", model)
        or "decreases x" in model
        or "decreasing x" in model
        or "x 减 1" in model
        or "x-1 mod" in model
    )
    forward_evidence = bool(
        re.search(r"x\s*(?:->|→|到)\s*\(?\s*x\s*[+＋]\s*1", model)
        or "increases x" in model
        or "x 加 1" in model
        or "x+1 mod" in model
        or "x + 1 mod" in model
    )
    boundary_evidence = bool(
        ("19" in model and "0" in model)
        and ("19 -> 0" in model or "19→0" in model or "19 到 0" in model)
    )
    if wrong_direction and not forward_evidence:
        return (
            "The original condition is x_i - x_{i+1} in {-1,19}; solving for the next "
            "state gives x_{i+1}=x_i+1 mod 20, including 19->0. The modeling_result "
            "states the opposite direction. Revise the model before coding."
        )
    if not forward_evidence and not boundary_evidence:
        return (
            "The original difference-defined directed edge has not been audited. "
            "State the next-state direction and verify both an ordinary transition "
            "and the wrap-around transition before coding."
        )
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
    # Python prints ``AssertionError`` without a colon when the assertion has
    # no message. Keep that exception class so a failed smoke check is not
    # misreported as a generic process failure.
    match = re.search(
        r"(?m)^(?P<type>[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))"
        r"(?::\s*(?P<message>.*))?$",
        text,
    )
    if match and not execution.get("timed_out"):
        error_type = match.group("type")
        message = (match.group("message") or "").strip()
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
    if error_type == "AssertionError":
        statements = re.findall(
            r'(?m)^\s*File "[^"]+", line \d+, in [^\r\n]+\r?\n\s+([^\r\n]+)',
            stderr,
        )
        if statements:
            signature += ":at:" + re.sub(r"\s+", " ", statements[-1]).strip().lower()
    return {
        "error_type": error_type,
        "error_message": message[:2000],
        "root_cause": (
            (
                "AssertionError is executable-check feedback, not proof that the "
                "algorithm is wrong. First inspect the assertion input, expected "
                "value, and state/representation invariant; for a nontrivial "
                "expected count derive it with an independent tiny computation. "
                "Then patch the implementation only if the check is valid."
            )
            if error_type == "AssertionError"
            else (
                f"{error_type}: {message}. Inspect the traceback location and the "
                "invariant for the failing value before changing the code."
            )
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


_SMOKE_REQUIRED_PATTERN = re.compile(
    r"\b(?:enumerat\w*|dynamic programming|dp|recurr\w*|graph|paths?|"
    r"search|permutation\w*|combinat\w*|digit\w*|hamilton\w*|"
    r"subset\w*|transition\w*|states?)\b|"
    r"枚举|动态规划|递推|递归|图搜索|路径|状态转移|排列|组合|数位|哈密顿|子集",
    re.IGNORECASE,
)


def _requires_executable_smoke_test(problem: str, task: str, modeling: str) -> bool:
    """Require an executable cross-check for nontrivial finite computations."""

    # The modeling template itself says "finite state" for every task, so
    # classify from the requested obligation, not the agent's generic prose.
    text = " ".join((str(problem or ""), str(task or "")))
    return bool(_SMOKE_REQUIRED_PATTERN.search(text))


_VERIFY_RESULT_RE = re.compile(
    r"\A\s*<verify_result>\s*<reason>(?P<reason>.*?)</reason>\s*"
    r"<status>(?P<status>PASS|REPAIR_CODE|REVISE_MODEL)</status>\s*"
    r"</verify_result>\s*\Z",
    re.DOTALL,
)


def _parse_self_verification(raw: str, hard_check: ValidationResult) -> ValidationResult:
    match = _VERIFY_RESULT_RE.fullmatch(str(raw or ""))
    if not match or not match.group("reason").strip():
        return ValidationResult(
            status=REPAIR_CODE,
            reason="verify_result_parse_failed",
            repair_feedback="Return a complete verify_result with reason and status after checking the contract.",
            remaining_obligations=["verify_result_parse_failed"],
        )
    status = match.group("status")
    reason = match.group("reason").strip()
    if status == PASS and hard_check.status != PASS:
        return hard_check
    return ValidationResult(
        status=status,
        is_trustworthy=status == PASS,
        reason=reason,
        result=hard_check.result if status == PASS else "",
        checks=[*hard_check.checks, "code_agent_self_verified"] if status == PASS else [],
        remaining_obligations=[] if status == PASS else [reason],
    )


VERIFY_STAGE_PROMPT = """VERIFY MODE: Using the original problem, compute request, locked representation,
current program, executable assertions, and the preceding Sandbox record, check that the
printed result is the requested quantity at the full requested scale. Check endpoints,
direction, multiplicity, stop condition, and any unproved assumption. A zero exit code
alone does not establish semantic correctness. If a constraint or implementation is wrong,
choose REPAIR_CODE; if the mathematical model misstates the original task, choose
REVISE_MODEL. Preserve the numerical method stated by the task: do not replace a finite
quadrature estimate with the exact integral. For midpoint quadrature of a concave-down
function, midpoint rectangles are an upper bound, so do not use the opposite inequality
as a reason to reject the program. Trust a direct standard-library computation when its
requested precision is comfortably within floating-point accuracy; request a repair only
from concrete execution evidence or a valid mathematical inconsistency. PASS only if the
evidence supports the actual requested result. Before PASS, independently restate the
full target parameters from the original problem and compare them with the program's
final call and boundary construction. For labels written as 0 through n-1, the
population/cardinality is n, not n-1; a result for a smaller instance is a semantic
failure even when its smoke checks and an independent recurrence agree. Do not invent
execution or a proof. Respond only with
<verify_result><reason>specific evidence</reason><status>PASS|REPAIR_CODE|REVISE_MODEL</status></verify_result>."""


@dataclass(slots=True)
class ComputeSession:
    """Persistent messages and stage outputs for one compute task."""

    messages: list[dict[str, Any]]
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
        def size(messages: list[dict[str, Any]]) -> int:
            return sum(len(json.dumps(item, ensure_ascii=False)) for item in messages)

        total = size(session.messages)
        if total <= limit:
            return

        before_chars = total
        before_messages = len(session.messages)

        # A tool reply is only valid while its assistant tool_calls message is
        # present. Keep recent history in complete groups, not individual turns.
        groups: list[list[dict[str, Any]]] = []
        for item in session.messages:
            message = dict(item)
            if message.get("role") == "tool" and groups and groups[-1][-1].get("tool_calls"):
                groups[-1].append(message)
            else:
                groups.append([message])
        def last_group(predicate: Any) -> int | None:
            return next(
                (i for i in range(len(groups) - 1, -1, -1)
                 if predicate(groups[i][0])),
                None,
            )

        original = next(
            (i for i, group in enumerate(groups)
             if group[0].get("role") == "user"
             and "<problem>" in str(group[0].get("content") or "")
             and "<compute_task>" in str(group[0].get("content") or "")),
            None,
        )
        model = last_group(
            lambda item: item.get("role") == "assistant"
            and "<modeling_result>" in str(item.get("content") or "")
        )
        code = last_group(
            lambda item: item.get("role") == "assistant"
            and "<python_code>" in str(item.get("content") or "")
        )
        # The active code and its Sandbox reply must survive a long VERIFY
        # exchange; the last two turns alone may contain only format retries.
        required = {0, len(groups) - 1, *(i for i in (original, model, code) if i is not None)}
        selected = required | set(range(max(0, len(groups) - 8), len(groups)))

        def retained() -> list[dict[str, Any]]:
            return [item for i in sorted(selected) for item in groups[i]]

        kept = retained()
        while size(kept) > limit:
            removable = next((i for i in sorted(selected) if i not in required), None)
            if removable is None:
                break
            selected.remove(removable)
            kept = retained()
        after_chars = size(kept)
        if after_chars > limit:
            # Never silently truncate code, constraints, or a tool-call pair.
            # An oversize request must fail explicitly at the provider boundary.
            emit_runtime_event("compute_session_budget_exceeded", {
                "stage": "compute", "chars": after_chars, "limit": limit,
            })
        session.messages = kept
        emit_runtime_event(
            "compute_session_compacted",
            {
                "stage": "compute",
                "request_label": request_label,
                "before_chars": before_chars,
                "after_chars": size(session.messages),
                "before_messages": before_messages,
                "after_messages": len(session.messages),
                "current_stage": session.stage,
            },
        )

    def _append_message(self, session: ComputeSession, message: dict[str, Any]) -> None:
        session.messages.append(message)
        self._trim_session_messages(session)

    def _chat(self, session: ComputeSession, *, request_label: str) -> tuple[Any, str]:
        # A repair or model-revision prompt can make the previous append exceed
        # the budget. Compact immediately before the provider call as well as
        # after each response, so the request itself never carries stale history.
        self._trim_session_messages(session, request_label=request_label)
        if sum(len(json.dumps(item, ensure_ascii=False)) for item in session.messages) > max(
            8000, int(self.max_session_chars or 30000)
        ):
            raise ValueError("compute_session_context_budget_exceeded")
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

    def record_execution(self, session: ComputeSession, execution: dict[str, Any]) -> None:
        """Represent the actual Sandbox invocation as a valid chat tool-call pair."""

        call_id = f"compute_sandbox_{len(session.messages)}"
        assistant = session.messages[-1]
        if assistant.get("role") != "assistant":
            raise ValueError("sandbox execution must follow the current code")
        assistant["tool_calls"] = [{
            "id": call_id,
            "type": "function",
            "function": {"name": "sandbox_execute", "arguments": "{}"},
        }]
        self._append_message(session, {
            "role": "tool", "tool_call_id": call_id,
            "content": json.dumps(execution, ensure_ascii=False, sort_keys=True),
        })

    def verify(
        self, session: ComputeSession, *, hard_check: ValidationResult,
        prompt: str = VERIFY_STAGE_PROMPT,
    ) -> ValidationResult:
        session.stage = "VERIFY"
        self._append_message(session, {"role": "user", "content": prompt})
        _, raw = self._chat(session, request_label="compute_verify")
        return _parse_self_verification(raw, hard_check)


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
        model_revisions = 0
        code_repairs = 0
        seen_validation_failures: set[str] = set()
        assertion_failures: list[str] = []
        assertion_audit_escalated = False
        no_change_repairs = 0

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
        semantic_audit = _modeling_semantic_audit(
            problem, session.modeling_result
        )
        if semantic_audit:
            ambiguity = f"{ambiguity}; {semantic_audit}" if ambiguity else semantic_audit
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
            semantic_audit = _modeling_semantic_audit(
                problem, session.modeling_result
            )
            if semantic_audit:
                ambiguity = f"{ambiguity}; {semantic_audit}" if ambiguity else semantic_audit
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
            compute_agent.record_execution(session, execution_data)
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
            record_event(
                "compute_validation_started",
                model_revision=model_revisions,
                code_attempt=code_repairs,
                verifier="deterministic_code_check",
            )
            try:
                validation = deterministic_code_check(
                    modeling_result=session.modeling_result,
                    code=code,
                    execution=execution_data,
                    require_smoke_test=_requires_executable_smoke_test(
                        problem,
                        task,
                        session.modeling_result,
                    ),
                )
            except Exception as exc:
                diagnostics = _exception_diagnostics(
                    exc,
                    stage="CODE_CHECK",
                    request_label="deterministic_code_check",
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
                                f"compute_code_check_exception:{type(exc).__name__}"
                            ),
                        },
                    }
                )
                record_event(
                    "compute_code_check_exception",
                    **diagnostics,
                )
                return unresolved(
                    f"compute_code_check_exception:{type(exc).__name__}",
                    modeling_result=session.modeling_result,
                    code=code,
                    execution=execution,
                    stage="CODE_CHECK",
                    diagnostics=diagnostics,
                )
            if validation.status == PASS:
                if out_of_time():
                    return unresolved(
                        "compute_solver_deadline_before_verify",
                        validation=validation, code=code, execution=execution,
                        stage="VERIFY",
                    )
                compute_agent.max_tokens = max(256, self._int("compute_verify_max_tokens", 768))
                record_event("compute_verification_started", code_version=code_repairs + 1)
                hard_check = validation
                for verify_attempt in range(2):
                    if not begin_provider_request("VERIFY"):
                        return unresolved(
                            "compute_request_budget_exhausted",
                            validation=validation, code=code, execution=execution,
                            stage="VERIFY",
                        )
                    try:
                        validation = compute_agent.verify(
                            session, hard_check=hard_check,
                            prompt=(VERIFY_STAGE_PROMPT if not verify_attempt else
                                    "The previous VERIFY response was not a complete verify_result. "
                                    "Keep the same code and Sandbox record. Respond with exactly "
                                    "<verify_result><reason>evidence for this task</reason>"
                                    "<status>PASS|REPAIR_CODE|REVISE_MODEL</status></verify_result>. "
                                    "Choose exactly one status; no extra text."),
                        )
                    except Exception as exc:
                        diagnostics = _exception_diagnostics(
                            exc, stage="VERIFY", request_label="compute_verify"
                        )
                        record_event("compute_verification_exception", **diagnostics)
                        return unresolved(
                            f"compute_verify_exception:{type(exc).__name__}",
                            code=code, execution=execution, stage="VERIFY",
                            diagnostics=diagnostics,
                        )
                    if validation.reason != "verify_result_parse_failed":
                        break
                    record_event(
                        "compute_verification_format_error",
                        attempt=verify_attempt + 1,
                        raw_output=session.messages[-1].get("content", "")[:1000],
                    )
                if validation.reason == "verify_result_parse_failed":
                    attempts.append({
                        "model_revision": model_revisions,
                        "code_attempt": code_repairs,
                        "modeling_result": session.modeling_result,
                        "code": code,
                        "execution": execution_data,
                        "validation": validation.to_dict(),
                    })
                    return unresolved(
                        "compute_verify_parse_failed", validation=validation,
                        code=code, execution=execution, stage="VERIFY",
                    )
                record_event(
                    "compute_verification_completed", status=validation.status,
                    reason=validation.reason[:4000], message_count=len(session.messages),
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
                verifier="deterministic_code_check",
            )
            if out_of_time() and validation.status != PASS:
                return unresolved(
                    "compute_solver_deadline_after_validation",
                    modeling_result=session.modeling_result,
                    validation=validation,
                    code=code,
                    execution=execution,
                    stage="CODE_CHECK",
                )

            if validation.status == PASS:
                if out_of_time():
                    return unresolved(
                        "compute_solver_deadline_after_validation",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="CODE_CHECK",
                    )
                stdout = str(execution_data.get("stdout") or "")
                declared_unresolved = _declared_unresolved_output(stdout)
                if declared_unresolved:
                    return unresolved(
                        f"compute_agent_declared_unresolved:{declared_unresolved}",
                        modeling_result=session.modeling_result,
                        validation=validation,
                        code=code,
                        execution=execution,
                        stage="VERIFY",
                    )
                output_error = _output_contract_error(stdout)
                if output_error:
                    validation = ValidationResult(
                        status=REPAIR_CODE,
                        reason="final_output_contract_failed",
                        validation_summary=output_error,
                        repair_feedback=(
                            f"{output_error}. Keep the verified computation and "
                            "repair only the final output contract. Print no debug "
                            "or competing result lines. If the input is genuinely "
                            "insufficient, print exactly 'answer = unresolved'."
                        ),
                    )
                    record_event(
                        "compute_output_contract_failed",
                        reason=output_error,
                    )
                else:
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
                failure_diagnostics = _runtime_failure_diagnostics(execution_data)
                if failure_diagnostics["error_type"] == "AssertionError":
                    assertion_failures.append(failure_signature)
                else:
                    assertion_failures.clear()
                # Three independent assertion failures are evidence that the
                # verifier hypothesis, not merely the implementation, needs
                # review. Stay in the same CodeAgent session but move up to
                # model audit before spending another cosmetic repair turn.
                if (
                    len(assertion_failures) >= 3
                    and not assertion_audit_escalated
                    and model_revisions < max_model_revisions
                ):
                    assertion_audit_escalated = True
                    validation = ValidationResult(
                        status=REVISE_MODEL,
                        reason="repeated_smoke_assertion_failure_requires_model_audit",
                        model_feedback=(
                            "Several independently edited smoke assertions failed. "
                            "Audit the original mathematical contract and the test "
                            "expectations before changing the full algorithm. Derive "
                            "the tiny cases independently; replace any unsupported "
                            "hand-written constant, preserve the valid target model, "
                            "and return a corrected modeling_result."
                        ),
                        remaining_obligations=["smoke_expectation_audit"],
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
                    if len(assertion_failures) >= 2:
                        repair_feedback += (
                            "\nASSERTION ESCALATION: Different failing assertion lines "
                            "still count as a repeated verification failure. "
                            "Do not change the tolerance, expected constant, or "
                            "implementation just to pass the test. Re-derive the "
                            "small case independently from the original definition "
                            "(domain, step size, sampled points, weights, and units "
                            "when applicable). If its expected value is unsupported, "
                            "remove that assertion and replace it with a simple "
                            "valid boundary/representation invariant or an "
                            "independent small-case computation. Preserve the "
                            "working full-target algorithm and rerun it. "
                            "Recent failures: "
                            + "; ".join(assertion_failures[-3:])
                        )
                    if repeated_feedback:
                        repair_feedback = (
                            f"{repair_feedback}\n"
                            "The same failure recurred. Read the exact failing assertion, "
                            "its inputs and actual value. Check that the test itself is a "
                            "valid state under the original contract and the program's "
                            "base/representation invariant (e.g. a path mask must include "
                            "both start and end). Independently hand-check the expected "
                            "small-case value. If the test is wrong, correct only the test; "
                            "otherwise patch the broken recurrence or representation. "
                            "Do not re-submit an equivalent failing program."
                        )
                        if failure_signature.startswith("assertionerror:"):
                            repair_feedback += (
                                " If a hand-written witness is failing, stop editing it "
                                "by guesswork. Check every original constraint (including "
                                "each transition and distinctness), or derive a witness "
                                "from the already working search and independently check "
                                "it. Replace an unsupported assertion with a simple, "
                                "independently verifiable boundary or transition test; "
                                "preserve the working search and its full target."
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
                if pending_code == code:
                    no_change_repairs += 1
                    record_event(
                        "compute_code_repair_no_change",
                        code_attempt=code_repairs,
                        no_change_count=no_change_repairs,
                        failure_signature=failure_signature,
                    )
                    if no_change_repairs >= 2:
                        return unresolved(
                            "code_repair_no_change",
                            modeling_result=session.modeling_result,
                            validation=validation,
                            code=code,
                            execution=execution,
                            stage="REPAIR_CODE",
                        )
                    # Keep the same program in the persistent session for one
                    # focused re-run. The next identical failure activates the
                    # repeated-feedback escalation instead of a blind rewrite.
                    pending_code = code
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
                stage="VERIFY",
            )


__all__ = [
    "COMPUTE_AGENT_SYSTEM_PROMPT",
    "ComputeAgent",
    "ComputeSession",
    "ComputeSolver",
    "extract_modeling_result",
    "extract_python_code",
]
