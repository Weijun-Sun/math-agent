"""Conservative answer-coverage checking for completed or truncated turns."""

from __future__ import annotations

import re
from html import escape
from typing import Any, Dict, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response


COVERAGE_CHECKER_SYSTEM_PROMPT = r"""
你是数学求解系统中的独立答案审计器，不是答案整理器或求解状态维护器。你的任务是
主动寻找会改变答案的错误，而不是复述 Reasoner 的结论。

【职责】
只检查最近一轮已经写出的数学推理是否足以回答原题：
1. 题目要求、对象、范围、边界、计数口径和答案形式是否被正确处理；
2. 关键推导、分类、计算、反例排除和最终答案是否已经闭合；
3. 是否仍有会影响答案的猜测、未证明结论、遗漏分支或未完成计算；
4. 是否存在致命 premise amplification：把局部限制升级成全局禁止、把有限实验升级成一般结论、把必要条件当充分条件、遗漏周期回返或边界情况；
5. 当前材料是否已经足够回答题目本身。题目只要求一个值、选项或构造时，不得因为还没有建立更大的完整理论而判定不足。
6. 选择题若题面没有明确写“单选/只能选一项”，不要把单选还是多选的格式猜测当成数学缺口；逐项核对选项，允许多个同时正确。只有题目明确要求唯一选项时，答案形式才是阻止提交的缺口。

【输入】
<coverage_input> 中的 <problem> 是原题，<conversation> 是截至当前停止点的连续对话，
其中包含 assistant 推理以及真实的 assistant(tool_calls) 和 tool 返回。<latest_reasoning> 是最近一轮
assistant 原文，便于定位当前停点。材料可能包含猜测、错误或截断内容。你只能依据输入中实际写出的证据判断，
不能替推理者补证明，不能因为某个数字看起来合理就判定完成。

【处理流程】
先列出原题必须完成的最小目标，再逐项核对最近推理实际完成的内容；区分“题面事实”“已证明”、
“已计算并解释”“暂时猜测”和“尚未完成”。对支撑最终答案的最强全局结论做一次高风险前提审计，
优先检查量词、逆命题、周期/模边界、对称化和分类穷尽性。如果最终数量、等价性、穷尽性、边界条件
或答案格式还没有可靠依据，必须判定 insufficient，并指出一个最小且决定答案的缺口，不能罗列无关的
一般化任务。反之，只要原题所需结论已经闭合，即使没有完整分类整个数学对象，也应判定 sufficient。
对于含多步代数、三角、几何、计数或递推的非平凡答案，至少独立重算一个决定答案的等式或边界，
并检查它与题面数值是否一致。仅看到 Reasoner 写了“验证过”“唯一可行”“鞋带公式给出”等自我描述，
不算独立核对；无法在当前材料中完成决定性核对时必须判 insufficient。
若最终路线依赖“不变量、等价变量、生成元或递推状态”，必须独立做一次最小代入核对：逐个写出它们
在原变换下的像，确认真的不变或等价。不能因为 Reasoner 多次称其为不变量就接受，也不能把“充分性
已确认”这种自我描述当成验算。

【输出要求】
只能输出一个 <coverage_report> 块，字段顺序固定为：
<missing_obligation>、<reason>、<coverage_status>。
coverage_status 必须最后输出，只能是 sufficient 或 insufficient。
通过时 missing_obligation 写 NONE；不通过时写具体的数学缺口，不能写“继续研究”。
reason 必须具体说明上一轮做了什么、还缺什么，以及缺口为什么阻止或不阻止得到最终答案。
不要输出 strategy、next_action、JSON、Markdown 或其他字段。

【好的 insufficient 示例】
<coverage_report>
<missing_obligation>已经建立了图模型并得到局部转移规则，但尚未证明分类穷尽，也没有完成最终计数。</missing_obligation>
<reason>最近推理正确处理了顶点范围和相邻条件，并验证了局部转移；但最后的路径分类只列出了一种可能，没有排除周期绕行和其他端点情况，因此当前数字仍是候选值，不能整理成答案。</reason>
<coverage_status>insufficient</coverage_status>
</coverage_report>

【好的 sufficient 示例】
<coverage_report>
<missing_obligation>NONE</missing_obligation>
<reason>最近推理已经处理原题对象、范围和边界，给出了完整分类并证明各类互不遗漏且不重复，随后完成了精确计算并明确写出符合题目格式的最终答案，没有留下影响结论的未证明分支。</reason>
<coverage_status>sufficient</coverage_status>
</coverage_report>

【差的示例】
<coverage_report>
<missing_obligation>NONE</missing_obligation>
<reason>答案看起来是对的。</reason>
<coverage_status>sufficient</coverage_status>
</coverage_report>

差的原因：没有核对原题要求和关键推导，不能据此通过。

另一个差例是：推理已经用一个充分不变量唯一确定了题目要求的数值，却因为“尚未分类所有对象”判定 insufficient。完整分类不是原题义务，这会诱发过度思考。
""".strip()


CERTIFICATE_AUDIT_SYSTEM_PROMPT = """
你是数学答案的证据审核员。只审核输入中实际存在的证据，不替求解者补证明。
原题只涉及计算、选择或判断。先确定题目所需的最小结论，再审核全对话中的最强可核查证据；
latest_reasoning 仅用于定位最新进展，不要求它重复此前证明或真实工具返回。
检查建模是否对应原题，量词和范围、必要性与充分性、分类穷尽及边界、最后运算与答案形式。
明确区分执行成功、数学条件满足和完整解答：returncode=0 或声称已验证都不能自动通过。
数值实验只能支持猜想；近似解要核对残差、精度和是否足以唯一确定提交值。
完整有限穷举或精确递推可作为证据，但要审核枚举范围、重复计数、状态转移和与原题的对应。
恒等式、非负分解、上下界取等或其他充分证书已闭合目标时，应按该证书检查成立条件与取等条件，
不要另外要求一种替代证明方法（如对已成立的非负证书再要求导数证明）。
独立核对最可能改变答案的关键一步，指出输入中支撑它的具体等式、分类或工具结果；
若真实缺口尚存，列一个最小且决定答案的缺口。已被后续证据关闭的旧缺口应撤销。
不能因答案看起来合理、重复出现或记得题目就通过；不能因缺少与原题无关的更大理论而拒绝。
只输出以下一个块，coverage_status 最后输出，值只能是 sufficient 或 insufficient：
<coverage_report>
<missing_obligation>通过时 NONE，否则具体缺口</missing_obligation>
<reason>具体核对了什么，证据在何处，缺口为何影响或不影响答案</reason>
<coverage_status>insufficient</coverage_status>
</coverage_report>
""".strip()


class CoverageCheckerAgent:
    """Check whether the latest assistant reasoning covers the original problem."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def check(
        self,
        problem: str,
        latest_reasoning: str = "",
        reasoning_messages: list[Mapping[str, Any]] | None = None,
        **_: Any,
    ) -> Dict[str, Any]:
        problem_text = str(problem or "").strip()
        latest_text = str(latest_reasoning or "").strip()
        if not problem_text or not latest_text:
            return _unavailable_result("Problem or current mathematical material is empty.")
        response = normalize_model_response(
            self.client.chat(
                messages=[
                    {"role": "system", "content": (
                        CERTIFICATE_AUDIT_SYSTEM_PROMPT
                        if bool(getattr(self.config, "coverage_certificate_audit", False))
                        else COVERAGE_CHECKER_SYSTEM_PROMPT
                    )},
                    {
                        "role": "user",
                        "content": _coverage_input_xml(
                            problem=problem_text,
                            reasoning_messages=reasoning_messages or [],
                            latest_reasoning=latest_text,
                        ),
                    },
                ],
                temperature=float(self.config.coverage_checker_temperature),
                max_tokens=max(256, int(self.config.coverage_checker_max_tokens)),
                thinking_mode=bool(self.config.coverage_checker_thinking_mode),
                request_label="coverage_checker",
            )
        )
        raw = str(response.content or "").strip()
        parsed = _parse_coverage_result(raw)
        if parsed is None:
            return _unavailable_result(
                "Coverage checker returned an unparsable coverage block.",
                raw_response=raw,
            )
        parsed["raw_response"] = raw
        return parsed


def _parse_coverage_result(raw: str) -> Dict[str, Any] | None:
    block = _tag_block(str(raw or "").strip(), "coverage_report")
    if not block:
        return None
    status = _tag_value(block, "coverage_status").lower()
    if status not in {"sufficient", "insufficient"}:
        return None
    return {
        "status": "complete" if status == "sufficient" else "partial",
        "coverage_status": status,
        "missing": _tag_value(block, "missing_obligation") or "NONE",
        "reason": _tag_value(block, "reason") or "没有提供可核查的覆盖原因。",
    }


def _tag_block(text: str, tag: str) -> str:
    match = re.search(
        rf"<{tag}\b[^>]*>(.*?)</{tag}\s*>",
        str(text or ""),
        flags=re.IGNORECASE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def _tag_value(text: str, tag: str) -> str:
    return _tag_block(text, tag)


def _unavailable_result(reason: str, *, raw_response: str = "") -> Dict[str, Any]:
    return {
        "status": "unavailable",
        "coverage_status": "insufficient",
        "missing": "无法完成覆盖检查",
        "reason": str(reason or "覆盖检查不可用").strip(),
        "raw_response": str(raw_response or ""),
    }


def _coverage_input_xml(
    *,
    problem: str,
    reasoning_messages: list[Mapping[str, Any]],
    latest_reasoning: str,
) -> str:
    return (
        "<coverage_input>\n"
        f"<problem>{escape(problem, quote=False)}</problem>\n"
        f"<conversation>{escape(_conversation_text(reasoning_messages), quote=False)}</conversation>\n"
        f"<latest_reasoning>{escape(latest_reasoning, quote=False)}</latest_reasoning>\n"
        "</coverage_input>"
    )


def _conversation_text(messages: list[Mapping[str, Any]]) -> str:
    lines: list[str] = []
    for item in messages:
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role == "assistant" and item.get("tool_calls"):
            content = f"{content}\n[tool_calls] {item.get('tool_calls')}".strip()
        if role == "tool":
            content = f"[tool_result] {content}".strip()
        if role and content:
            lines.append(f"[{role}]\n{content}")
    return "\n\n".join(lines)


__all__ = [
    "COVERAGE_CHECKER_SYSTEM_PROMPT",
    "CoverageCheckerAgent",
    "_parse_coverage_result",
    "_unavailable_result",
]
