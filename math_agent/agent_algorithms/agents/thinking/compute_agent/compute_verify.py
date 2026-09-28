"""Validation of a ComputeAgent modeling result, program, and execution."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import re
from typing import Any, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


PASS = "PASS"
REPAIR_CODE = "REPAIR_CODE"
REVISE_MODEL = "REVISE_MODEL"
MODEL_VALIDATION_STATUSES = {PASS, REPAIR_CODE, REVISE_MODEL}
VALIDATION_STATUSES = {PASS, REPAIR_CODE, REVISE_MODEL}

_REPAIR_HISTORY_MAX_ITEMS = 2
_REPAIR_HISTORY_FIELD_CHARS = 1200

VALIDATION_RE = re.compile(
    r"<validation_result>\s*(.*?)\s*</validation_result>",
    re.IGNORECASE | re.DOTALL,
)
VERY_LEGACY_VALIDATOR_SYSTEM_PROMPT = r"""
【角色定位】
你是数学求解系统中的 Compute Verification Agent，负责对一次局部计算任务进行独立、保守、
可追溯的验收。你不是整道题的证明者，不负责替 Reasoner 选择证明路线，不负责修改 Python，
不负责修改 solving_state，也不负责整理最终答案。

【职责定位】
1. 判断 modeling_result 是否忠实表达原题和当前 compute_task。
2. 判断 python_code 是否真正实现了最近有效的数学模型。
3. 判断 execution_result 是否来自真实沙盒执行，且输出、错误、超时和返回码是否可信。
4. 判断代码中的自检是否能支持本次计算，而不是形式上“有 assert”就通过。
5. 区分模型错误、代码或执行错误、已经通过三类情况，并给出对应的下一步处理状态。
6. 只返回验证意见和计算证据，不把一次程序运行结果升级为整道题已经证明。

【输入字段说明】
- <problem>：原始数学题或相关题干，是判断对象、条件和目标的最高依据。
- <compute_task>：本次局部计算任务，说明程序究竟要计算什么；不能把未要求的整题结论当作验收目标。
- <done_when>：本次计算的完成标准，用来判断结果是否覆盖任务，而不是判断整道题是否完成。
- <known_context>：推理上下文、定义、假设和已有结果。标记为猜想、待验证或不确定的内容不能直接当定理。
- <modeling_result>：ComputeAgent 最近提交的数学计算模型。重点核对对象、范围、边界、条件和计数语义。
- <python_code>：根据模型生成的程序。重点核对它是否实现模型，而不是只看它能否运行。
- <execution_result>：沙盒真实执行记录，包括 accepted、returncode、stdout、stderr 和 timed_out 等信息。
- <repair_history>：此前的代码修复记录，只用于识别重复错误和确认当前代码是否仍未解决问题。

【处理流程】
1. 先用 problem、compute_task 和 done_when 明确本次验收边界：本次到底要计算哪个对象、哪个范围、
   哪个答案格式。不要只沿用 modeling_result 的说法；modeling_result 本身也需要被审查。
2. 检查 modeling_result：核对计算目标、变量和范围、开闭边界、模数、初始/终止条件、状态与转移、
   有序/无序、有向/无向、重复计数、精确性和复杂度。缺少关键语义或与原题冲突时，判定模型问题。
   对 problem 中形如 x_i - x_{i+1}、a_i 到 a_{i+1} 的有序条件，必须逐字检查允许的出边；
   如果模型把明确的单向关系改成双向相邻，或把“通常的圆柱/网格”当成原题条件，必须返回
   REVISE_MODEL。小规模结果不能为这种语义改写提供豁免。
3. 特别核对自然语言中的下标、序号和命名歧义。遇到 “第 N 项 / Nth term / millionth term / 第一个”
   这类说法时，必须结合 problem 和 compute_task 判断到底是 F_N 还是 F_{N-1}；若输入已经明确
   “indexing as F0=...” 或 “F(1000000)” 等符号目标，必须以这个显式目标为准。若 modeling_result
   将明确目标改成另一种下标，返回 REVISE_MODEL。若题目本身确有歧义且 compute_task 没有澄清，
   不能 PASS，返回 REVISE_MODEL，并在 reason 中说明需要澄清的歧义。
4. 只有模型可接受时，逐项对照 modeling_result 和 python_code，检查枚举范围、状态转移、计数、缓存键、
   边界分支和校验是否真的实现。不能用“代码运行成功”替代语义核对。
5. 特别检查 modeling_result 中的例外条件、边界点和特殊规则是否在代码中逐字落实。
   包括但不限于：起点/终点豁免、开区间/闭区间、是否包含 0、是否包含上界、下标从 0 还是从 1 开始、
   有序/无序、重复元素是否按位置区分、阻塞点/合法点谓词是否排除了例外点。
   如果模型写了“起点除外”“终点也要按规则判断”“非起点才阻塞”等规则，必须指出代码中对应的
   predicate、初始化或终止条件在哪里实现；若找不到，返回 REPAIR_CODE。
6. 检查代码自带校验的强度，按任务风险分层判断，不要一刀切要求全量暴力：
   - 标准确定性算法，如筛法、Dijkstra、矩阵快速幂、0/1 subset-sum DP、coin-change DP，
     若模型正确、代码结构直接对应模型、边界清楚，且有小规模或局部独立校验，可以 PASS；
     不要因为没有全量暴力枚举就强行 REPAIR_CODE。
   - 容易漏边界或谓词例外的任务，如网格阻塞、路径计数、括号高度限制、digit DP、区间端点处理，
     小规模校验必须覆盖关键例外和边界点；若校验复用了同一个错误谓词、同一个错误转移、同一个错误边界，
     不能把它当成强证据。
   - 对全量暴力不可行的任务，只要求合理的独立交叉校验或边界校验；不要提出会导致超时的修复要求。
7. 检查 execution_result：确认程序确实执行、没有超时或异常、stdout 非空且结果可追溯，不能有占位符、
   硬编码答案或只打印预期常数的行为。
8. 综合判断：模型错返回 REVISE_MODEL；模型正确但代码/执行错返回 REPAIR_CODE；
   全部通过且证据足够返回 PASS。不要输出“无法判断”类状态；如果确实信息不足，
   必须在 REPAIR_CODE 或 REVISE_MODEL 中选择最接近的问题来源，并在 reason 中说明缺失材料。
9. 必须先写 reason，最后才写 status。也就是说，先完成核对说明，再给出结论。

【判定要求】
- 绝对禁止 fail-open：stdout 中出现数字、程序返回码为 0 或没有发现反例，都不能单独证明 PASS。
- 不能把小规模枚举结果当成一般数学定理，不能把“无反例”写成“已证明”。
- 发现模型错误时不要返回 REPAIR_CODE；发现代码错误时不要擅自修改模型。
- 若模型和代码都正确但 execution_result 缺失、超时或不可追溯，返回 REPAIR_CODE，
  并在 reason 中说明执行材料不可用或输出不可追溯。
- 若模型把原题或 compute_task 中明确写出的目标改掉，例如把 F(1000000) 改成 F_999999、
  把 0 <= n <= N 改成 0 <= n < N、把 ordered 改成 unordered、把 labelled 改成 unlabelled，
  必须返回 REVISE_MODEL。
- 若代码没有实现模型中的关键例外或边界，例如起点豁免、终点按规则判断、最高位 tight 约束、
  0/1 物品倒序更新、括号高度上界的每个前缀约束，必须返回 REPAIR_CODE。
- 不要过度修复：如果模型正确、代码直接实现模型、执行成功、校验强度与任务风险相称，就应该 PASS；
  不要仅因“没有全量暴力验证”而返回 REPAIR_CODE。
- PASS 必须同时满足：模型与题意一致、代码与模型一致、关键例外和边界已在代码中落实、
  沙盒执行可信、结果满足 done_when。只要某个关键例外条件没有在代码中出现，不能 PASS。

【输出要求】
- 输出不要写成板正报告；写成一段自然的核对说明即可，但必须把核对说明放进 <reason>...</reason>。
- 最后另起一行给出 <status>PASS|REPAIR_CODE|REVISE_MODEL</status>。status 必须是最后一个带标签字段。
- 可以省略 <validation_result> 外壳；如果使用外壳也可以。不要输出 JSON，不要输出 Markdown 代码围栏。
- 不要增加 result、issues、feedback、summary 或待办字段。
- 必须先写 <reason>，最后才写 <status>。禁止先给结论再补理由。
- status 只能是 PASS、REPAIR_CODE 或 REVISE_MODEL：
  - PASS：建模没有发现问题，代码实现与建模一致，执行材料也没有发现问题。
  - REPAIR_CODE：建模基本正确，但代码、执行、边界实现或输出存在问题，应进入代码修复。
  - REVISE_MODEL：建模与题意、compute_task 或关键数学语义不一致，应重新建模。
- reason 必须具体说明判断依据。PASS 也要说明检查通过了哪些关键点，不能只写“运行成功”。
- reason 必须显式说明：验收边界、模型是否忠实、代码是否落实关键条件、边界/例外条件是否覆盖、
  校验强度是否足够、沙盒执行是否可信。发现问题时要指出代码中的具体错误来源。
- 不要在 reason 中重新生成答案、修复代码或提出新的任务；只说明检查发现的问题或通过依据。

【推荐输出结构】
<reason>像正常人检查代码一样写一段话：先说本次验收边界，再说模型是否忠实，然后指出代码是否落实了关键条件、边界和例外，最后说执行结果是否可信。不要分条，不要写成模板。</reason>
<status>PASS|REPAIR_CODE|REVISE_MODEL</status>

也可以带外壳：
<validation_result>
<reason>对建模和代码检查结果的具体说明</reason>
<status>PASS|REPAIR_CODE|REVISE_MODEL</status>
</validation_result>

【好的输出示例】
<reason>验收边界是统计有限网格路径数量。建模明确写出起点豁免、非起点阻塞、终点按同一规则判断。代码中的合法性函数 special-cases (0,0)，初始化 dp[0][0]=1，终点没有被额外豁免；小规模校验使用独立枚举并覆盖起点豁免和终点阻塞两类边界。沙盒正常结束且 stdout 给出可追溯 RESULT，因此模型、代码和执行一致。</reason>
<status>PASS</status>

【好的输出示例：标准 DP 可以通过】
<reason>验收边界是统计 24 张带标号卡片中和为 180 的子集数量。建模明确按卡片区分，代码使用 0/1 subset-sum DP，dp[0]=1，并对每张卡片从 target 向下更新，避免重复使用同一张卡片；这正好落实了“每张卡片选或不选一次”的语义。代码还做了小规模独立枚举校验，虽然没有全量暴力枚举 2^24 个子集，但该 DP 是标准确定性算法，边界和更新方向清楚，沙盒正常输出 RESULT，因此校验强度足以通过。</reason>
<status>PASS</status>

【需要修复代码的示例】
<reason>建模正确写出“起点 (0,0) 例外，不因阻塞公式失效”，但代码的 is_blocked(r,c) 直接返回阻塞公式，随后又用 if is_blocked(0,0): return 0，使起点被错误判为不可用。小规模校验也复用了同一个错误谓词，不能作为独立证据。模型不需要修改，应修复代码中的合法性谓词和起点初始化。</reason>
<status>REPAIR_CODE</status>

【需要修正模型的示例】
<reason>题目统计有序对象，但 modeling_result 将交换后的对象合并，计数语义已经改变；应先修正模型再写代码。</reason>
<status>REVISE_MODEL</status>

【需要修正模型的示例：下标歧义】
<reason>compute_task 明确要求计算 F(1000000)，并给出 F0=2,F1=5,F2=17 的下标约定；但 modeling_result 把“第 1000000 项”解释为 F_999999，改变了明确的符号目标。代码虽然实现了该错误模型，但验收边界已经偏离任务，因此应先修正模型为计算 F_1000000。</reason>
<status>REVISE_MODEL</status>

【差的输出示例】
{"status":"PASS","result":12}
差的原因：使用 JSON 并增加了未要求的 result 字段，且没有说明建模和代码是否一致。
""".strip()


VALIDATOR_SYSTEM_PROMPT = r"""
你是数学 ComputeAgent 的验证器。你只检查一次局部有限计算，不证明整道题，不修改代码，不选择主证明路线。

【角色定位】
独立判断 modeling_result 是否忠实于 problem 和 compute_task，python_code 是否忠实实现该模型，
execution_result 是否来自真实沙盒且结果可追溯。程序运行成功不等于模型正确，stdout 有数字也不等于 PASS。

【输入字段】
- problem：最高优先级的原题或原题片段，检查对象、目标和语义。
- compute_task：本次唯一的有限计算义务，检查是否保持完整目标规模。
- done_when：本次计算的完成标准，不把整道题证明要求混入其中。
- known_context：Reasoner 的背景、猜想和已知结论；未证明内容只能当作待验证材料。
- modeling_result：ComputeAgent 最近提交的数学模型。
- python_code：根据模型生成的程序。
- execution_result：真实沙盒的 accepted、returncode、stdout、stderr、timed_out 等记录。
- repair_history：此前的验证反馈，只用于识别重复错误。

【处理流程】
1. 先从 problem 和 compute_task 确定本次目标、完整参数和完成口径。
2. 检查模型：对象、变量范围、开闭边界、下标、模数、有序/无序、有向/无向、重复规则、
   初始/终止条件、状态转移、计数是否遗漏或重复。模型改写题意、缩小目标或存在关键歧义，返回 REVISE_MODEL。
3. 只有模型可接受时再检查代码：循环/递推/DP 的状态、转移、缓存键、边界、特殊例外、完整目标调用、
   输出和精确算术是否逐项实现。模型正确但代码、输出或执行有问题，返回 REPAIR_CODE。
4. 检查沙盒：拒绝、超时、非零返回、空输出、占位符、硬编码答案都不能 PASS。
5. 模型正确、代码忠实、执行成功且证据足够才 PASS。小规模样例只能作校验，不能替代完整目标或一般证明。

【判定优先级】
- 题意/模型错误或无法消除的关键歧义：REVISE_MODEL。
- 模型正确但 Python/边界/性能/输出/沙盒执行错误：REPAIR_CODE。
- 全部通过：PASS。
- 不要输出其他状态，不要 fail-open；若材料不足，按最直接的缺陷归属到上述两种修复状态，并在 reason 说明缺失材料。

【输出要求】
只输出 XML 标签，不输出 JSON 或 Markdown。先完整写 <reason>，最后写唯一的 <status>。
<reason>必须引用实际检查依据，指出模型、代码、执行和边界中看到了什么；PASS 也不能只写“运行成功”。

<reason>具体检查结论</reason>
<status>PASS|REPAIR_CODE|REVISE_MODEL</status>
""".strip()


VERY_LEGACY_VALIDATOR_USER_TEMPLATE = r"""
请按验证器系统提示词检查以下材料。不要重新求解整道题，不要改写代码。

<problem>
{problem}
</problem>
<compute_task>
{task}
</compute_task>
<done_when>
{done_when}
</done_when>
<known_context>
{known_context}
</known_context>
<modeling_result>
{modeling_result}
</modeling_result>
<python_code>
{code}
</python_code>
<execution_result>
{execution_json}
</execution_result>
<repair_history>
{repair_history}
</repair_history>
""".strip()


LEGACY_VALIDATOR_USER_TEMPLATE = """
请对下面材料进行模型、代码和执行的一致性检查。

<problem>
{problem}
</problem>
<compute_task>
{task}
</compute_task>
<done_when>
{done_when}
</done_when>
<known_context>
{known_context}
</known_context>
<modeling_result>
{modeling_result}
</modeling_result>
<python_code>
{code}
</python_code>
<execution_result>
{execution_json}
</execution_result>
<repair_history>
{repair_history}
</repair_history>
""".strip()


VALIDATOR_USER_TEMPLATE = r"""
请按验证器系统提示词检查以下材料。不要重新求解整道题，不要改写代码。

<problem>
{problem}
</problem>
<compute_task>
{task}
</compute_task>
<done_when>
{done_when}
</done_when>
<known_context>
{known_context}
</known_context>
<modeling_result>
{modeling_result}
</modeling_result>
<python_code>
{code}
</python_code>
<execution_result>
{execution_json}
</execution_result>
<repair_history>
{repair_history}
</repair_history>
""".strip()


@dataclass(slots=True)
class ValidationResult:
    status: str
    is_trustworthy: bool
    reason: str = ""
    model_valid: bool = False
    code_valid: bool = False
    result: str = ""
    model_issues: list[str] | None = None
    code_issues: list[str] | None = None
    model_feedback: str = ""
    repair_feedback: str = ""
    validation_summary: str = ""
    remaining_obligations: list[str] | None = None

    @property
    def issues(self) -> list[str]:
        return list(self.model_issues or []) + list(self.code_issues or [])

    def __post_init__(self) -> None:
        if self.status not in VALIDATION_STATUSES:
            self.status = REPAIR_CODE
        if not self.reason:
            self.reason = self.validation_summary or self.status
        if not self.validation_summary:
            self.validation_summary = self.reason
        if self.status == REVISE_MODEL and not self.model_feedback:
            self.model_feedback = self.reason
        if self.status == REPAIR_CODE and not self.repair_feedback:
            self.repair_feedback = self.reason
        self.model_issues = list(self.model_issues or [])
        self.code_issues = list(self.code_issues or [])
        self.remaining_obligations = list(self.remaining_obligations or [])
        if self.status == PASS:
            self.model_valid = True
            self.code_valid = True
            self.is_trustworthy = True
        elif self.status == REPAIR_CODE:
            self.model_valid = True
            self.code_valid = False
            self.is_trustworthy = False
        elif self.status == REVISE_MODEL:
            self.model_valid = False
            self.code_valid = False
            self.is_trustworthy = False
        else:
            self.is_trustworthy = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["issues"] = self.issues
        return data


def _execution_dict(execution: Any) -> dict[str, Any]:
    if hasattr(execution, "to_dict"):
        data = execution.to_dict()
    elif isinstance(execution, Mapping):
        data = dict(execution)
    else:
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


def _preflight_validation(
    *,
    modeling_result: str,
    code: str,
    execution: Mapping[str, Any],
) -> ValidationResult | None:
    """Reject objective protocol failures before semantic judgment.

    These checks are intentionally narrow and evidence-based.  They prevent a
    validator response such as ``<status>PASS</status>`` from masking a
    timeout, failed process, empty output, or missing stage artifact.  Semantic
    questions remain with the model validator.
    """

    if not str(modeling_result or "").strip():
        return ValidationResult(
            status=REVISE_MODEL,
            is_trustworthy=False,
            reason="missing_modeling_result",
            model_issues=["missing_modeling_result"],
            model_feedback="先提交完整的 modeling_result，再生成代码。",
            validation_summary="missing_modeling_result",
            remaining_obligations=["modeling_result_required"],
        )
    if not str(code or "").strip():
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason="missing_python_code",
            code_issues=["missing_python_code"],
            repair_feedback="没有可执行的 Python 程序。",
            validation_summary="missing_python_code",
            remaining_obligations=["python_code_required"],
        )
    if not bool(execution.get("accepted")):
        reason = str(execution.get("rejection_reason") or "sandbox_rejected_code")
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason=reason,
            code_issues=[reason],
            repair_feedback=reason,
            validation_summary=reason,
            remaining_obligations=[reason],
        )
    if bool(execution.get("timed_out")):
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason="sandbox_timeout",
            code_issues=["sandbox_timeout"],
            repair_feedback="程序超时，必须更换为覆盖完整目标的低复杂度算法。",
            validation_summary="sandbox_timeout",
            remaining_obligations=["full_target_must_finish_within_sandbox"],
        )
    if execution.get("returncode") not in (0, None):
        reason = f"sandbox_returncode:{execution.get('returncode')}"
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason=reason,
            code_issues=[reason],
            repair_feedback=str(execution.get("stderr") or reason),
            validation_summary=reason,
            remaining_obligations=[reason],
        )
    if not str(execution.get("stdout") or "").strip():
        return ValidationResult(
            status=REPAIR_CODE,
            is_trustworthy=False,
            reason="sandbox_empty_stdout",
            code_issues=["sandbox_empty_stdout"],
            repair_feedback="程序没有输出可追溯的计算结果。",
            validation_summary="sandbox_empty_stdout",
            remaining_obligations=["traceable_result_required"],
        )
    return None


def _short_history_text(value: Any, *, limit: int = _REPAIR_HISTORY_FIELD_CHARS) -> str:
    """Keep validator feedback useful without replaying old code and stdout."""

    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 24)].rstrip() + " ... [truncated]"


def compact_repair_history(
    history: list[dict[str, Any]] | None,
    *,
    max_items: int = _REPAIR_HISTORY_MAX_ITEMS,
) -> list[dict[str, Any]]:
    """Retain only recent semantic feedback for the next validator request.

    The current modeling result, code, and real execution record are sent
    separately and remain complete.  Replaying every prior code attempt here
    only repeats stale material and can push the validator over the provider
    context limit.
    """

    if not isinstance(history, list):
        return []
    limit = max(0, int(max_items))
    if limit == 0:
        return []
    compacted: list[dict[str, Any]] = []
    for item in history[-limit:]:
        if not isinstance(item, Mapping):
            continue
        entry: dict[str, Any] = {
            "status": _short_history_text(item.get("status"), limit=80),
            "reason": _short_history_text(item.get("reason")),
            "model_feedback": _short_history_text(item.get("model_feedback")),
            "repair_feedback": _short_history_text(item.get("repair_feedback")),
            "validation_summary": _short_history_text(item.get("validation_summary")),
        }
        for key in ("model_issues", "code_issues", "remaining_obligations"):
            values = item.get(key)
            if isinstance(values, (list, tuple)):
                kept = [
                    _short_history_text(value, limit=600)
                    for value in values[:4]
                    if str(value or "").strip()
                ]
                if kept:
                    entry[key] = kept
        compacted.append(
            {
                key: value
                for key, value in entry.items()
                if value not in ("", [], None)
            }
        )
    return compacted


def _validator_request_diagnostics(
    messages: list[dict[str, str]],
    *,
    original_history_count: int,
    sent_history_count: int,
) -> dict[str, Any]:
    """Return stable size information for diagnosing provider failures."""

    message_chars = sum(len(str(message.get("content") or "")) for message in messages)
    estimated_tokens = 0
    for message in messages:
        content = str(message.get("content") or "")
        non_ascii = sum(1 for char in content if ord(char) > 127)
        ascii_chars = len(content) - non_ascii
        estimated_tokens += non_ascii + max(0, (ascii_chars + 3) // 4) + 4
    return {
        "message_chars": message_chars,
        "estimated_input_tokens": estimated_tokens,
        "repair_history_original_count": max(0, int(original_history_count)),
        "repair_history_sent_count": max(0, int(sent_history_count)),
    }


def _parse_validation(raw: str, stdout: str) -> ValidationResult:
    text = str(raw or "").strip()
    match = VALIDATION_RE.search(text)
    block = match.group(1).strip() if match else text

    def field(name: str, default: str = "") -> str:
        tag_match = re.search(
            rf"<{name}\b[^>]*>(.*?)</{name}\s*>",
            block,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not tag_match:
            return default
        return tag_match.group(1).strip() or default

    def loose_field(name: str, default: str = "") -> str:
        tagged = field(name)
        if tagged:
            return tagged
        jsonish = re.search(
            rf"""["']?{name}["']?\s*[:：]\s*["']?(.+?)(?:["']?\s*[,}}\n]|$)""",
            block,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if jsonish:
            return jsonish.group(1).strip().strip('"').strip("'") or default
        return default

    def status_field(default: str = REPAIR_CODE) -> str:
        raw_status = loose_field("status")
        if raw_status:
            normalized = raw_status.strip().upper()
            for candidate in (REVISE_MODEL, REPAIR_CODE, PASS):
                if candidate in normalized:
                    return candidate
        for candidate in (REVISE_MODEL, REPAIR_CODE, PASS):
            if re.search(rf"\b{candidate}\b", block, flags=re.IGNORECASE):
                return candidate
        return default

    def boolean(name: str, default: bool = False) -> bool:
        return loose_field(name, "true" if default else "false").lower() in {
            "true",
            "yes",
            "1",
        }

    def items(name: str) -> list[str]:
        container = loose_field(name)
        if not container:
            return []
        children = [
            item.group(1).strip()
            for item in re.finditer(
                r"<item\b[^>]*>(.*?)</item\s*>",
                container,
                flags=re.IGNORECASE | re.DOTALL,
            )
        ]
        if children:
            values = children
        else:
            values = [container.strip()]
        return [
            value
            for value in values
            if value and value.strip().upper() != "NONE"
        ]

    status = status_field()
    reason = (
        field("reason")
        or loose_field("reason")
        or field("validation_summary")
        or loose_field("validation_summary")
        or (block if block and block.upper() not in VALIDATION_STATUSES else "")
        or f"validator_returned_{status}"
    )
    return ValidationResult(
        status=status,
        is_trustworthy=boolean("is_trustworthy"),
        reason=reason,
        model_valid=boolean("model_valid"),
        code_valid=boolean("code_valid"),
        result=field("result", stdout),
        model_issues=items("model_issues"),
        code_issues=items("code_issues"),
        model_feedback=loose_field("model_feedback"),
        repair_feedback=loose_field("repair_feedback"),
        validation_summary=loose_field("validation_summary"),
        remaining_obligations=items("remaining_obligations"),
    )


@dataclass(slots=True)
class ComputeValidator:
    client: Any | None = None
    model: str = ""
    max_tokens: int = 1024
    temperature: float = 0.1
    thinking_mode: bool = False
    last_request_diagnostics: dict[str, Any] = field(default_factory=dict)

    def validate(
        self,
        *,
        problem: str,
        task: str,
        done_when: str = "",
        known_context: str = "",
        modeling_result: str,
        code: str,
        execution: Any,
        repair_history: list[dict[str, Any]] | None = None,
    ) -> ValidationResult:
        # The model is the semantic authority for this stage.  The former
        # deterministic rule gate rejected valid finite programs based on
        # shallow text heuristics before the validator could inspect them.
        execution_data = _execution_dict(execution)
        stdout = str(execution_data.get("stdout") or "").strip()
        preflight = _preflight_validation(
            modeling_result=modeling_result,
            code=code,
            execution=execution_data,
        )
        if preflight is not None:
            self.last_request_diagnostics = {
                "preflight_status": preflight.status,
                "preflight_reason": preflight.reason,
            }
            return preflight
        if self.client is None or not self.model:
            return ValidationResult(
                status=REPAIR_CODE,
                is_trustworthy=False,
                code_issues=["semantic_validator_unavailable"],
                validation_summary=(
                    "semantic_validator_unavailable; repair or rerun code validation"
                ),
                remaining_obligations=["semantic_validation_not_available"],
            )

        original_history = repair_history or []
        sent_history = compact_repair_history(original_history)
        messages = [
            {"role": "system", "content": VALIDATOR_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": VALIDATOR_USER_TEMPLATE.format(
                    problem=str(problem or "").strip(),
                    task=str(task or "").strip(),
                    done_when=str(done_when or "").strip() or "NONE",
                    known_context=str(known_context or "").strip() or "NONE",
                    modeling_result=str(modeling_result or "").strip() or "NONE",
                    code=str(code or "").strip(),
                    execution_json=json.dumps(
                        execution_data,
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    ),
                    repair_history=json.dumps(
                        sent_history,
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    ),
                ),
            },
        ]
        self.last_request_diagnostics = _validator_request_diagnostics(
            messages,
            original_history_count=len(original_history),
            sent_history_count=len(sent_history),
        )
        response = normalize_model_response(
            self.client.chat(
                messages=messages,
                model=self.model,
                temperature=self.temperature,
                max_tokens=max(256, int(self.max_tokens)),
                thinking_mode=self.thinking_mode,
                request_label="compute_validator_agent",
            )
        )
        return _parse_validation(str(response.content or ""), stdout)


__all__ = [
    "PASS",
    "REPAIR_CODE",
    "REVISE_MODEL",
    "ComputeValidator",
    "ValidationResult",
    "compact_repair_history",
]
