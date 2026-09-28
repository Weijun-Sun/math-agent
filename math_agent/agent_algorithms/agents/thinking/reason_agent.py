from __future__ import annotations

import json
import ast
import hashlib
import re
import time
from collections.abc import Mapping
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import ModelResponse, normalize_model_response
from math_agent.agent_algorithms.generation_guard import inspect_generation
from math_agent.agent_algorithms.state import emit_runtime_event
from .initial_reasoning_agent import (
    INITIAL_REASONING_SYSTEM_PROMPT,
    INITIAL_REASONING_USER_PROMPT,
    REASONER_SYSTEM_PROMPT,
    build_initial_reasoning_messages,
)
from .compute_agent import COMPUTE_AGENT_TOOL, ComputeAgentTool


_TOOL_ARGUMENT_FIELDS = ("problem", "task", "context", "constraints")
_PSEUDO_COMPUTE_CALL_RE = re.compile(
    r"<\s*(?:tool_call|function\s*=?\s*['\"]?compute_agent|name\s*>\s*compute_agent)\b"
    r"|\bcompute_agent\s*\([^)]*\)",
    re.IGNORECASE,
)
_PROSE_COMPUTE_CALL_RE = re.compile(r"调用\s*compute_agent", re.IGNORECASE)
_PROSE_COMPUTE_POSITIVE_RE = re.compile(
    r"(?:需(?:要)?|应(?:当|该)?|必须|立即|现在)\s*调用\s*compute_agent"
    r"|调用\s*compute_agent\s*(?:完成|执行|计算|求解|进行|请求)"
    r"|(?:交给|发送给|提交给|让)\s*compute_agent\s*(?:完成|执行|计算|求解|处理)"
    r"|(?:将|把).{0,30}(?:计算|搜索|枚举|递推|编码).{0,30}(?:交给|发送给|提交给)\s*compute_agent",
    re.IGNORECASE,
)
_GENERIC_TOOL_REQUEST_RE = re.compile(
    r"(?:需要|应当|应该|必须|立即|现在)\s*(?:调用|使用|请求)\s*"
    r"(?:代码工具|计算工具|编程工具|compute_agent)"
    r"|(?:交给|发送给|提交给)\s*(?:代码工具|计算工具|编程工具|compute_agent)",
    re.IGNORECASE,
)
_PROSE_COMPUTE_NEGATIVE_RE = re.compile(
    r"(?:无需|不需(?:要)?|不要|不应(?:当|该)?|不得|不必|禁止)\s*(?:调用|使用|请求)\s*"
    r"(?:代码工具|计算工具|编程工具|compute_agent)",
    re.IGNORECASE,
)
_FINITE_PLAN_RE = re.compile(
    r"(?:非平凡|明确|完整|精确)?\s*(?:有限\s*)?(?:DP|动态规划|穷举|枚举|有限搜索|状态转移|批量递推|图搜索|精确计数|递推计算)"
    r"|(?:需|需要|应|必须|应当)\s*(?:构造|运行|执行|计算)\s*(?:DP|动态规划|程序|代码|递推|搜索|枚举|计数)",
    re.IGNORECASE,
)
_MECHANICAL_PLAN_RE = re.compile(
    r"Hamilton(?:ian)?\s*path|哈密(?:尔顿|顿)(?:路径|回路)|"
    r"有限状态(?:博弈|递推)|distinct[- ]digit|不同数字.*(?:搜索|构造)|"
    r"各位数字互不相同.*(?:逐层|构造|搜索|最大)|"
    r"数字和.{0,20}(?:窗口|搜索|枚举)|"
    r"数字和.{0,20}(?:最小|区间)|"
    r"Lempel[- ]?Ziv|LZ78|字典.{0,12}(?:解析|编码)|"
    r"(?:置换|排列).{0,20}(?:轮|过程).{0,20}(?:计数|模拟|搜索)|"
    r"(?:长度为\s*\d+|\d+\s*个).{0,40}(?:博弈|游戏).{0,40}(?:胜负|最优|状态|最终)",
    re.IGNORECASE,
)
_OPTIONAL_COMPUTE_PLAN_RE = re.compile(
    r"(?:在|基于).{0,60}(?:假设|猜测|候选).{0,180}(?:枚举|计算|验证|搜索)|"
    r"(?:验证|检验).{0,40}(?:小规模|小样例|局部|子问题|子游戏|2\s*[×x*]\s*4)|"
    r"(?:小规模|小样例|局部|子问题|子游戏|2\s*[×x*]\s*4).{0,80}(?:枚举|计算|验证|搜索)|"
    r"(?:无需|不需要|不必|不用).{0,50}(?:工具|外部|枚举|程序|代码|计算)|"
    r"(?:仅需|只需).{0,100}(?:有限次|少量|手工|低次|二项式|系数|代数).{0,80}(?:计算|展开|比较)|"
    r"(?:无|没有|尚无|无需|不需要|不必|不用).{0,30}(?:搜索|DP|动态规划|编程|程序|代码|枚举)|"
    r"(?:枚举|搜索).{0,50}(?:a|n|x).{0,30}(?:可能取值|所有可能).{0,120}(?:正整数|a\s*(?:≥|>=|\\geq)\s*1)|"
    r"(?:可能|是否).{0,60}(?:存在有限解|有限个|有界).{0,80}(?:枚举|搜索|计算)",
    re.IGNORECASE | re.DOTALL,
)
_NONTRIVIAL_FULL_PLAN_RE = re.compile(
    r"哈密(?:尔顿|顿)(?:路径|回路)|Hamilton(?:ian)?\s*path|"
    r"Lempel[- ]?Ziv|LZ78|"
    r"(?:N|n)\s*(?:>|≥|>=)\s*4\s*0\s*0.{0,160}(?:DP|递推|胜负|状态)|"
    r"(?:长度为\s*\d+|\d+\s*个).{0,80}(?:博弈|游戏).{0,100}(?:最优|胜负|状态|最终)|"
    r"(?:数字和|各位数字).{0,100}(?:连续|窗口|最小|完整搜索)|"
    r"(?:不同数字|各位互不相同).{0,100}(?:逐层|最大|完整|递归)|"
    r"(?:排列|置换).{0,100}(?:多轮|四轮|过程).{0,100}(?:精确|全部|完整|计数)|"
    r"(?:统计|计算|枚举).{0,100}(?:所有|全部|完整|精确).{0,100}(?:位|数字|排列|配置|路径|状态)|"
    r"(?:每个|各个|所有).{0,80}(?:k|N|n).{0,100}(?:计数|枚举|动态规划|DP|搜索)|"
    r"(?:k|N|n).{0,40}(?:从|取|范围|不超过|小于等于|≤|<=).{0,40}\d+.{0,100}(?:计数|枚举|动态规划|DP|搜索)|"
    r"(?:k|位数).{0,140}(?:1\s*(?:≤|<=|\\leq)|1\s*到).{0,140}\d+.{0,500}(?:总数|计数|递推|生成函数|系数)|"
    r"1\s*(?:≤|<=|\\leq)\s*(?:k|n|N).{0,80}(?:≤|<=|\\leq).{0,30}\d+.{0,800}(?:总数|计数|递推|生成函数|系数)|"
    r"\d+\s*个.{0,300}(?:方格|格子|棋盘|博弈|游戏).{0,1200}(?:状态|递推|最优|胜负|计算|搜索|枚举)",
    re.IGNORECASE | re.DOTALL,
)
_FULL_FINITE_OBJECTIVE_RE = re.compile(
    r"(?:统计|计数|求出|求得|计算|枚举|搜索).{0,180}"
    r"(?:全部|所有|完整|总数|每个|各个|满足条件的(?:对象|数|串|状态))"
    r".{0,180}(?:DP|动态规划|有限递推|状态转移|有限状态|枚举|穷举|搜索)"
    r"|(?:DP|动态规划|有限递推|状态转移|有限状态).{0,180}"
    r"(?:统计|计数|全部|所有|完整|总数|满足条件)",
    re.IGNORECASE | re.DOTALL,
)
_EXPLICIT_FINITE_TARGET_RE = re.compile(
    r"(?:每个|各个|所有)\s*k[^。；\n]{0,100}"
    r"(?:1\s*(?:到|至|-|\.\.)\s*\d+|\d+\s*个)"
    r"[^。；\n]{0,160}(?:统计|计算|计数|求和|总和)"
    r"[^。；\n]{0,120}(?:序列|数字串|状态|对象)|"
    r"(?:博弈|游戏|递推|动态规划|状态转移)[^。；\n]{0,260}"
    r"(?:计算|求出|求取|精确得到)[^。；\n]{0,80}"
    r"(?:[a-zA-Z_]\s*\(\s*\d+\s*\)|\d+\s*步|长度为\s*\d+)|"
    r"(?:递推|多项式)[^。；\n]{0,220}"
    r"(?:计算|展开|展开式|系数)[^。；\n]{0,120}"
    r"(?:[a-zA-Z_]\s*[_一二三四五六七八九十]*\s*\d+|\d+\s*项)|"
    r"(?:for\s+each|for\s+all)\s+k[^.;\n]{0,80}"
    r"(?:1\s*(?:to|through|-)\s*\d+|1\s*\.\.\s*\d+|\d+\s*values)[^.;\n]{0,160}"
    r"(?:count|sum|calculate|compute)[^.;\n]{0,60}(?:all|every|exact)|"
    r"(?:finite\s+game|game\s+recurrence|dynamic\s+programming)[^.;\n]{0,220}"
    r"(?:compute|calculate|evaluate)\s+[^.;\n]{0,60}[a-zA-Z_]\s*\(\s*\d+\s*\)|"
    r"(?:polynomial\s+recurrence|recurrence)[^.;\n]{0,180}"
    r"(?:evaluate|compute|expand|expansion)[^.;\n]{0,100}"
    r"(?:[a-zA-Z_]\s*[_]?\d+|\d+\s*terms)|"
    r"(?:evaluate|compute|expand|expansion)[^.;\n]{0,100}"
    r"(?:polynomial\s+recurrence|recurrence)[^.;\n]{0,100}"
    r"(?:[a-zA-Z_]\s*[_]?\d+|\d+\s*terms)|"
    r"(?:N\s*=\s*4\s*0\s*1|N\s*>\s*4\s*0\s*0)[^。；\n]{0,180}"
    r"(?:逐个|依次|首次|最小|计算|搜索|compute|search)[^。；\n]{0,100}"
    r"(?:W[_一般]?N|状态|候选\s*N|winning|first\s+valid)|"
    r"(?:N\s*=\s*4\s*0\s*1|N\s*>\s*4\s*0\s*0)[^。；\n]{0,140}"
    r"(?:W[_一般]?N|状态|候选\s*N|winning)[^。；\n]{0,100}"
    r"(?:逐个|依次|首次|最小|计算|搜索|compute|search|first\s+valid)",
    re.IGNORECASE | re.DOTALL,
)
_PROOF_OR_UNBOUNDED_PROBLEM_RE = re.compile(
    r"(?:find\s+all\s+functions?|all\s+functions?|for\s+all\s+real|"
    r"functional\s+equation|函数[^。\n]{0,40}(?:对所有|任意)实数|"
    r"丢番图|diophantine|all\s+positive\s+integers|"
    r"positive\s+integers[^。\n]{0,80}(?:all|find)|"
    r"所有正整数|所有正整数对|所有正整数解|all\s+pairs\s+of\s+positive\s+integers|"
    r"largest\s+constant|inequality|Sparkling|最大常数|不等式|"
    r"regardless\s+of\s+(?:the\s+)?strategy|maximal\s+positive\s+K|"
    r"无论[^。\n]{0,40}策略|最大正整数\s*K|"
    r"tiling|domino|tetramino|hexamino|铺砖|骨牌|四连块|六连块|"
    r"right\s+triangle|trigonometric|triangle|tan\s*\d|几何|三角|恒等式|"
    r"multiple\s*choice|选择题|选项|regression|heteroskedastic|"
    r"异方差|回归|概念辨析|定义辨析|\bA\.\s*[^\n]+\bB\.\s*[^\n]+\bC\.)",
    re.IGNORECASE | re.DOTALL,
)
_EXPLORATORY_ONLY_PLAN_RE = re.compile(
    r"(?:有限搜索|finite\s+search|bounded\s+search|上界估计|upper\s+bound\s+estimate|"
    r"小规模|小样例|small\s+(?:case|example)|候选|candidate|"
    r"(?:a|n|N)\s*(?:[<>≤≥]|<=|>=)\s*\d+).{0,180}"
    r"(?:是否|验证|检查|explor|test|whether|candidate)",
    re.IGNORECASE | re.DOTALL,
)
_COMPUTATIONAL_METHOD_RE = re.compile(
    r"(?:DP|动态规划|递推|状态转移|有限状态|枚举|穷举|搜索|计数|"
    r"寻找|找出|动态分析|序列|dynamic\s+programming|recurrence|"
    r"state\s+transition|enumerat|search|counting|find)",
    re.IGNORECASE,
)
_COMPUTATIONAL_GOAL_RE = re.compile(
    r"(?:计算|求出|求得|统计|计数|枚举|搜索|求和|最小|最大|首次|全部|精确|"
    r"compute|calculate|count|enumerate|search|sum|least|first|exact|all)",
    re.IGNORECASE,
)
_FINITE_SCALE_RE = re.compile(
    r"(?:\b\d{2,}\b|\d+\s*\.\.\s*\d+|\d+\s*(?:到|至|through|to)\s*\d+|"
    r"长度为\s*\d+|规模为\s*\d+|n\s*=\s*\d+|k\s*=\s*\d+)",
    re.IGNORECASE,
)
_SHORT_COMPUTATION_PLAN_RE = re.compile(
    r"(?:只需|仅需|只要|仅仅|无需|只有)[^。；\n]{0,80}"
    r"(?:\d+\s*(?:步|次|项)|少量|手工|a\s+few|only|just|few\s+steps|"
    r"small\s+(?:case|calculation))",
    re.IGNORECASE | re.DOTALL,
)
_NO_FINITE_PLAN_RE = re.compile(
    r"(?:无|没有|不存在|暂无|尚无|不含)\s*(?:明确的?\s*)?(?:有限\s*)?(?:DP|动态规划|穷举|枚举|有限搜索|状态转移|批量递推|图搜索|精确计数|递推计算|计算义务)",
    re.IGNORECASE,
)
_NO_COMPUTATION_OBLIGATION_RE = re.compile(
    r"(?:无|没有|尚无|无需|不需要|不必|不用)"
    r"[^。；\n]{0,60}"
    r"(?:搜索|DP|动态规划|枚举|穷举|程序|代码|计算|递推)"
    r"[^。；\n]{0,30}"
    r"(?:需求|必要|需要|义务)|"
    r"(?:仅需|只需)[^。；\n]{0,100}"
    r"(?:有限次|少量|手工|低次|二项式|系数|代数)"
    r"[^。；\n]{0,80}(?:计算|展开|比较)"
    r"[^。；\n]{0,30}(?:无|没有|无需|不需要|不必|不用)"
    r"[^。；\n]{0,30}(?:搜索|DP|动态规划|枚举|程序|代码|计算)"
    r"(?:需求|必要|需要)?",
    re.IGNORECASE | re.DOTALL,
)
_EXPLICIT_NO_COMPUTE_RE = re.compile(
    r"(?:无需|不需要|不必|不用|无须).{0,80}(?:调用工具|工具调用|搜索|枚举|DP|动态规划|编程|程序|代码|数值计算|具体计算)|"
    r"(?:不在此处|当前不|本轮不|暂不).{0,40}(?:调用计算工具|调用工具|使用计算工具|进行计算)|"
    r"(?:不调用|不要调用|禁止调用).{0,30}(?:计算工具|compute_agent|工具)|"
    r"(?:仅|只需|只要).{0,80}(?:小规模|小样例|局部|子问题).{0,80}(?:验证|观察|实验)|"
    r"(?:手动|手工).{0,80}(?:模拟|展开|计算).{0,80}(?:无需|不需要|不必|不用)",
    re.IGNORECASE,
)
_CONDITIONAL_COMPUTE_PLAN_RE = re.compile(
    r"(?:若|如果|如有|如需|若需|如果需要).{0,80}(?:有限计算|程序|代码|搜索|枚举|DP|动态规划)|"
    r"(?:可选|可以考虑|必要时).{0,60}(?:计算|搜索|枚举|程序|代码)|"
    r"(?:有限计算|计算义务|程序任务).{0,40}(?:若需|如需|如果需要|必要时)",
    re.IGNORECASE,
)
_TRIVIAL_COMPUTE_PLAN_RE = re.compile(
    r"(?:仅|只需|只要).{0,100}(?:代入|计算候选|比较候选|查表|查给定|短递推|少量|十几步|一两步)|"
    r"(?:给定|题面提供|参考数据).{0,100}(?:表|分位点|公式).{0,100}(?:代入|计算|比较)",
    re.IGNORECASE,
)
_UNBOUNDED_ENUM_PLAN_RE = re.compile(
    r"(?:枚举|穷举|搜索).{0,120}(?:a|b|n|x).{0,180}(?:正整数|整数|>=\s*1|≥\s*1|\\geq\s*1).{0,180}(?:N|所有|无限|无界)|"
    r"(?:a|b|n|x)\s*(?:>=|≥|\\geq)\s*1.{0,180}(?:枚举|穷举|搜索).{0,100}(?:N|所有|无界|无限)",
    re.IGNORECASE | re.DOTALL,
)


def _finite_plan_section(text: str) -> str:
    """Return the model's current next-step section for plan recovery.

    Problem definitions and already-derived formulas often contain words such
    as ``count`` or ``compute``.  Only the current obligation should be
    eligible for recovery when a provider drops a native tool call.
    """

    value = str(text or "")
    matches = list(
        re.finditer(
            r"(?:^|\n)\s*(?:4\s*[.、:]\s*)?(?:下一步|后续步骤|后续计划)",
            value,
            flags=re.IGNORECASE,
        )
    )
    if matches:
        return value[matches[-1].end() :]
    return value
class ReasoningDeadlineReached(RuntimeError):
    """Raised before starting another model/tool request after the cutoff."""


def _pseudo_compute_tool_call(
    text: str,
    fallback_problem: str,
    *,
    allow_finite_plan: bool = False,
) -> dict[str, Any] | None:
    """Recover a tag-shaped compute request emitted as ordinary model text.

    Some Intern responses put ``<tool_call>`` in ``content`` while leaving the
    native ``tool_calls`` field empty.  Treating that as a completed reasoning
    turn loses the requested computation.  Recovery is deliberately narrow:
    a recognizable compute marker and a non-empty task are both required.
    """

    value = str(text or "")
    plan = _finite_plan_section(value)
    structured_request = bool(_PSEUDO_COMPUTE_CALL_RE.search(value))
    prose_request = (
        bool(_PROSE_COMPUTE_POSITIVE_RE.search(value))
        or bool(_GENERIC_TOOL_REQUEST_RE.search(value))
    ) and not bool(
        _PROSE_COMPUTE_NEGATIVE_RE.search(value)
    )
    # Fixed-rule parsing/encoding is a deterministic computation even when a
    # model incorrectly describes it as something to do by hand.  This is a
    # class-level rule, not a problem- or answer-specific route.
    mechanical_encoding = bool(
        re.search(r"Lempel[- ]?Ziv|LZ78", value, flags=re.IGNORECASE)
    ) and bool(re.search(r"编码|解析|二进制|bit", value, flags=re.IGNORECASE))
    conditional_plan = bool(_CONDITIONAL_COMPUTE_PLAN_RE.search(plan))
    trivial_plan = bool(_TRIVIAL_COMPUTE_PLAN_RE.search(plan))
    unbounded_enum_plan = bool(_UNBOUNDED_ENUM_PLAN_RE.search(plan))
    explicitly_noncomputational = bool(
        _NO_COMPUTATION_OBLIGATION_RE.search(plan)
    )
    combined_target_text = f"{plan}\n{fallback_problem}"
    has_scoped_next_step = plan.strip() != value.strip()
    problem_backed_finite_objective = (
        has_scoped_next_step
        and bool(_COMPUTATIONAL_METHOD_RE.search(plan))
        and bool(_COMPUTATIONAL_GOAL_RE.search(combined_target_text))
        and bool(_FINITE_SCALE_RE.search(fallback_problem))
    )
    full_finite_objective = bool(
        _NONTRIVIAL_FULL_PLAN_RE.search(plan)
        or _FULL_FINITE_OBJECTIVE_RE.search(plan)
        or _EXPLICIT_FINITE_TARGET_RE.search(plan)
        or problem_backed_finite_objective
    )
    if _SHORT_COMPUTATION_PLAN_RE.search(plan) and not problem_backed_finite_objective:
        full_finite_objective = False
    if not full_finite_objective:
        # Models often describe a bounded DP in prose instead of using the
        # exact phrase "full finite computation".  Require all three signals:
        # a counting objective, an algorithmic state/recurrence, and an
        # explicit finite scale.  This does not classify a bare short
        # recurrence such as "compute P15" as a tool obligation.
        count_objective = bool(
            re.search(
                r"统计|计数|个数|总数|全部|所有|累加|系数|精确数量|exact\s+(?:count|number)",
                plan,
                re.IGNORECASE,
            )
        )
        algorithm_signal = bool(
            re.search(r"DP|动态规划|递推|状态转移|有限状态|系数|enumerat|counting", plan, re.IGNORECASE)
        )
        finite_scale = bool(
            re.search(
                r"有限|规模|范围|位数|长度|\b\d+\s*(?:项|步|位|个)|"
                r"\b\d+\s*(?:to|through|\.\.|-|–)\s*\d+",
                plan,
                re.IGNORECASE,
            )
        )
        full_finite_objective = count_objective and algorithm_signal and finite_scale
        # A short expansion may contain a number, a coefficient calculation,
        # and the word DP while explicitly saying that no search/DP is needed.
        # Do not let those incidental signals promote it into a tool obligation.
        if explicitly_noncomputational:
            full_finite_objective = False
    explicit_finite_plan = mechanical_encoding or (
        (
            bool(_FINITE_PLAN_RE.search(plan))
            or bool(_MECHANICAL_PLAN_RE.search(plan))
            or full_finite_objective
        )
        and (
            full_finite_objective
            or not bool(_NO_FINITE_PLAN_RE.search(plan))
        )
        and (
            full_finite_objective
            or (
                not bool(_PROSE_COMPUTE_NEGATIVE_RE.search(value))
                and not bool(_EXPLICIT_NO_COMPUTE_RE.search(plan))
            )
        )
    )
    if not structured_request and not prose_request and not (
        allow_finite_plan and explicit_finite_plan
    ):
        return None
    if (
        allow_finite_plan
        and not structured_request
        and _PROOF_OR_UNBOUNDED_PROBLEM_RE.search(fallback_problem)
    ):
        # Content recovery is a compatibility path, not a second reasoner.
        # For proof, strategy, and unbounded classification problems, prose
        # about a finite check must stay in history. A genuine computation
        # must use the native structured tool protocol.
        return None
    if (
        allow_finite_plan
        and not structured_request
        and not full_finite_objective
        and _PROOF_OR_UNBOUNDED_PROBLEM_RE.search(fallback_problem)
    ):
        # A content recovery is only a hint. It must not turn an unbounded
        # classification/proof task into an executable search, even when the
        # model describes finite substitutions or a finite toy check.
        return None
    if (
        allow_finite_plan
        and not structured_request
        and _PROOF_OR_UNBOUNDED_PROBLEM_RE.search(fallback_problem)
        and _EXPLORATORY_ONLY_PLAN_RE.search(plan)
    ):
        # A bounded probe can guide a proof, but it is not the complete
        # unbounded obligation and must not be promoted to a code request.
        return None
    # A modeling response often mentions an optional toy check, an unproved
    # ansatz, or explicitly says that no program is needed. That is not a
    # request for the tool. Only recover a finite plan when the model itself
    # made a direct native/prose request, or when its plan is not qualified in
    # one of these ways.
    if (
        allow_finite_plan
        and not structured_request
        and not prose_request
        and bool(_OPTIONAL_COMPUTE_PLAN_RE.search(plan))
    ):
        # A complete target takes precedence over optional toy checks and an
        # erroneous "no tool needed" sentence in the same modeling response.
        # Suppress only when no complete finite obligation is identifiable.
        if not full_finite_objective and not mechanical_encoding:
            return None
    if (
        allow_finite_plan
        and not structured_request
        and not prose_request
        and not mechanical_encoding
        and (conditional_plan or trivial_plan or unbounded_enum_plan)
        and not full_finite_objective
    ):
        return None
    if (
        allow_finite_plan
        and not structured_request
        and not prose_request
        and explicitly_noncomputational
        and not full_finite_objective
        and not mechanical_encoding
    ):
        return None
    recovered = _xml_tool_arguments(value)
    if not recovered.get("task"):
        recovered = _loose_tool_arguments(value)
    if not recovered.get("task"):
        if not prose_request and not (allow_finite_plan and explicit_finite_plan):
            return None
        recovered = {
            "problem": fallback_problem,
            "task": plan or value,
            "context": "The Reasoner explicitly identified a finite computational obligation in its own response.",
            "constraints": "Preserve every range, boundary, and counting convention stated in the request.",
        }
    normalized, _parse_ok, canonical = _normalize_tool_arguments(
        recovered,
        fallback_problem=fallback_problem,
    )
    return {
        "id": "recovered_compute_call_1",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": canonical,
        },
        "_recovered_from_content": True,
        "_normalized_arguments": normalized,
    }


def _remove_pseudo_compute_call(text: str) -> str:
    """Remove protocol markup from assistant prose before storing history."""

    value = str(text or "")
    value = re.sub(
        r"<\s*tool_call\s*>.*?<\s*/\s*tool_call\s*>",
        "",
        value,
        flags=re.IGNORECASE | re.DOTALL,
    )
    value = re.sub(
        r"<\s*function\s*=?\s*['\"]?compute_agent['\"]?\s*>.*?<\s*/\s*function\s*>",
        "",
        value,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return value.strip()


def _text_argument(value: Any) -> str:
    """Convert repaired tool values into strings accepted by ComputeAgent."""

    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _balanced_json_object(text: str) -> str:
    """Extract the first balanced object from text without parsing its contents."""

    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    quoted = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return ""


def _xml_tool_arguments(text: str) -> dict[str, Any]:
    """Accept the occasional tag-shaped tool arguments emitted by a model."""

    values: dict[str, Any] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        patterns = (
            rf"<{field}>\s*(.*?)\s*</{field}>",
            rf"<(?:parameter|argument)\s+name\s*=\s*['\"]?{field}['\"]?\s*>\s*(.*?)\s*</(?:parameter|argument)>",
            rf"<(?:parameter|argument)\s*=\s*['\"]?{field}['\"]?\s*>\s*(.*?)\s*</(?:parameter|argument)>",
        )
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
            if match:
                values[field] = match.group(1).strip()
                break
    return values


def _loose_tool_arguments(text: str) -> dict[str, Any]:
    """Recover string fields from a partly truncated JSON-like payload."""

    values: dict[str, Any] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        match = re.search(
            rf"[\"']?{field}[\"']?\s*:\s*(?:\"((?:\\.|[^\"\\])*)\"|'([^']*)'|([^,}}\n]+))",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if not match:
            continue
        value = next((part for part in match.groups() if part is not None), "")
        if match.group(1) is not None:
            try:
                value = json.loads(f'"{match.group(1)}"')
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        values[field] = str(value).strip().rstrip(",}").strip()
    return values


def _normalize_tool_arguments(
    raw: Any,
    *,
    fallback_problem: str = "",
) -> tuple[dict[str, str], bool, str]:
    """Repair common tool-call argument variants before the next API request.

    The provider requires ``function.arguments`` to be strict JSON. The model may
    still return a dict, fenced JSON, a Python-literal dict, XML-like fields, or
    a truncated/partly malformed payload. We preserve all recoverable fields and
    always return a valid four-field JSON object for the tool-message round trip.
    """

    original = raw if isinstance(raw, str) else ""
    text = original.strip()
    parsed: Any = raw if isinstance(raw, dict) else None
    candidates = [text]
    unfenced = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    if unfenced and unfenced not in candidates:
        candidates.append(unfenced)
    object_text = _balanced_json_object(unfenced or text)
    if object_text and object_text not in candidates:
        candidates.append(object_text)

    parse_ok = isinstance(parsed, dict)
    if parsed is None:
        for candidate in candidates:
            if not candidate:
                continue
            try:
                value = json.loads(candidate)
            except (TypeError, ValueError, json.JSONDecodeError):
                try:
                    value = ast.literal_eval(candidate)
                except (SyntaxError, ValueError, TypeError):
                    continue
            if isinstance(value, dict):
                parsed = value
                parse_ok = True
                break
    if not isinstance(parsed, dict):
        parsed = _xml_tool_arguments(text)
        loose = _loose_tool_arguments(text)
        for field, value in loose.items():
            parsed.setdefault(field, value)
        parse_ok = bool(parsed)

    aliases = {
        "compute_task": "task",
        "objective": "task",
        "instruction": "task",
        "variables": "task",
        "background": "context",
        "known_context": "context",
        "requirements": "constraints",
        "limits": "constraints",
    }
    normalized: dict[str, str] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        value = parsed.get(field, "")
        if not value:
            for alias, target in aliases.items():
                if target == field and parsed.get(alias):
                    value = parsed[alias]
                    break
        normalized[field] = _text_argument(value)

    if not normalized["problem"]:
        normalized["problem"] = str(fallback_problem or "").strip()
    if not normalized["task"] and text:
        normalized["task"] = text
    return normalized, parse_ok, json.dumps(normalized, ensure_ascii=False)


def _compute_obligation_fingerprint(
    problem: str,
    arguments: Mapping[str, Any],
) -> str:
    """Return a stable identity for one finite computation obligation.

    The identity deliberately uses the original problem and the requested
    task, but excludes free-form context.  Context changes as reasoning
    advances; changing it must not turn the same calculation into a second
    execution.  The full target remains in ``task`` so a small-case probe and
    the requested instance stay distinct.
    """

    def normalize(value: Any) -> str:
        return re.sub(r"\s+", " ", str(value or "").strip().lower())

    payload = "\n".join(
        (
            normalize(problem),
            normalize(arguments.get("task")),
            normalize(arguments.get("constraints")),
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _compute_result_cache(
    messages: list[dict[str, Any]],
    problem: str,
) -> dict[str, dict[str, Any]]:
    """Collect completed tool results so repeated calls can be replayed safely."""

    cache: dict[str, dict[str, Any]] = {}
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        for call in message.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            function = call.get("function")
            if not isinstance(function, dict) or function.get("name") != "compute_agent":
                continue
            raw = function.get("arguments")
            arguments, _parse_ok, _canonical = _normalize_tool_arguments(
                raw, fallback_problem=problem
            )
            call_id = str(call.get("id") or "")
            result_message = next(
                (
                    item
                    for item in messages[index + 1 :]
                    if isinstance(item, dict)
                    and item.get("role") == "tool"
                    and str(item.get("tool_call_id") or "") == call_id
                ),
                None,
            )
            if result_message is None:
                continue
            content = str(result_message.get("content") or "").strip()
            is_error = content.startswith("COMPUTE_ERROR:")
            fingerprint = _compute_obligation_fingerprint(problem, arguments)
            cache[fingerprint] = {
                "status": "error" if is_error else "success",
                "result": content,
                "stdout": "" if is_error else content,
                "stderr": "",
                "execution_time": 0.0,
                "returncode": None if is_error else 0,
                "rejection_reason": content.removeprefix("COMPUTE_ERROR: ").strip()
                if is_error
                else "",
                "validation_summary": content,
                "remaining_obligations": [content] if is_error else [],
                "reused": True,
                "obligation_fingerprint": fingerprint,
            }
    return cache


def _normalize_compute_tool_result(value: Any) -> dict[str, Any]:
    """Keep the tool-message protocol valid even when an adapter misbehaves."""

    if not isinstance(value, dict):
        reason = f"compute_tool_returned_invalid_result:{type(value).__name__}"
        return {
            "status": "error",
            "result": f"COMPUTE_ERROR: {reason}",
            "stdout": "",
            "stderr": "",
            "execution_time": 0.0,
            "returncode": None,
            "rejection_reason": reason,
            "validation_summary": reason,
            "remaining_obligations": [reason],
        }

    status = str(value.get("status") or "").strip().lower()
    status = "success" if status in {"success", "validated"} else "error"
    reason = str(value.get("rejection_reason") or "").strip()
    if status == "error" and not reason:
        reason = "compute_tool_failed_without_reason"
    try:
        execution_time = max(0.0, float(value.get("execution_time") or 0.0))
    except (TypeError, ValueError):
        execution_time = 0.0
    obligations = value.get("remaining_obligations")
    if isinstance(obligations, (list, tuple, set)):
        obligations = [str(item) for item in obligations if str(item).strip()]
    elif obligations:
        obligations = [str(obligations)]
    else:
        obligations = [reason] if reason else []
    result_text = str(value.get("result") or "").strip()
    if status == "success" and not result_text and not str(
        value.get("stdout") or ""
    ).strip():
        status = "error"
        reason = "compute_tool_success_without_result"
    if status == "error" and not result_text:
        result_text = f"COMPUTE_ERROR: {reason}"
    return {
        "status": status,
        "result": result_text,
        "stdout": str(value.get("stdout") or ""),
        "stderr": str(value.get("stderr") or ""),
        "execution_time": execution_time,
        "returncode": value.get("returncode"),
        "rejection_reason": reason,
        "validation_summary": str(value.get("validation_summary") or reason),
        "remaining_obligations": obligations,
    }


def _compute_tool_error(reason: str, *, stderr: str = "") -> dict[str, Any]:
    reason_text = str(reason or "compute_tool_execution_failed")
    return {
        "status": "error",
        "result": f"COMPUTE_ERROR: {reason_text}",
        "stdout": "",
        "stderr": str(stderr or ""),
        "execution_time": 0.0,
        "returncode": None,
        "rejection_reason": reason_text,
        "validation_summary": reason_text,
        "remaining_obligations": [reason_text],
    }


def _tool_context_content(result: dict[str, Any]) -> str:
    """Project the full diagnostic result to the minimal tool-message content."""

    status = str(result.get("status") or "error").strip().lower()
    if status == "success":
        return str(result.get("result") or result.get("stdout") or "").strip()
    reason = str(
        result.get("rejection_reason")
        or result.get("validation_summary")
        or result.get("result")
        or "compute_tool_failed"
    ).strip()
    return reason if reason.startswith("COMPUTE_ERROR:") else f"COMPUTE_ERROR: {reason}"


def _empty_response_reason(response: ModelResponse) -> str:
    """Classify an empty provider response without guessing its mathematics."""

    if response.tool_calls:
        return ""
    if str(response.content or "").strip():
        return ""
    usage = dict(response.usage or {})
    completion_tokens = int(usage.get("completion_tokens") or 0)
    finish_reason = str(response.finish_reason or "").lower()
    if finish_reason in {"length", "token_limit"}:
        return "empty_after_output_limit"
    if finish_reason == "stop" and completion_tokens == 0:
        return "provider_stop_with_zero_completion_tokens"
    if finish_reason == "stop":
        return "provider_stop_with_empty_content"
    return f"empty_content_finish_reason:{finish_reason or 'missing'}"


class ReasonerAgent:
    """Mathematical reasoner."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def reason(
        self,
        problem: str,
        solve_state: Dict[str, Any],
        *,
        deadline_at: float | None = None,
    ) -> tuple[ModelResponse, str, Dict[str, Any]]:
        start = time.perf_counter()
        messages = _message_sequence(solve_state.get("reasoning_messages"))
        is_initial_request = (
            int(solve_state.get("used_reasoning_rounds", 0) or 0) == 0
            and (not messages or _is_initial_conversation(messages))
        )
        if not messages:
            messages = build_initial_reasoning_messages(problem)
        elif not is_initial_request:
            messages = _activate_reasoner_system_prompt(messages)

        max_tokens = _reasoner_max_tokens(
            self.config,
            messages,
            is_initial_request=is_initial_request,
        )
        base_messages = [dict(message) for message in messages]
        tool_messages = [dict(message) for message in messages]
        tool_trace: list[dict[str, Any]] = []
        tool_feedback: list[dict[str, Any]] = []
        # A calculation is an obligation, not a conversational turn.  Keep a
        # cache across this Reasoner call and seed it from prior assistant/tool
        # pairs so retries or a later round cannot execute the same obligation
        # again merely because the model rephrased its request.
        compute_cache = _compute_result_cache(tool_messages, problem)
        tool_call_count = 0
        configured_tool_calls = min(
            5,
            max(
                0,
                int(self.config.max_compute_agent_calls_per_turn),
            ),
        )
        tools_enabled = not is_initial_request and configured_tool_calls > 0
        max_tool_calls = configured_tool_calls if tools_enabled else 0
        # The Reasoner makes the routing decision in the same request that
        # advances the proof. The host only exposes the native tool with
        # ``tool_choice=auto``; it does not create a separate routing turn.
        empty_response_retry_limit = min(
            2,
            max(0, int(getattr(self.config, "reasoner_empty_response_retries", 1))),
        )
        empty_response_retries = 0
        retrying_empty_response = False
        empty_response_streak = max(
            0,
            int(solve_state.get("reasoner_empty_response_streak", 0) or 0),
        )
        round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
        response = ModelResponse(content="", finish_reason="stop")
        last_text_output = ""
        # The host exposes the tool, but it never decides that a problem must
        # use it.  In particular, a keyword match in the original statement
        # must not turn an ordinary reasoning request into a forced call.
        for interaction in range(
            max_tool_calls + empty_response_retry_limit + 3
        ):
            if deadline_at and time.monotonic() >= float(deadline_at):
                raise ReasoningDeadlineReached()
            empty_retry_interaction = bool(retrying_empty_response)
            if retrying_empty_response:
                request_kind = "empty_response_retry"
                retrying_empty_response = False
            elif is_initial_request and interaction == 0:
                request_kind = "initial_reasoning"
            else:
                request_kind = "tool_followup" if interaction > 0 else "reasoning"
            emit_runtime_event(
                "reasoner_interaction_started",
                {
                    "stage": "reason",
                    "round": round_number,
                    "interaction": interaction + 1,
                    "request_kind": request_kind,
                    "tools_enabled": bool(tools_enabled and tool_call_count < max_tool_calls),
                    "tool_choice": "auto" if tools_enabled and tool_call_count < max_tool_calls else "none",
                    "tool_calls_used": tool_call_count,
                    "tool_call_limit": max_tool_calls,
                    "message_count": len(tool_messages),
                    "request_context": "full_conversation",
                },
            )
            # Keep the official conversation shape stable. In particular, do
            # not append a synthetic system message after assistant/tool
            # content; the active system prompt already contains continuation,
            # empty-response, and tool-routing instructions.
            request_messages = tool_messages
            request_kwargs = {
                "messages": request_messages,
                "temperature": float(self.config.reasoner_temperature),
                "max_tokens": max_tokens,
                # The first turn is a compact reading/modeling record. Enabling
                # hidden deliberation here makes Intern spend the whole budget
                # restating the instructions and often truncate before the
                # actual model. Full reasoning mode resumes from round two.
                "thinking_mode": (
                    False
                    if is_initial_request or empty_retry_interaction
                    else bool(self.config.reasoner_thinking_mode)
                ),
                "request_label": (
                    f"reasoner_round_{round_number}_interaction_{interaction + 1}"
                ),
            }
            if (
                tools_enabled
                and (interaction == 0 or empty_retry_interaction)
                and not is_initial_request
            ):
                request_kwargs["thinking_mode"] = bool(
                    getattr(self.config, "reasoner_tool_first_thinking_mode", False)
                )
            if tools_enabled and tool_call_count < max_tool_calls:
                request_kwargs["tools"] = [COMPUTE_AGENT_TOOL]
                request_kwargs["tool_choice"] = "auto"
            try:
                response = normalize_model_response(
                    self.client.chat(**request_kwargs)
                )
            except Exception as exc:
                emit_runtime_event(
                    "reasoner_interaction_failed",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "request_kind": request_kind,
                        "error_type": type(exc).__name__,
                        "error": str(exc),
                    },
                )
                raise
            # The first request is deliberately sent without ``tools``. If a
            # provider nevertheless echoes a tool call, do not execute it in
            # the modeling turn; the tool becomes available only from the
            # next Reasoner round.
            calls = [] if is_initial_request else list(response.tool_calls or [])
            recovered_from_content = False
            # Once the per-turn budget has been used, do not recover a second
            # pseudo-call from the assistant message that already produced it.
            # That old-message scan is only for a dropped call before the first
            # computation; otherwise it creates repeated tool messages and
            # makes the main conversation look as if the tool ran several times.
            if (
                not calls
                and tools_enabled
                and tool_call_count < max_tool_calls
            ):
                recovery_text = str(response.content or "")
                recovered_call = _pseudo_compute_tool_call(
                    recovery_text,
                    problem,
                    allow_finite_plan=True,
                )
                # If the provider returns an empty stop after the modeling
                # turn, recover only an explicit finite obligation already
                # stated by the model. This preserves the model's decision
                # while preventing a dropped request from losing the task.
                if recovered_call is None:
                    for previous in reversed(tool_messages):
                        if not isinstance(previous, dict) or previous.get("role") != "assistant":
                            continue
                        previous_text = str(previous.get("content") or "")
                        if not previous_text.strip() or previous_text == recovery_text:
                            continue
                        recovered_call = _pseudo_compute_tool_call(
                            previous_text,
                            problem,
                            allow_finite_plan=True,
                        )
                        if recovered_call is not None:
                            recovery_text = previous_text
                            break
                if recovered_call is not None:
                    calls = [recovered_call]
                    recovered_from_content = True
            emit_runtime_event(
                "reasoner_interaction_completed",
                {
                    "stage": "reason",
                    "round": round_number,
                    "interaction": interaction + 1,
                    "request_kind": request_kind,
                    "finish_reason": response.finish_reason,
                    "tool_call_count": len(calls),
                    "content_chars": len(str(response.content or "")),
                    "tool_call_recovered": recovered_from_content,
                    "usage": dict(response.usage or {}),
                    "empty_response_reason": _empty_response_reason(response),
                },
            )
            if not calls and not str(response.content or "").strip():
                if empty_response_retries < empty_response_retry_limit:
                    empty_response_retries += 1
                    retrying_empty_response = True
                    emit_runtime_event(
                        "reasoner_empty_response_retry",
                        {
                            "stage": "reason",
                            "round": round_number,
                            "interaction": interaction + 1,
                            "retry": empty_response_retries,
                            "retry_limit": empty_response_retry_limit,
                            "finish_reason": response.finish_reason,
                            "usage": dict(response.usage or {}),
                            "empty_response_reason": _empty_response_reason(response),
                        },
                    )
                    continue
                break
            if not calls:
                carry = inspect_generation(
                    str(response.content or ""),
                    finish_reason=response.finish_reason,
                )["clean_prefix"]
                if carry:
                    last_text_output = carry
                break

            # These protocol messages exist only inside this Reasoner request.
            # Normalize arguments before echoing the assistant tool message:
            # the provider rejects malformed JSON on the next request.
            normalized_calls: list[dict[str, Any]] = []
            normalized_arguments_by_id: dict[str, dict[str, str]] = {}
            parse_status_by_id: dict[str, bool] = {}
            raw_arguments_by_id: dict[str, Any] = {}
            for call in calls:
                function = call.get("function", {})
                name = str(function.get("name") or "") if isinstance(function, dict) else ""
                raw_arguments = (
                    function.get("arguments", "") if isinstance(function, dict) else ""
                )
                normalized_arguments, arguments_parse_ok, canonical_arguments = (
                    _normalize_tool_arguments(raw_arguments, fallback_problem=problem)
                )
                call_id = str(call.get("id") or f"tool_call_{len(normalized_calls) + 1}")
                canonical_call = {
                    "id": call_id,
                    "type": str(call.get("type") or "function"),
                    "function": {
                        "name": name,
                        "arguments": canonical_arguments,
                    },
                }
                normalized_calls.append(canonical_call)
                normalized_arguments_by_id[call_id] = normalized_arguments
                parse_status_by_id[call_id] = arguments_parse_ok
                raw_arguments_by_id[call_id] = raw_arguments
            calls = normalized_calls
            assistant_tool_content = _remove_pseudo_compute_call(
                str(response.content or "")
            ) if recovered_from_content else str(response.content or "")
            tool_messages.append(
                {
                    "role": "assistant",
                    "content": assistant_tool_content,
                    "tool_calls": calls,
                }
            )
            for call in calls:
                if deadline_at and time.monotonic() >= float(deadline_at):
                    raise ReasoningDeadlineReached()
                call_id = str(call.get("id") or f"tool_call_{tool_call_count + 1}")
                function = call.get("function", {})
                name = str(function.get("name") or "") if isinstance(function, dict) else ""
                raw_arguments = raw_arguments_by_id.get(call_id, "")
                arguments = normalized_arguments_by_id.get(call_id, {})
                arguments_parse_ok = parse_status_by_id.get(call_id, False)
                obligation_fingerprint = _compute_obligation_fingerprint(
                    problem,
                    arguments,
                )
                emit_runtime_event(
                    "reasoner_tool_call_requested",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "arguments": arguments,
                        "arguments_parse_ok": arguments_parse_ok,
                        "raw_arguments": (
                            raw_arguments if isinstance(raw_arguments, str) else ""
                        ),
                        "arguments_recovered": not arguments_parse_ok,
                        "obligation_fingerprint": obligation_fingerprint,
                    },
                )
                tool_started = time.perf_counter()
                emit_runtime_event(
                    "reasoner_tool_execution_started",
                    {
                        "stage": "compute",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "arguments": arguments,
                    },
                )
                try:
                    if name != "compute_agent":
                        result = _compute_tool_error(f"unknown_tool:{name}")
                    elif tool_call_count >= max_tool_calls and (
                        obligation_fingerprint not in compute_cache
                    ):
                        result = _compute_tool_error("per_turn_tool_call_limit_reached")
                    elif obligation_fingerprint in compute_cache:
                        result = dict(compute_cache[obligation_fingerprint])
                        result["reused"] = True
                        emit_runtime_event(
                            "reasoner_tool_result_reused",
                            {
                                "stage": "reason",
                                "round": round_number,
                                "interaction": interaction + 1,
                                "call_id": call_id,
                                "tool_name": name,
                                "obligation_fingerprint": obligation_fingerprint,
                                "prior_result_status": result.get("status"),
                            },
                        )
                    else:
                        tool_call_count += 1
                        result = _normalize_compute_tool_result(
                            ComputeAgentTool(
                                client=self.client,
                                config=self.config,
                                deadline_at=deadline_at,
                            ).execute(arguments)
                        )
                        result["obligation_fingerprint"] = obligation_fingerprint
                        compute_cache[obligation_fingerprint] = dict(result)
                except Exception as exc:
                    emit_runtime_event(
                        "reasoner_tool_execution_failed",
                        {
                            "stage": "compute",
                            "round": round_number,
                            "interaction": interaction + 1,
                            "call_id": call_id,
                            "tool_name": name,
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "elapsed_seconds": round(
                                time.perf_counter() - tool_started,
                                3,
                            ),
                        },
                    )
                    result = _compute_tool_error(
                        f"compute_tool_execution_exception:{type(exc).__name__}",
                        stderr=str(exc),
                    )
                emit_runtime_event(
                    "reasoner_tool_execution_completed",
                    {
                        "stage": "compute",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                    "tool_name": name,
                    "obligation_fingerprint": obligation_fingerprint,
                    "reused": bool(result.get("reused")),
                    "status": str(result.get("status") or ""),
                        "rejection_reason": str(result.get("rejection_reason") or ""),
                        "elapsed_seconds": round(time.perf_counter() - tool_started, 3),
                        "result": result,
                    },
                )
                feedback = _tool_context_content(result)
                tool_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": feedback,
                    }
                )
                emit_runtime_event(
                    "reasoner_tool_result_attached",
                    {
                        "stage": "reason",
                        "round": round_number,
                        "interaction": interaction + 1,
                        "call_id": call_id,
                        "tool_name": name,
                        "result_status": str(result.get("status") or ""),
                        "feedback_chars": len(feedback),
                    },
                )
                trace_item = {
                    "call_id": call_id,
                    "name": name,
                    "arguments": arguments,
                    "result": result,
                    "obligation_fingerprint": obligation_fingerprint,
                    "reused": bool(result.get("reused")),
                }
                tool_trace.append(trace_item)
                tool_feedback.append({"call_id": call_id, "result": result})

            if interaction >= max_tool_calls + 1:
                break
        provider_output = str(response.content or "")
        reasoner_output = provider_output.strip() or last_text_output
        # The core conversation has only the initial user message.  Older
        # recovery code may have appended a synthetic user instruction after
        # the tool limit; drop every later user message before persistence.
        conversation_before_final = []
        user_seen = False
        for message in tool_messages:
            if message.get("role") == "user":
                if user_seen:
                    continue
                user_seen = True
            conversation_before_final.append(dict(message))
        conversation_messages = [dict(message) for message in conversation_before_final]
        if reasoner_output.strip():
            conversation_messages.append(
                {"role": "assistant", "content": reasoner_output}
            )
        generation_report = inspect_generation(
            reasoner_output,
            finish_reason=response.finish_reason,
        )

        context_tokens = _estimate_message_tokens(conversation_messages)
        elapsed = time.perf_counter() - start
        return response, reasoner_output, {
            "truncated": response.was_truncated,
            "elapsed_seconds": round(elapsed, 3),
            "request_messages": base_messages,
            "reasoning_messages": conversation_messages,
            "conversation_messages": conversation_messages,
            "conversation_before_final": conversation_before_final,
            "raw_reasoning_output": reasoner_output,
            "clean_reasoning_output": generation_report["clean_prefix"],
            "generation_report": generation_report,
            "context_tokens": context_tokens,
            "request_max_tokens": max_tokens,
            "initial_reasoning_round": is_initial_request,
            "tool_call_count": tool_call_count,
            "unique_compute_obligations": len(
                {item.get("obligation_fingerprint") for item in tool_trace if item.get("obligation_fingerprint")}
            ),
            "reused_compute_calls": sum(
                1 for item in tool_trace if item.get("reused")
            ),
            "tool_trace": tool_trace,
            "tool_feedback": tool_feedback,
            "tools_enabled": tools_enabled,
            "response_empty": not bool(reasoner_output.strip()),
            "provider_response_empty": not bool(provider_output.strip()),
            "preserved_text_after_empty_response": bool(
                not provider_output.strip() and last_text_output
            ),
            "response_empty_reason": _empty_response_reason(response),
            # These are deliberately observations, never routing decisions.
            # A post-run evaluator may compare them with a human annotation of
            # whether the task really needed finite computation.
            "compute_tool_available": tools_enabled,
            "compute_tool_calls_requested": tool_call_count,
            "reasoner_empty_response_streak": (
                empty_response_streak + 1
                if not reasoner_output.strip()
                else 0
            ),
        }


def _estimate_message_tokens(messages: list[Dict[str, str]]) -> int:
    total = 0
    for message in messages:
        content = str(message.get("content") or "")
        non_ascii = sum(1 for char in content if ord(char) > 127)
        ascii_count = len(content) - non_ascii
        total += non_ascii + max(0, (ascii_count + 3) // 4) + 4
    return total


def _message_sequence(value: Any) -> list[Dict[str, Any]]:
    if not isinstance(value, list):
        return []
    messages: list[Dict[str, Any]] = []
    user_seen = False
    for item in value:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "")
        if role not in {"system", "user", "assistant", "tool"}:
            continue
        if role == "user":
            if user_seen or any(
                str(previous.get("role") or "") != "system"
                for previous in messages
            ):
                continue
            user_seen = True
        if role != "tool" and not content and not item.get("tool_calls"):
            continue
        message: dict[str, Any] = {"role": role, "content": content}
        if role == "assistant" and isinstance(item.get("tool_calls"), list):
            message["tool_calls"] = item["tool_calls"]
        if role == "tool" and item.get("tool_call_id"):
            message["tool_call_id"] = str(item["tool_call_id"])
        messages.append(message)
    return messages


def _is_initial_conversation(messages: list[Dict[str, Any]]) -> bool:
    return bool(
        len(messages) == 2
        and messages[0].get("role") == "system"
        and messages[1].get("role") == "user"
        and "<problem_input>" in str(messages[1].get("content") or "")
    )


def _activate_reasoner_system_prompt(
    messages: list[Dict[str, Any]],
) -> list[Dict[str, Any]]:
    """Switch from the first-turn prompt without adding a user message."""

    activated = [dict(message) for message in messages]
    for message in activated:
        if message.get("role") == "system":
            message["content"] = REASONER_SYSTEM_PROMPT
            return activated
    return [{"role": "system", "content": REASONER_SYSTEM_PROMPT}, *activated]


def _reasoner_max_tokens(
    config: Any,
    messages: list[Dict[str, str]],
    *,
    is_initial_request: bool = False,
) -> int:
    if is_initial_request:
        return max(512, int(config.reasoner_first_round_max_tokens))
    return max(512, int(config.reasoner_max_tokens))


__all__ = [
    "REASONER_SYSTEM_PROMPT",
]
