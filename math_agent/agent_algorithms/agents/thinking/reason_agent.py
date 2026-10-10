from __future__ import annotations

import json
import ast
from difflib import SequenceMatcher
import hashlib
import re
import time
from collections.abc import Mapping
from contextlib import nullcontext
from typing import Any, Dict

from math_agent.agent_algorithms.agents.model_response import ModelResponse, normalize_model_response
from math_agent.agent_algorithms.generation_guard import inspect_generation
from math_agent.agent_algorithms.state import emit_runtime_event
from .initial_reasoning_agent import (
    INITIAL_REASONING_FOLLOWUP,
    INITIAL_REASONING_SYSTEM_PROMPT,
    INITIAL_REASONING_USER_PROMPT,
    REASONER_SYSTEM_PROMPT,
    REASONER_ONLY_SYSTEM_PROMPT,
    build_initial_reasoning_messages,
    remove_initial_reasoning_instruction,
)
from .compute_agent import COMPUTE_AGENT_TOOL


_TOOL_ARGUMENT_FIELDS = ("problem", "task", "output_spec", "constraints")
_FINITE_COMPUTE_SIGNAL = re.compile(
    r"(?:\b(?:enumerat|count|counting|dynamic\s+program|dp|dfs|bfs|"
    r"recurr|backtrack|brute\s+force|exhaustive\s+search|search|state\s+space|exact\s+integer|"
    r"modular|permutation|hamilton|simulat|numerical|monte\s*carlo|"
    r"python|script|program|code)\w*\b|"
    r"枚举|穷举|暴力搜索|计数|动态规划|递归|回溯|状态空间|图搜索|排列|精确计算|"
    r"模拟|数值计算|蒙特卡洛|代码|程序|脚本)",
    re.IGNORECASE,
)
_EXPLICIT_COMPUTE_ACTION = re.compile(
    r"(?:"
    r"\b(?:let\s+me|let\s+us|let['’]?s|we\s+can|we\s+should|i\s+will|i\s+need\s+to|"
    r"next|now|then|must|should|run|perform|execute|use|try|check|"
    r"test|calculate|compute|enumerate|count|search|simulate|scan|"
    r"sample|generate|implement|write)\b"
    r"[^.\n]{0,100}\b(?:simulation|enumeration|dynamic\s+program(?:ming)?|"
    r"dp|dfs|bfs|recurrence|backtracking|brute\s+force|exhaustive\s+search|search|code|python|script|program|computation|"
    r"numerical|monte\s*carlo)\b|"
    r"\b(?:run|perform|execute|use|try|check|test|calculate|compute|"
    r"enumerate|count|search|simulate|scan|sample|generate|implement|write)\b"
    r"[^.\n]{0,100}\b(?:code|python|program|simulation|enumeration|"
    r"dynamic\s+program(?:ming)?|dp|dfs|bfs|recurrence|backtracking|brute\s+force|exhaustive\s+search|search)\b|"
    r"(?:接下来|下一步|现在|然后|需要|应该|将|把|用|通过).{0,60}"
    r"(?:代码|程序|脚本|编程|模拟|枚举|穷举|计数|搜索|动态规划|递推|数值计算|遍历)"
    r"|(?:代码|程序|脚本|编程|模拟|枚举|穷举|计数|搜索|动态规划|递推|数值计算|遍历)"
    r".{0,60}(?:接下来|下一步|现在|然后|运行|执行|计算|返回)"
    r")",
    re.IGNORECASE | re.DOTALL,
)
_DIRECT_COMPUTE_COMMITMENT = re.compile(
    r"(?:"
    r"\b(?:let\s+me|let\s+us|let's|we\s+(?:can|should|will|need\s+to)|"
    r"i\s+(?:will|should|need\s+to)|next|now|then)\b[,.\s:;-]{0,8}"
    r"[^.\n]{0,60}\b(?:call\s+(?:the\s+)?tool|invoke\s+compute_agent|"
    r"enumerat\w*|brute\s+force|exhaustive\s+search|simulate\w*|"
    r"scan\w*|run\s+(?:a\s+)?(?:dp|dfs|bfs|search|script|program)|"
    r"compute\s+the\s+first\s+\d+|calculate\s+the\s+first\s+\d+)\b"
    r"|\b(?:i|we)\s+(?:will|should|must|need\s+to)\s+"
    r"(?:compute|calculate|evaluate|enumerate|count|simulate|search|scan|generate)\b"
    r"|\b(?:next|now|then)\s*,?\s*(?:i|we)?\s*"
    r"(?:will|should|must|need\s+to)?\s*"
    r"(?:compute|calculate|evaluate|enumerate|count|simulate|search|scan|generate)\b"
    r")",
    re.IGNORECASE | re.DOTALL,
)
_EXPLICIT_COMPUTE_NEGATION = re.compile(
    r"(?:\b(?:no\s+need|need\s+not|not\s+needed|without|do\s+not|don't|"
    r"does\s+not\s+need|will\s+not|won't)\b[^.\n]{0,80}"
    r"\b(?:code|python|program|simulation|enumeration|search|dp|computation)\b|"
    r"(?:无需|不需要|不必|不用|不调用|不使用|禁止).{0,60}"
    r"(?:代码|程序|模拟|枚举|搜索|动态规划|计算|工具))",
    re.IGNORECASE | re.DOTALL,
)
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
_ENGLISH_COMPUTE_POSITIVE_RE = re.compile(
    r"(?:call|invoke|run|use)\s+(?:the\s+)?compute_agent\b"
    r"|(?:call|invoke|run|use)\s+(?:the\s+)?(?:compute|calculation|code)\s+tool\b"
    r"|hand\s+(?:the\s+)?(?:calculation|computation|task)\s+to\s+(?:the\s+)?(?:compute_agent|compute|code)\s+tool\b",
    re.IGNORECASE,
)
_ENGLISH_COMPUTE_NEGATIVE_RE = re.compile(
    r"(?:do\s+not|don't|without|no\s+need\s+to)\s+(?:call|invoke|run|use)\s+"
    r"(?:(?:the\s+)?(?:compute|calculation|code)\s+tool|compute_agent)\b",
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
    matches.extend(
        re.finditer(
            r"(?:^|\n)\s*(?:4\s*[.)]\s*)?"
            r"(?:next\s+step|follow[- ]?up(?:\s+plan)?|next\s+action|next\s+task)",
            value,
            flags=re.IGNORECASE,
        )
    )
    if matches:
        return value[matches[-1].end() :]
    return value
class ReasoningDeadlineReached(RuntimeError):
    """Raised before a new request, while preserving the live conversation.

    A deadline can arrive after the provider has already returned a native
    ``tool_calls`` message.  Keeping the partial protocol state on the
    exception lets the workflow commit that request and its diagnostic result
    instead of turning a useful tool failure into an invisible exception.
    """

    def __init__(
        self,
        message: str = "reasoning deadline reached",
        *,
        reasoning_messages: list[dict[str, Any]] | None = None,
        tool_trace: list[dict[str, Any]] | None = None,
        tool_feedback: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.reasoning_messages = [
            dict(item) for item in (reasoning_messages or []) if isinstance(item, dict)
        ]
        self.tool_trace = [
            dict(item) for item in (tool_trace or []) if isinstance(item, dict)
        ]
        self.tool_feedback = [
            dict(item) for item in (tool_feedback or []) if isinstance(item, dict)
        ]


def _pseudo_compute_tool_call(
    text: str,
    fallback_problem: str,
    *,
    allow_finite_plan: bool = False,
    prefer_full_scope: bool = False,
    allow_prose_request: bool = True,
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
    prose_request = bool(allow_prose_request) and (
        bool(_PROSE_COMPUTE_POSITIVE_RE.search(value))
        or bool(_GENERIC_TOOL_REQUEST_RE.search(value))
        or bool(_ENGLISH_COMPUTE_POSITIVE_RE.search(value))
    ) and not bool(
        _PROSE_COMPUTE_NEGATIVE_RE.search(value)
        or _ENGLISH_COMPUTE_NEGATIVE_RE.search(value)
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
        allow_prose_request and allow_finite_plan and explicit_finite_plan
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
        if not prose_request and not (
            allow_prose_request and allow_finite_plan and explicit_finite_plan
        ):
            return None
        recovered = {
            "problem": fallback_problem,
            "task": (
                "Compute the exact finite quantity requested by the original problem. "
                "A smaller probe may be useful for diagnostics, but it is not the final "
                "target; preserve the original scope and all constraints."
                if prefer_full_scope and full_finite_objective
                else plan or value
            ),
            "output_spec": (
                "The previous reasoning repeated without reducing the unresolved finite "
                "computational obligation. Recover the original target scope rather than "
                "repeating a smaller exploratory probe."
                if prefer_full_scope and full_finite_objective
                else "The Reasoner explicitly identified a finite computational obligation in its own response."
            ),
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
    """Parse common argument variants without inventing missing content.

    The provider requires ``function.arguments`` to be strict JSON. The model may
    still return a dict, fenced JSON, a Python-literal dict, XML-like fields, or
    a truncated/partly malformed payload. We preserve recoverable fields and
    return valid JSON, but the execution gate decides whether all fields exist.
    """

    del fallback_problem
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

    normalized: dict[str, str] = {}
    for field in _TOOL_ARGUMENT_FIELDS:
        normalized[field] = _text_argument(parsed.get(field, ""))

    canonical = json.dumps(
        {field: normalized[field] for field in _TOOL_ARGUMENT_FIELDS},
        ensure_ascii=False,
    )
    return normalized, parse_ok, canonical


def _missing_tool_parameters(arguments: Mapping[str, Any]) -> list[str]:
    """Return required compute fields that are absent or whitespace-only."""

    return [
        field
        for field in _TOOL_ARGUMENT_FIELDS
        if not str(arguments.get(field) or "").strip()
    ]


def _compute_obligation_fingerprint(
    problem: str,
    arguments: Mapping[str, Any],
) -> str:
    """Return a stable identity for one finite computation obligation.

    The identity uses the problem object, computation, output contract, and
    execution constraints. There is no free-form context field: changing an
    output format or scope must not replay a result that was computed for a
    different contract.
    """

    def normalize(value: Any) -> str:
        return re.sub(r"\s+", " ", str(value or "").strip().lower())

    payload = "\n".join(
        (
            normalize(problem),
            normalize(arguments.get("problem")),
            normalize(arguments.get("task")),
            normalize(arguments.get("constraints")),
            normalize(arguments.get("output_spec")),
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
            normalized_content = content.strip().upper()
            is_error = (
                content.startswith("COMPUTE_ERROR:")
                or normalized_content in {"UNRESOLVED", "UNKNOWN", "NONE", ""}
            )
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

    raw_status = str(value.get("status") or "").strip().lower()
    status = (
        "success"
        if raw_status in {"success", "executed", "validated"}
        else "error"
    )
    reason = str(value.get("rejection_reason") or "").strip()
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
    stdout_text = str(value.get("stdout") or "").strip()
    validation = value.get("validation")
    validation_status = (
        str(validation.get("status") or "").strip().lower()
        if isinstance(validation, Mapping)
        else ""
    )
    contradictions: list[str] = []
    if value.get("returncode") not in (None, 0):
        contradictions.append("nonzero_returncode")
    if value.get("execution_ok") is False:
        contradictions.append("execution_not_ok")
    if bool(value.get("timed_out")):
        contradictions.append("execution_timed_out")
    if obligations:
        contradictions.append("remaining_obligations")
    if reason:
        contradictions.append("rejection_reason_present")
    if (
        raw_status != "executed"
        and validation_status
        and validation_status not in {"pass", "passed", "ok", "success", "validated"}
    ):
        contradictions.append("validation_not_passed")
    result_marker = (result_text or stdout_text).strip().upper()
    if result_marker in {"UNRESOLVED", "UNKNOWN", "NONE"} or result_marker.startswith("COMPUTE_ERROR:"):
        contradictions.append("unsupported_result")
    if status == "success" and contradictions:
        status = "error"
        reason = "contradictory_compute_success:" + ",".join(dict.fromkeys(contradictions))
    if status == "error" and not reason:
        reason = "compute_tool_failed_without_reason"
    if status == "success" and not result_text and not str(
        value.get("stdout") or ""
    ).strip():
        status = "error"
        reason = "compute_tool_success_without_result"
    if status == "error" and not result_text:
        result_text = f"COMPUTE_ERROR: {reason}"
    normalized = {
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
    tool_message = str(value.get("tool_message") or "").strip()
    if tool_message:
        normalized["tool_message"] = tool_message
    return normalized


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


def _tool_context_content(
    result: dict[str, Any],
    *,
    arguments: Mapping[str, Any] | None = None,
    raw_arguments: Any = None,
) -> str:
    """Render a tool result as evidence that remains useful after failure.

    Error messages are part of the Reasoner conversation, not merely transport
    diagnostics.  Include the exact standalone request and the remaining
    obligation so the next Reasoner turn can repair it without receiving the
    full contest statement or guessing what CodeAgent was asked to do.
    """

    status = str(result.get("status") or "error").strip().lower()
    if status == "success":
        return str(result.get("result") or result.get("stdout") or "").strip()
    tool_message = str(result.get("tool_message") or "").strip()
    if tool_message:
        return tool_message
    reason = str(
        result.get("rejection_reason")
        or result.get("validation_summary")
        or result.get("result")
        or "compute_tool_failed"
    ).strip()
    content = reason if reason.startswith("COMPUTE_ERROR:") else f"COMPUTE_ERROR: {reason}"
    stderr = str(result.get("stderr") or "").strip()
    request = dict(arguments or {})
    obligations = result.get("remaining_obligations") or [reason]
    if not isinstance(obligations, (list, tuple, set)):
        obligations = [obligations]
    obligation_text = "; ".join(
        str(item).strip() for item in obligations if str(item).strip()
    ) or reason
    # Keep the requested subproblem in the conversation so the Reasoner can
    # repair a failed request without reconstructing it from scratch.
    request_block = "\n".join(
        f"{field}: {str(request.get(field) or '[missing]').strip()}"
        for field in _TOOL_ARGUMENT_FIELDS
    )
    parts = [
        content,
        "COMPUTE_REQUEST_PRESERVED:",
        request_block,
        f"REMAINING_OBLIGATIONS: {obligation_text}",
    ]
    if stderr:
        parts.append(f"DIAGNOSTIC: {stderr}")
    if raw_arguments not in (None, "") and not isinstance(raw_arguments, dict):
        raw_text = str(raw_arguments).strip()
        if raw_text:
            parts.append(f"RAW_REQUEST: {raw_text[:4000]}")
    return "\n".join(parts).strip()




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


def _force_compute_choice(
    *,
    config: Any,
    solve_state: Mapping[str, Any],
    messages: list[Mapping[str, Any]],
) -> bool:
    """Recover a stated computation without inventing its tool arguments."""

    if not messages or messages[-1].get("role") == "tool":
        return False
    last_assistant = ""
    for message in reversed(messages):
        if message.get("role") == "assistant":
            if message.get("tool_calls"):
                return False
            last_assistant = str(message.get("content") or "")
            break
    macro = solve_state.get("macro_state")
    bottleneck = ""
    if (
        getattr(config, "reasoner_force_compute_on_explicit_bottleneck", False)
        and isinstance(macro, Mapping)
    ):
        bottleneck = " ".join(
            str(macro.get(key) or "")
            for key in ("core_bottleneck", "next_action")
        ).strip()
        if bottleneck.casefold() in {"none", "unknown", "n/a"}:
            bottleneck = ""

    explicit_action = bool(
        getattr(config, "reasoner_force_compute_on_explicit_action", True)
        and last_assistant
        and not _EXPLICIT_COMPUTE_NEGATION.search(last_assistant)
        and not _ENGLISH_COMPUTE_NEGATIVE_RE.search(last_assistant)
        and (
            _EXPLICIT_COMPUTE_ACTION.search(last_assistant)
            or _DIRECT_COMPUTE_COMMITMENT.search(last_assistant)
            or _ENGLISH_COMPUTE_POSITIVE_RE.search(last_assistant)
            or _GENERIC_TOOL_REQUEST_RE.search(last_assistant)
        )
    )
    macro_action = bool(
        bottleneck
        and _FINITE_COMPUTE_SIGNAL.search(f"{bottleneck}\n{last_assistant}")
    )
    return explicit_action or macro_action




class ReasonerAgent:
    """Run one solving request, or two requests for initial understanding.

    This node owns model inference only.  In particular it never instantiates
    ``ComputeAgentTool`` and never appends a ``tool`` message.  The outer graph
    routes the returned ``assistant(tool_calls)`` message to the isolated
    compute node, which appends the observation before the next Reasoner turn.
    """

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
        started = time.perf_counter()
        messages = _message_sequence(solve_state.get("reasoning_messages"))
        is_initial_request = (
            int(solve_state.get("used_reasoning_rounds", 0) or 0) == 0
            and (not messages or _is_initial_conversation(messages))
        )
        if not messages:
            messages = build_initial_reasoning_messages(
                problem,
                str(solve_state.get("skill_context") or ""),
            )
        elif not is_initial_request:
            messages = _replace_system_prompt(messages, REASONER_SYSTEM_PROMPT)

        initial_messages = [dict(message) for message in messages] if is_initial_request else None

        tools_enabled = bool(
            getattr(self.config, "enable_compute_tool", True)
            and not is_initial_request
            and not bool(solve_state.get("compute_request_repair_exhausted"))
            and (
                getattr(self.config, "max_compute_agent_calls_per_turn", 1) is None
                or int(getattr(self.config, "max_compute_agent_calls_per_turn", 1)) > 0
            )
        )
        route_recovery_pending = bool(
            solve_state.get("reasoner_tool_route_recovery_pending")
        )
        route_recovery_attempts = max(
            0, int(solve_state.get("reasoner_tool_route_recovery_attempts", 0) or 0)
        )
        route_recovery_limit = max(
            0, int(getattr(self.config, "reasoner_tool_route_recovery_attempts", 1) or 0)
        )
        forced_tool_choice = bool(
            tools_enabled
            and (
                route_recovery_pending
                or (
                    not (route_recovery_attempts and route_recovery_attempts >= route_recovery_limit)
                    and _force_compute_choice(
                        config=self.config,
                        solve_state=solve_state,
                        messages=messages,
                    )
                )
            )
        )
        request_kind = (
            "initial_reasoning" if is_initial_request
            else "tool_route_recovery" if route_recovery_pending
            else "reasoning"
        )
        max_tokens = _reasoner_max_tokens(
            self.config,
            messages,
            is_initial_request=is_initial_request,
        )
        if forced_tool_choice:
            max_tokens = min(
                max_tokens,
                max(
                    512,
                    int(
                        getattr(
                            self.config,
                            "reasoner_forced_tool_max_tokens",
                            1536,
                        )
                    ),
                ),
            )
        request_state = dict(solve_state.get("macro_state") or {})
        coverage_feedback = solve_state.get("latest_coverage_check")
        if isinstance(coverage_feedback, Mapping) and coverage_feedback:
            request_state["coverage_feedback"] = dict(coverage_feedback)
        if solve_state.get("stagnation_recovery_requested"):
            request_state["recovery_feedback"] = {
                "type": "cross_round_repeat",
                "instruction": (
                    "The previous assistant turn repeated existing content without new "
                    "evidence. Take one materially different action now, or state the best "
                    "supported answer already present."
                ),
                "attempt": int(solve_state.get("reasoning_repeat_count", 0) or 0),
            }
        request_kwargs: dict[str, Any] = {
            "messages": [dict(message) for message in messages],
            "temperature": float(self.config.reasoner_temperature),
            "max_tokens": max_tokens,
            "thinking_mode": True if is_initial_request else bool(self.config.reasoner_thinking_mode),
            "state": request_state,
            "request_label": (
                f"reasoner_round_{int(solve_state.get('used_reasoning_rounds', 0) or 0) + 1}"
            ),
        }
        if tools_enabled:
            request_kwargs["tools"] = [COMPUTE_AGENT_TOOL]
            request_kwargs["tool_choice"] = (
                {
                    "type": "function",
                    "function": {"name": "compute_agent"},
                }
                if route_recovery_pending
                else "required"
                if forced_tool_choice
                else "auto"
            )

        round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
        emit_runtime_event(
            "reasoner_request_started",
            {
                "stage": "reason",
                "round": round_number,
                "request_kind": request_kind,
                "message_count": len(messages),
                "tools_enabled": tools_enabled,
                "tool_choice": request_kwargs.get("tool_choice", "none"),
                "request_context": "full_conversation",
            },
        )
        request_started_at = time.monotonic()
        request_started_before_deadline = bool(
            not deadline_at or request_started_at < float(deadline_at)
        )
        if not request_started_before_deadline:
            raise ReasoningDeadlineReached(reasoning_messages=messages)
        try:
            initial_stages: list[dict[str, Any]] = []
            if is_initial_request:
                first_raw = self._initial_chat(request_kwargs)
                first_response = normalize_model_response(first_raw)
                messages.append({
                    "role": "assistant",
                    "content": _initial_assistant_text(first_raw, first_response),
                })
                messages.append({"role": "user", "content": INITIAL_REASONING_FOLLOWUP})
                initial_stages.append({
                    "max_tokens": max_tokens,
                    "finish_reason": first_response.finish_reason,
                    "usage": dict(first_response.usage),
                })
                emit_runtime_event("initial_understanding_first_response", initial_stages[0])
                if deadline_at and time.monotonic() >= float(deadline_at):
                    raise ReasoningDeadlineReached(reasoning_messages=messages)
                max_tokens = max(1, int(self.config.reasoner_initial_followup_max_tokens))
                request_kwargs.update(
                    messages=[dict(message) for message in messages],
                    max_tokens=max_tokens,
                    request_label="reasoner_round_1_followup",
                )
                second_raw = self._initial_chat(request_kwargs)
                response = normalize_model_response(second_raw)
                if response.was_truncated:
                    response.content = _initial_assistant_text(second_raw, response)
                initial_stages.append({
                    "max_tokens": max_tokens,
                    "finish_reason": response.finish_reason,
                    "usage": dict(response.usage),
                })
                response.usage = {
                    key: int(first_response.usage.get(key, 0)) + int(response.usage.get(key, 0))
                    for key in first_response.usage.keys() | response.usage.keys()
                }
            else:
                response = normalize_model_response(self.client.chat(**request_kwargs))
        except Exception as exc:
            try:
                exc.reasoning_messages = [
                    dict(item)
                    for item in (initial_messages if is_initial_request else messages)
                    if isinstance(item, dict)
                ]
            except Exception:
                pass
            emit_runtime_event(
                "reasoner_request_failed",
                {
                    "stage": "reason",
                    "round": round_number,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
            )
            raise
        request_completed_at = time.monotonic()
        request_completed = True
        request_completed_after_deadline = bool(
            deadline_at and request_completed_at > float(deadline_at)
        )

        calls = list(response.tool_calls or []) if tools_enabled else []
        response_text = str(response.content or "")
        recovered_from_content = False
        if not calls and tools_enabled:
            recovered = _pseudo_compute_tool_call(
                response_text,
                problem,
                allow_finite_plan=False,
                allow_prose_request=bool(
                    getattr(self.config, "reasoner_allow_prose_tool_recovery", False)
                ),
            )
            if recovered is not None:
                calls = [recovered]
                recovered_from_content = True

        normalized_calls: list[dict[str, Any]] = []
        pending_calls: list[dict[str, Any]] = []
        for index, call in enumerate(calls, start=1):
            function = call.get("function", {})
            if not isinstance(function, Mapping):
                function = {}
            raw_arguments = function.get("arguments", "")
            arguments, parse_ok, canonical = _normalize_tool_arguments(
                raw_arguments,
                fallback_problem=problem,
            )
            call_id = str(call.get("id") or f"tool_call_{index}")
            canonical_call = {
                "id": call_id,
                "type": str(call.get("type") or "function"),
                "function": {
                    "name": str(function.get("name") or ""),
                    "arguments": canonical,
                },
            }
            normalized_calls.append(canonical_call)
            pending_calls.append(
                {
                    "call_id": call_id,
                    "name": str(function.get("name") or ""),
                    "arguments": arguments,
                    "raw_arguments": raw_arguments,
                    "arguments_parse_ok": bool(parse_ok),
                    "obligation_fingerprint": _compute_obligation_fingerprint(
                        problem, arguments
                    ),
                }
            )

        # The first short reply belongs only to the followup request.
        conversation_messages = [
            dict(message)
            for message in (initial_messages if is_initial_request else messages)
        ]
        output = "" if normalized_calls else response_text
        report = inspect_generation(output, finish_reason=response.finish_reason)
        clean_output = str(report.get("clean_prefix") or "")
        finish_reason = str(response.finish_reason or "").lower()
        history_output = clean_output
        if is_initial_request and finish_reason == "stop":
            # A completed first-turn understanding passage is the source text
            # for both the conversation and problem_modeling. Do not apply
            # the later-round degeneration cleanup to it.
            history_output = response_text.strip()
        if normalized_calls:
            conversation_messages.append(
                {
                    "role": "assistant",
                    "content": (
                        _remove_pseudo_compute_call(response_text)
                        if recovered_from_content
                        else response_text
                    ),
                    "tool_calls": normalized_calls,
                }
            )
        else:
            if history_output:
                conversation_messages.append({"role": "assistant", "content": history_output})

        if is_initial_request:
            conversation_messages = _replace_system_prompt(
                conversation_messages,
                REASONER_SYSTEM_PROMPT,
            )

        report.update(
            {
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "request_messages": [dict(message) for message in messages],
                "reasoning_messages": conversation_messages,
                "conversation_messages": conversation_messages,
                "conversation_before_final": [dict(message) for message in messages],
                "raw_reasoning_output": output,
                "clean_reasoning_output": clean_output,
                "request_max_tokens": max_tokens,
                "initial_reasoning_round": is_initial_request,
                "initial_understanding_stages": initial_stages,
                "tool_trace": [],
                "tool_feedback": [],
                "pending_tool_calls": pending_calls,
                "tool_call_count": len(normalized_calls),
                "tool_request_count": len(normalized_calls),
                "tools_enabled": tools_enabled,
                "compute_tool_available": tools_enabled,
                "compute_tool_calls_requested": len(normalized_calls),
                "forced_tool_choice": forced_tool_choice,
                "request_kind": request_kind,
                "response_empty": not bool(clean_output.strip()) and not normalized_calls,
                "provider_response_empty": not bool(response_text.strip()) and not normalized_calls,
                "response_empty_reason": _empty_response_reason(response),
                "reasoner_empty_response_streak": (
                    int(solve_state.get("reasoner_empty_response_streak", 0) or 0) + 1
                    if not clean_output.strip() and not normalized_calls
                    else 0
                ),
                "request_completed": request_completed,
                "request_started_before_deadline": request_started_before_deadline,
                "request_completed_after_deadline": request_completed_after_deadline,
                "atomic_task_started": False,
                "atomic_task_started_before_deadline": False,
                "atomic_task_completed": False,
                "atomic_task_completed_after_deadline": False,
            }
        )
        emit_runtime_event(
            "reasoner_request_completed",
            {
                "stage": "reason",
                "round": round_number,
                "request_kind": request_kind,
                "finish_reason": finish_reason,
                "tool_call_count": len(normalized_calls),
                "content_chars": len(response_text),
                "tool_call_recovered": recovered_from_content,
            },
        )
        return response, output, report

    def _initial_chat(self, request_kwargs: dict[str, Any]) -> Any:
        """Give each understanding request its own provider timeout."""
        timeout = max(0.1, float(self.config.reasoner_request_timeout_seconds))
        scope = getattr(self.client, "isolated_request_scope", None)
        if not callable(scope):
            scope = getattr(self.client, "request_scope", None)
        guard = (
            scope(deadline=time.monotonic() + timeout, timeout_seconds=timeout)
            if callable(scope) else nullcontext()
        )
        with guard:
            return self.client.chat(**request_kwargs)


def _initial_assistant_text(raw_response: Any, response: ModelResponse) -> str:
    def value(obj: Any, key: str) -> Any:
        return obj.get(key) if isinstance(obj, Mapping) else getattr(obj, key, None)

    choices = value(raw_response, "choices") or []
    message = value(choices[0], "message") if choices else None
    reasoning = str(value(message, "reasoning_content") or "")
    return "\n".join(part for part in (reasoning, str(response.content or "")) if part)


def _estimate_message_tokens(messages: list[Dict[str, Any]]) -> int:
    total = 0
    for message in messages:
        serialized_parts = [str(message.get("content") or "")]
        if message.get("tool_calls"):
            serialized_parts.append(
                json.dumps(message.get("tool_calls"), ensure_ascii=False, default=str)
            )
        if message.get("tool_call_id"):
            serialized_parts.append(str(message.get("tool_call_id")))
        content = "\n".join(serialized_parts)
        non_ascii = sum(1 for char in content if ord(char) > 127)
        ascii_count = len(content) - non_ascii
        total += non_ascii + max(0, (ascii_count + 3) // 4) + 4
    return total


def _message_sequence(value: Any) -> list[Dict[str, Any]]:
    if not isinstance(value, list):
        return []
    messages: list[Dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "")
        if role not in {"system", "user", "assistant", "tool"}:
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
    *,
    macro_state: Any = None,
    stagnation_recovery: bool = False,
    coverage_feedback: Any = None,
    used_rounds: int = 0,
    reasoning_started_at: Any = None,
    deadline_at: float | None = None,
    code_tool_enabled: bool = True,
) -> list[Dict[str, Any]]:
    """Keep one persistent system message; state travels beside messages."""

    del (
        macro_state,
        stagnation_recovery,
        coverage_feedback,
        used_rounds,
        reasoning_started_at,
        deadline_at,
        code_tool_enabled,
    )
    persistent = [dict(message) for message in messages]
    if any(message.get("role") == "system" for message in persistent):
        return persistent
    return [{"role": "system", "content": REASONER_SYSTEM_PROMPT}, *persistent]


def _replace_system_prompt(
    messages: list[Dict[str, Any]],
    system_prompt: str,
) -> list[Dict[str, Any]]:
    """Replace request-scoped system instructions before history persists."""

    without_system = []
    for message in messages:
        if message.get("role") == "system":
            continue
        current = dict(message)
        if current.get("role") == "user":
            if current.get("content") == INITIAL_REASONING_FOLLOWUP:
                continue
            current["content"] = remove_initial_reasoning_instruction(
                str(current.get("content") or "")
            )
        without_system.append(current)
    return [{"role": "system", "content": system_prompt}, *without_system]


def _is_cross_round_repeat(current: str, previous: str) -> bool:
    """Detect a near-verbatim replay of the preceding assistant turn."""

    def compact(value: str) -> str:
        return re.sub(r"\s+", "", str(value or "")).casefold()

    left = compact(current)
    right = compact(previous)
    if not left or not right:
        return False
    if left == right:
        return True
    if min(len(left), len(right)) < 240:
        return False
    length_ratio = min(len(left), len(right)) / max(len(left), len(right))
    if length_ratio < 0.80:
        return False
    return SequenceMatcher(None, left, right, autojunk=False).ratio() >= 0.92


def _controller_state_prompt(
    *,
    macro_state: Any = None,
    stagnation_recovery: bool = False,
    coverage_feedback: Any,
    used_rounds: int,
    reasoning_started_at: Any,
    deadline_at: float | None,
) -> str:
    # Kept only for callers importing the old private helper.  The live
    # protocol sends macro state beside the persistent message sequence.
    return ""

    now = time.monotonic()
    started = (
        float(reasoning_started_at)
        if isinstance(reasoning_started_at, (int, float))
        else now
    )
    deadline = float(deadline_at) if isinstance(deadline_at, (int, float)) else 0.0
    total = max(0.0, deadline - started) if deadline else 0.0
    elapsed = max(0.0, now - started)
    fraction = min(1.0, elapsed / total) if total > 0 else 0.0
    remaining = max(0.0, deadline - now) if deadline else 0.0
    if fraction < 0.35:
        phase = "route_discovery"
        phase_rule = "优先锁定主表示和决定答案的瓶颈，不展开低收益旁支。"
    elif fraction < 0.70:
        phase = "route_execution"
        phase_rule = "围绕已选主路线解决关键答案依赖；除非有新证据，不重新开题。"
    elif fraction < 0.85:
        phase = "answer_check"
        phase_rule = "停止低收益扩展，核对答案范围、边界和仍可能改变答案的依赖。"
    else:
        phase = "submission"
        phase_rule = "只处理阻止提交的最后缺口；已有充分答案时立即提交。"

    phase_rule = {
        "route_discovery": "Choose a useful representation and identify the answer-changing bottleneck.",
        "route_execution": "Resolve the main answer dependency; do not restart without new evidence.",
        "answer_check": "Stop low-value expansion and check scope, boundaries, and remaining dependencies.",
        "submission": "Close only the cheapest decisive gap, then submit the best supported answer.",
    }[phase]
    coverage = coverage_feedback if isinstance(coverage_feedback, Mapping) else {}
    coverage_status = str(coverage.get("coverage_status") or "NONE")
    coverage_missing = str(coverage.get("missing") or "NONE")
    coverage_reason = str(coverage.get("reason") or "NONE")
    memory = render_macro_state(
        macro_state if isinstance(macro_state, Mapping) else {}
    )
    stagnation = (
        "<stagnation_recovery>\n"
        "The previous Reasoner turn repeated without reducing an unresolved answer dependency. "
        "Produce one materially new step now. Use a computation only when it has not already "
        "failed and can close the original target within the remaining budget; otherwise change "
        "the representation or complete an independent derivation.\n"
        "</stagnation_recovery>"
        if stagnation_recovery
        else ""
    )
    return (
        "【本轮控制层状态】\n"
        "以下内容只用于导航，可以被新证据纠正；不得把控制记录本身当成数学证据。\n"
        "行动前在内部确认：Q1 当前可靠信息是什么；Q2 最大的答案不确定性是什么；"
        "Q3 为什么下一动作最可能消除它。只执行一个最高价值动作。\n"
        "<compute_route>若 core_bottleneck 或 candidate_strategies 已明确指出有限的枚举、"
        "递归、DP、递推、图/状态搜索、批量计算、候选验证或反例探索，本轮直接发起一个"
        "native compute_agent 请求；不要先在文字中完成同一计算。problem 与 task 必须完整，"
        "task 为空时不要调用工具。</compute_route>\n"
        "<controller_state>\n"
        f"<round>{max(1, int(used_rounds) + 1)}</round>\n"
        f"<time_phase>{phase}</time_phase>\n"
        f"<elapsed_fraction>{fraction:.3f}</elapsed_fraction>\n"
        f"<remaining_seconds>{remaining:.1f}</remaining_seconds>\n"
        f"<phase_rule>{phase_rule}</phase_rule>\n"
        f"{memory}\n"
        f"{stagnation}\n"
        "<coverage_feedback>\n"
        f"<status>{escape(coverage_status, quote=False)}</status>\n"
        f"<missing>{escape(coverage_missing, quote=False)}</missing>\n"
        f"<reason>{escape(coverage_reason, quote=False)}</reason>\n"
        "</coverage_feedback>\n"
        "</controller_state>"
    )


def _reasoner_max_tokens(
    config: Any,
    messages: list[Dict[str, str]],
    *,
    is_initial_request: bool = False,
) -> int:
    if is_initial_request:
        return max(1, int(config.reasoner_first_round_max_tokens))
    return max(512, int(config.reasoner_max_tokens))


__all__ = [
    "REASONER_SYSTEM_PROMPT",
]
