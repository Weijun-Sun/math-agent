"""Run real Intern API checks for every Abstract Algebra native tool."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


ResultCheck = Callable[[Any], bool]


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "gcd_lcm",
        "problem": "计算整数 -84、126 和 210 的最大公约数与最小公倍数。",
        "expected": {"gcd": 42, "lcm": 1260},
        "check": lambda result: result == {"gcd": 42, "lcm": 1260},
    },
    {
        "tool_name": "prime_factorization",
        "problem": "将整数 -7560 分解为素因数幂的乘积，并保留负号因子。",
        "expected": {"-1": 1, "2": 3, "3": 3, "5": 1, "7": 1},
        "check": lambda result: result == {"-1": 1, "2": 3, "3": 3, "5": 1, "7": 1},
    },
    {
        "tool_name": "modular_inverse",
        "problem": "求整数 37 在模 101 意义下的乘法逆元，并返回最小非负剩余。",
        "expected": 71,
        "check": lambda result: result == 71,
    },
    {
        "tool_name": "solve_linear_congruence",
        "problem": "求线性同余方程 14x ≡ 30 (mod 100) 在 0 到 99 中的全部不同解。",
        "expected": [45, 95],
        "check": lambda result: result == [45, 95],
    },
    {
        "tool_name": "rule_number_theory_arithmetic",
        "problem": "求同余方程组 x \\equiv 2 \\pmod{6}，x \\equiv 5 \\pmod{9} 的最小非负解。",
        "expected": "14",
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "14",
    },
    {
        "tool_name": "rule_finite_field_generator_count",
        "problem": "在有限域扩张 F_64/F_2 中，有多少个元素 α 能生成 F_64 作为 F_2 的扩域？",
        "expected": "54",
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "54",
    },
    {
        "tool_name": "rule_cyclic_group_generator_count",
        "problem": "循环群 C_36 有多少个生成元？",
        "expected": "12",
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "12",
    },
    {
        "tool_name": "rule_zn_unit_count",
        "problem": "环 Z/45Z 中有多少个可逆元？",
        "expected": "24",
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "24",
    },
)


def main() -> int:
    dispatcher = MathToolDispatcher(timeout=10)
    client = InternChatClient(timeout=90, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or client.model
    results = []

    for index, case in enumerate(CASES, start=1):
        tool_name = case["tool_name"]
        record: dict[str, Any] = {
            "case": index,
            "tool_name": tool_name,
            "problem": case["problem"],
            "expected": case["expected"],
        }
        try:
            response = client.chat(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Use the provided native function tool for the mathematical task. "
                            "Extract every required argument exactly from the user problem."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                ],
                tools=dispatcher.openai_tools_for_names([tool_name]),
                tool_choice="required",
                max_tokens=1024,
                temperature=0,
            )
            message = response.choices[0].message
            calls = list(message.tool_calls or [])
            if len(calls) != 1:
                record.update(
                    {
                        "finish_reason": response.choices[0].finish_reason,
                        "response_content": message.content,
                        "reasoning_content": getattr(message, "reasoning_content", None),
                    }
                )
                raise RuntimeError(f"expected one tool call, received {len(calls)}")
            call = calls[0]
            arguments = json.loads(call.function.arguments)
            execution = dispatcher.execute(
                {
                    "request_id": call.id,
                    "tool_name": call.function.name,
                    "arguments": arguments,
                },
                active_tools=[tool_name],
            )
            record.update(
                {
                    "returned_tool": call.function.name,
                    "arguments": arguments,
                    "execution_status": execution.status,
                    "result": execution.result,
                    "passed": (
                        call.function.name == tool_name
                        and execution.status == "success"
                        and bool(case["check"](execution.result))
                    ),
                }
            )
            if execution.status != "success":
                record["execution_error"] = execution.message or execution.error
        except Exception as exc:
            record.update(
                {
                    "passed": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
        results.append(record)
        print(json.dumps(record, ensure_ascii=False), flush=True)

    summary = {
        "model": model,
        "total": len(results),
        "passed": sum(bool(item.get("passed")) for item in results),
        "failed": sum(not bool(item.get("passed")) for item in results),
    }
    print(json.dumps({"summary": summary}, ensure_ascii=False), flush=True)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
