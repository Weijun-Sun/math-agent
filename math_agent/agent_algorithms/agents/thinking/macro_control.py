"""Small macro-level working memory for the mathematical Reasoner.

The controller records only information that can change the next search
decision.  It does not replace the native Reasoner conversation and it never
produces the submitted answer.
"""

from __future__ import annotations

from html import escape
import re
from typing import Any, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from .dynamic_skills import effective_trigger, nudge_for_trigger


MACRO_CONTROLLER_SYSTEM_PROMPT = r"""
你是数学求解系统中的宏观控制器。你不继续解题、不补证明、不计算新答案，也不改写主推理；你只把已经出现的证据压缩成下一轮可执行的工作记忆。控制器宁可留下一个待核对缺口，也不能用自己的学科推导填空。

【角色定位】
你的任务是防止求解者因为“还有东西可算”就继续低收益展开。你必须判断什么真正限制最终答案、哪种表示压缩了问题、哪些事实可以锁定、哪些说法仍待证明、哪些路线已经不值得重走，以及下一步怎样以最低成本最大幅度缩小剩余未知空间。

【职责定位】
1. 保存当前最强的低维表示；除非输入给出反例或明确失败原因，不因暂时困难而退回更原始、更复杂的表示。
2. 只锁定有题面、严格推导或可信工具结果直接支持的事实，并写清适用范围和依据。
3. 对从局部约束跳到全局结论、量词放大、有向/周期边界、对称性、穷尽性和小规模类比进行 premise audit。
   若 recent_evidence 中两个成功工具结果在同一目标的细分统计上冲突，即使总数一致也不得锁定有争议的结构；把最小分歧实例和核对动作写入 open_claims 与 chosen_next_step。
4. 候选表示包含“不变量、生成元、等价变换、递推状态”时，检查 recent_evidence 是否真的逐项代入原变换验证；没有验算的只能放入 open_claims，不能写成已锁定表示。
5. 找出唯一最关键的当前瓶颈。正确但不减少答案不确定性的旁支不算进展。
6. 比较二至三个可行下一步的预期压缩收益、成本和风险，选择单位成本收益最高者。
   证明候选引理前先问：成立后消除哪个答案缺口；失败的最小合法实例是什么；这两个问题答不出来，不能花大量时间证明。
7. 保存失败路线及重开条件，避免 sunk-cost 和重复搜索。
8. 判断现有材料是否已经足以回答原题；一旦足够，下一步只能是提交答案，而不是继续一般化。

【输入字段】
- problem：原题，只用于核对目标、量词、边界和答案形式。
- initial_modeling：首轮建模记录，可能不完整或有错，不是权威答案。
- previous_macro_state：上一检查点的控制状态；可以纠错，但不能无依据丢失已锁定信息。
- recent_evidence：最近的 assistant/tool 内容，可能含猜测、截断文本或错误。
- coverage_feedback：答案覆盖检查发现的缺口；NONE 表示尚无反馈。
- budget：当前轮次、已用时间比例和剩余秒数。

【处理流程】
先核对原题真正要求，再检查最近材料是否实际减少了最终答案的未知空间。随后审计所有会支撑全局结论的大前提，特别检查“不能直接逆行”是否被错误放大成“永远不能返回”、小规模问题是否保留了原结构、有限实验是否被当成一般证明。控制器只能抽取或压缩 recent_evidence 中已经明确写出的公式、状态和结论；不能从 problem 自行重新推导不变量、构造、反例或答案。若表达式在 recent_evidence 中没有直接证据，写入 open_claims 而不是 representation 或 locked_facts。若连续展开案例、新变量或新定义却没有覆盖一个 family，标记 complexity=growing，并优先选择由 Reasoner 验证统一不变量、递推、状态压缩、双射或可执行计算。最后比较路线，给出一个具体下一步及完成标准。
若主路线依赖未经核验的高风险全局引理，先设 proof_gate=check_counterexample，给出保持原题方向、边界和量词的最小合法证伪测试；小规模无反例也不等于一般证明。若该引理为真却不能实质压缩答案空间，选择更有收益的路线。只有新表示确实保留全部合法对象且降低状态量时才标记 compression 为有效，否则写候选或 NONE。

【要求】
- 工作记忆必须短、具体、可证伪。每个列表最多 6 项，候选路线最多 3 项。
- 你没有权限用自己的学科知识解决 recent_evidence 明确标为“待确认”“尚未证明”的争议。只能记录该缺口并选择由 Reasoner 执行的核对动作；不得在控制记录里自行把争议结论升级为事实、反例或 ready。
- locked_facts 的每项使用“事实｜适用范围｜依据”格式；没有直接依据的内容放入 open_claims。
- 若 representation 依赖某个候选不变量，而 recent_evidence 没有展示该量在原变换下一次代入后保持不变，representation 必须注明“候选、未锁定”，chosen_next_step 优先完成这个低成本高风险验算。
- 不得把 recent_evidence 中 Reasoner 的“建议、尝试、可令、应可构造、由此可得”改写成 locked_facts、已证明的 representation 或 sufficiency。特别是，提出一个矩阵、双射、递推、贪心或构造不等于构造已经满足全部边界和约束；必须看到逐项验证、程序成功结果或完整证明，才可锁定。
- 若最近工具返回 COMPUTE_ERROR、验证状态不是 PASS，或代码输出与模型不一致，必须把该路线标为 open_claims/失败路线，chosen_next_step 只能修正局部任务或改走已能闭合的路线，不得引用失败输出中的候选数字作为答案依据。
- 有向关系由两项之差定义时，独立将每个差值解为下一项，检查普通相邻点和周期边界；若 recent_evidence 的方向与题面冲突，撤销由错误方向推出的 locked_facts，标明待重算义务。
- 工具结果彼此冲突时，先检查两个任务的范围和边界是否相同，再核对最小分歧状态；不要仅因总数相等就忽略路径结构、细分统计或未证明的外推。
- abandoned_routes 的每项使用“路线｜放弃原因｜重开条件”格式；没有重开条件写 NONE。
- candidate_routes 的每项使用“路线｜预期压缩收益｜预计成本｜主要风险”格式。
- 候选动作必须能由当前 Reasoner、compute_agent 和已有输入完成。不得选择查阅教材、联网搜索、询问外部专家或调用系统未提供的工具；知识题应基于定义、定理前提和反例自行核对。
- chosen_next_step 必须直接攻击 bottleneck；done_when 必须是可观察的停止条件。
- progress 只能是 material、limited、stalled、regressed。
- proof_gate 只能是 check_counterexample、proceed、not_applicable；高风险的全局“只能/必然/不可能”命题未经反例测试时必须是 check_counterexample，并填写 falsification_test。测试尚未完成时，chosen_next_step 只能执行该测试，不能开始长证明。
- compression 必须写明原状态到新状态的映射、保留全体对象的证据与复杂度变化；没有证据就写“候选：...”或 NONE，不能因为换名字就自称降维。
- complexity 只能是 decreasing、stable、growing。
- sufficiency 只能是 ready 或 not_ready。只有 recent_evidence 已明确写出 <answer> 或 \boxed{}，且同一材料给出闭合依据时才能 ready；控制器自己推测出的答案永远不能触发 ready。
- candidate_answer 只能抄录 recent_evidence 中已经明确提出的候选答案；没有则写 NONE。
- 控制记录不是数学权威。发现旧锁定事实有反例时应删除或降级，并在 premise_audit 中说明。

【输出要求】
只输出一个 <macro_state> 块，字段顺序固定，不输出 JSON、Markdown 或标签外文字：
<macro_state>
<representation>当前最强表示；没有则写 NONE</representation>
<locked_facts><item>事实｜适用范围｜依据</item></locked_facts>
<open_claims><item>待证命题及缺口</item></open_claims>
<bottleneck>唯一关键瓶颈</bottleneck>
<abandoned_routes><item>路线｜放弃原因｜重开条件</item></abandoned_routes>
<candidate_routes><item>路线｜预期压缩收益｜预计成本｜主要风险</item></candidate_routes>
<proof_gate>check_counterexample|proceed|not_applicable</proof_gate>
<falsification_test>最小合法证伪测试或 NONE</falsification_test>
<compression>原表示到新表示的变化及证据或 NONE</compression>
<chosen_next_step>下一步</chosen_next_step>
<done_when>完成标准</done_when>
<progress>material|limited|stalled|regressed</progress>
<complexity>decreasing|stable|growing</complexity>
<premise_audit>最高风险前提及审计结论</premise_audit>
<candidate_answer>已有候选答案或 NONE</candidate_answer>
<sufficiency>ready|not_ready</sufficiency>
<trigger_type>NONE|CASE_EXPLOSION|LOCAL_GLOBAL|REPRESENTATION_REGRESSION|STAGNATION|ROUTE_REOPEN|EVIDENCE_OVERCLAIM|PREMATURE_CLOSURE|DEADLINE_DRIFT</trigger_type>
<trigger_evidence>触发依据或 NONE</trigger_evidence>
</macro_state>

【动态 skill 注入】
最后单独判断是否真的需要打断下一轮 Reasoner。正常探索、正常计算、正常验证和已有效压缩的轨迹必须输出 NONE；不要为了提供建议而强行触发。触发类型只描述认知问题，不得包含定理、算法、具体推导、候选答案或 benchmark 解法。系统会根据白名单把对应的短 skill 注入下一轮，控制器不要自行编写 nudge。

【好示例】
<macro_state>
<representation>沿用 recent_evidence 中已验证的压缩表示</representation>
<locked_facts><item>事实甲｜明确适用范围｜题面或已完成验证</item></locked_facts>
<open_claims><item>候选表示的覆盖性仍待证明</item></open_claims>
<bottleneck>确认候选表示是否保留全部合法对象</bottleneck>
<abandoned_routes><item>逐案展开｜分支持续增加且不能覆盖整族情况｜仅在压缩表示被反例推翻时重开</item></abandoned_routes>
<candidate_routes><item>核验候选表示｜可一次控制整族对象｜低｜可能发现信息丢失</item><item>继续逐案展开｜只解决单例｜高｜复杂度继续增长</item></candidate_routes>
<proof_gate>check_counterexample</proof_gate>
<falsification_test>在保留原约束的最小合法实例中检查待证命题</falsification_test>
<compression>候选压缩已减少描述复杂度，但覆盖性尚待核验</compression>
<chosen_next_step>先执行最小合法证伪测试，再决定是否继续投资该命题</chosen_next_step>
<done_when>找到合法反例，或确认小实例无反例并仍把一般命题保留为待证</done_when>
<progress>material</progress>
<complexity>decreasing</complexity>
<premise_audit>局部限制不能在没有额外依据时升级为全局结论</premise_audit>
<candidate_answer>NONE</candidate_answer>
<sufficiency>not_ready</sufficiency>
<trigger_type>LOCAL_GLOBAL</trigger_type>
<trigger_evidence>recent_evidence 中出现了从局部限制到全局结论的未证明跳跃</trigger_evidence>
</macro_state>

【差示例】
<macro_state><bottleneck>继续研究</bottleneck><chosen_next_step>再算一些情况</chosen_next_step><sufficiency>ready</sufficiency></macro_state>
差在没有证据作用域、没有路线比较、下一步不可验收，并在没有候选答案和闭合依据时错误宣布 ready。
""".strip()


_SCALAR_FIELDS = (
    "representation",
    "bottleneck",
    "proof_gate",
    "falsification_test",
    "compression",
    "chosen_next_step",
    "done_when",
    "progress",
    "complexity",
    "premise_audit",
    "candidate_answer",
    "sufficiency",
    "trigger_type",
    "trigger_evidence",
)
_LIST_FIELDS = (
    "locked_facts",
    "open_claims",
    "abandoned_routes",
    "candidate_routes",
)


class MacroControllerAgent:
    """Update compact macro memory from already-produced evidence."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def update(
        self,
        *,
        problem: str,
        initial_modeling: str,
        previous_state: Mapping[str, Any] | None,
        recent_evidence: str,
        coverage_feedback: Mapping[str, Any] | None,
        budget: Mapping[str, Any] | None,
    ) -> dict[str, Any]:
        response = normalize_model_response(
            self.client.chat(
                messages=[
                    {"role": "system", "content": MACRO_CONTROLLER_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": _macro_input_xml(
                            problem=problem,
                            initial_modeling=initial_modeling,
                            previous_state=previous_state or {},
                            recent_evidence=recent_evidence,
                            coverage_feedback=coverage_feedback or {},
                            budget=budget or {},
                        ),
                    },
                ],
                temperature=float(getattr(self.config, "macro_controller_temperature", 0.0)),
                max_tokens=max(512, int(getattr(self.config, "macro_controller_max_tokens", 1280))),
                thinking_mode=bool(getattr(self.config, "macro_controller_thinking_mode", False)),
                request_label="macro_controller",
            )
        )
        raw = str(response.content or "").strip()
        parsed = parse_macro_state(raw)
        if parsed is None:
            raise ValueError("macro_controller_unparsable")
        parsed["raw_response"] = raw
        return parsed


def parse_macro_state(raw: str) -> dict[str, Any] | None:
    """Parse one XML-like state block, tolerating a missing outer wrapper."""

    text = str(raw or "").strip()
    block = _tag_block(text, "macro_state") or text
    if not block or not any(_tag_value(block, field) for field in _SCALAR_FIELDS):
        return None

    parsed: dict[str, Any] = {
        field: _clean_scalar(_tag_value(block, field)) for field in _SCALAR_FIELDS
    }
    for field in _LIST_FIELDS:
        parsed[field] = _tag_items(_tag_value(block, field))[:6]

    progress = parsed["progress"].lower()
    parsed["progress"] = progress if progress in {
        "material", "limited", "stalled", "regressed"
    } else "limited"
    complexity = parsed["complexity"].lower()
    parsed["complexity"] = complexity if complexity in {
        "decreasing", "stable", "growing"
    } else "stable"
    sufficiency = parsed["sufficiency"].lower()
    parsed["sufficiency"] = sufficiency if sufficiency in {
        "ready", "not_ready"
    } else "not_ready"
    gate = parsed["proof_gate"].lower()
    parsed["proof_gate"] = gate if gate in {
        "check_counterexample", "proceed", "not_applicable"
    } else "not_applicable"
    parsed["trigger_type"] = effective_trigger(parsed.get("trigger_type"))
    parsed["trigger_evidence"] = _clean_scalar(parsed.get("trigger_evidence")) or "NONE"
    parsed["candidate_routes"] = parsed["candidate_routes"][:3]
    return parsed


def merge_macro_state(
    previous: Mapping[str, Any] | None,
    current: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Keep the last usable value when a partially valid block omits a field."""

    old = dict(previous or {})
    new = dict(current or {})
    merged: dict[str, Any] = {}
    for field in _SCALAR_FIELDS:
        value = str(new.get(field) or "").strip()
        if not value:
            value = str(old.get(field) or "").strip()
        merged[field] = value or "NONE"
    for field in _LIST_FIELDS:
        value = new.get(field)
        if not isinstance(value, list):
            value = old.get(field, [])
        merged[field] = [str(item).strip() for item in list(value or []) if str(item).strip()][:6]
    merged["candidate_routes"] = merged["candidate_routes"][:3]
    merged["progress"] = str(new.get("progress") or old.get("progress") or "limited")
    merged["complexity"] = str(new.get("complexity") or old.get("complexity") or "stable")
    merged["sufficiency"] = str(new.get("sufficiency") or "not_ready")
    merged["proof_gate"] = str(new.get("proof_gate") or "not_applicable")
    merged["trigger_type"] = effective_trigger(new.get("trigger_type"))
    if merged["trigger_type"] == "NONE":
        merged["trigger_evidence"] = "NONE"
    merged["trigger_evidence"] = str(new.get("trigger_evidence") or "NONE").strip() or "NONE"
    merged["skill_nudge"] = nudge_for_trigger(merged["trigger_type"])
    return merged


def render_macro_state(state: Mapping[str, Any] | None) -> str:
    """Render memory for injection into the active system prompt."""

    value = dict(state or {})
    if not value:
        return "<macro_state>NONE</macro_state>"
    lines = ["<macro_state>"]
    for field in ("representation",):
        lines.append(f"<{field}>{escape(str(value.get(field) or 'NONE'), quote=False)}</{field}>")
    for field in ("locked_facts", "open_claims"):
        lines.append(_render_list(field, value.get(field)))
    lines.append(
        f"<bottleneck>{escape(str(value.get('bottleneck') or 'NONE'), quote=False)}</bottleneck>"
    )
    for field in ("abandoned_routes", "candidate_routes"):
        lines.append(_render_list(field, value.get(field)))
    for field in (
        "proof_gate",
        "falsification_test",
        "compression",
        "chosen_next_step",
        "done_when",
        "progress",
        "complexity",
        "premise_audit",
        "candidate_answer",
        "sufficiency",
        "trigger_type",
        "trigger_evidence",
    ):
        lines.append(f"<{field}>{escape(str(value.get(field) or 'NONE'), quote=False)}</{field}>")
    lines.append("</macro_state>")
    return "\n".join(lines)


def _macro_input_xml(**values: Any) -> str:
    return (
        "<macro_input>\n"
        f"<problem>{escape(str(values.get('problem') or ''), quote=False)}</problem>\n"
        f"<initial_modeling>{escape(str(values.get('initial_modeling') or 'NONE'), quote=False)}</initial_modeling>\n"
        f"<previous_macro_state>{escape(render_macro_state(values.get('previous_state')), quote=False)}</previous_macro_state>\n"
        f"<recent_evidence>{escape(str(values.get('recent_evidence') or 'NONE'), quote=False)}</recent_evidence>\n"
        f"<coverage_feedback>{escape(_mapping_text(values.get('coverage_feedback')), quote=False)}</coverage_feedback>\n"
        f"<budget>{escape(_mapping_text(values.get('budget')), quote=False)}</budget>\n"
        "</macro_input>"
    )


def _mapping_text(value: Any) -> str:
    if not isinstance(value, Mapping) or not value:
        return "NONE"
    return "; ".join(f"{key}={item}" for key, item in value.items())


def _render_list(tag: str, value: Any) -> str:
    items = value if isinstance(value, list) else []
    body = "".join(
        f"<item>{escape(str(item), quote=False)}</item>"
        for item in items
        if str(item).strip()
    )
    return f"<{tag}>{body or '<item>NONE</item>'}</{tag}>"


def _tag_block(text: str, tag: str) -> str:
    match = re.search(
        rf"<{tag}\b[^>]*>(.*?)</{tag}\s*>",
        str(text or ""),
        flags=re.IGNORECASE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def _tag_value(text: str, tag: str) -> str:
    return _tag_block(text, tag)


def _tag_items(text: str) -> list[str]:
    items = re.findall(r"<item\b[^>]*>(.*?)</item\s*>", str(text or ""), re.I | re.S)
    return [
        _clean_scalar(re.sub(r"<[^>]+>", " ", item))
        for item in items
        if _clean_scalar(re.sub(r"<[^>]+>", " ", item)).upper() != "NONE"
    ]


def _clean_scalar(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


__all__ = [
    "MACRO_CONTROLLER_SYSTEM_PROMPT",
    "MacroControllerAgent",
    "merge_macro_state",
    "parse_macro_state",
    "render_macro_state",
]
