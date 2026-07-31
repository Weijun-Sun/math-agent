"""Run real Intern API checks for every Advanced Algebra native tool."""

from __future__ import annotations

import argparse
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


def _equals(expected: Any) -> ResultCheck:
    return lambda result: result == expected


CASES: tuple[dict[str, Any], ...] = (
    {
        "tool_name": "to_matrix",
        "problem": "将按行给出的二维数组 [[1, 2], [3, 4]] 转换成精确符号矩阵。",
        "expected": "Matrix([[1, 2], [3, 4]])",
        "check": _equals("Matrix([[1, 2], [3, 4]])"),
    },
    {
        "tool_name": "matrix_add",
        "problem": "计算矩阵 A=[[1,2],[3,4]] 与 B=[[5,6],[7,8]] 的和 A+B。",
        "expected": "Matrix([[6, 8], [10, 12]])",
        "check": _equals("Matrix([[6, 8], [10, 12]])"),
    },
    {
        "tool_name": "matrix_multiply",
        "problem": "计算有序矩阵乘积 AB，其中 A=[[1,2],[3,4]]，B=[[5,6],[7,8]]。",
        "expected": "Matrix([[19, 22], [43, 50]])",
        "check": _equals("Matrix([[19, 22], [43, 50]])"),
    },
    {
        "tool_name": "matrix_transpose",
        "problem": "求矩阵 [[1,2,3],[4,5,6]] 的转置矩阵。",
        "expected": "Matrix([[1, 4], [2, 5], [3, 6]])",
        "check": _equals("Matrix([[1, 4], [2, 5], [3, 6]])"),
    },
    {
        "tool_name": "matrix_power",
        "problem": "设 A=[[1,1],[0,1]]，精确计算整数矩阵幂 A^3。",
        "expected": "Matrix([[1, 3], [0, 1]])",
        "check": _equals("Matrix([[1, 3], [0, 1]])"),
    },
    {
        "tool_name": "trace",
        "problem": "求方阵 [[1,2],[3,4]] 的迹。",
        "expected": "5",
        "check": _equals("5"),
    },
    {
        "tool_name": "determinant",
        "problem": "精确计算方阵 [[1,2],[3,4]] 的行列式。",
        "expected": "-2",
        "check": _equals("-2"),
    },
    {
        "tool_name": "inverse_matrix",
        "problem": "求可逆矩阵 [[1,2],[3,5]] 的精确逆矩阵。",
        "expected": "Matrix([[-5, 2], [3, -1]])",
        "check": _equals("Matrix([[-5, 2], [3, -1]])"),
    },
    {
        "tool_name": "matrix_rank",
        "problem": "求矩阵 [[1,2],[2,4]] 的秩。",
        "expected": "1",
        "check": _equals("1"),
    },
    {
        "tool_name": "rref",
        "problem": "求矩阵 [[1,2,3],[2,4,6]] 的最简行阶梯形，并给出从 0 开始编号的主元列。",
        "expected": "rref: Matrix([[1, 2, 3], [0, 0, 0]]), pivots: (0,)",
        "check": _equals("rref: Matrix([[1, 2, 3], [0, 0, 0]]), pivots: (0,)"),
    },
    {
        "tool_name": "solve_linear_system_matrix",
        "problem": "求线性方程组 A x=b 的精确解，其中 A=[[1,1],[2,-1]]，b=[3,3]。",
        "expected": "Matrix([[2], [1]])",
        "check": _equals("Matrix([[2], [1]])"),
    },
    {
        "tool_name": "is_linearly_independent",
        "problem": "判断向量组 v1=[1,0]、v2=[0,1] 是否线性无关。",
        "expected": True,
        "check": _equals(True),
    },
    {
        "tool_name": "basis_and_dimension",
        "problem": "从向量组 [1,0]、[2,0]、[0,1] 中抽取其张成空间的一组基，并返回维数。",
        "expected": "basis: Matrix([[0], [1]]),Matrix([[1], [0]]), dimension: 2",
        "check": _equals("basis: Matrix([[0], [1]]),Matrix([[1], [0]]), dimension: 2"),
    },
    {
        "tool_name": "nullspace_basis",
        "problem": "求矩阵 A=[[1,2],[2,4]] 的零空间的一组基。",
        "expected": "Matrix([[-2], [1]])",
        "check": _equals("Matrix([[-2], [1]])"),
    },
    {
        "tool_name": "columnspace_basis",
        "problem": "求矩阵 [[1,2],[2,4]] 的列空间的一组基。",
        "expected": "Matrix([[1], [2]])",
        "check": _equals("Matrix([[1], [2]])"),
    },
    {
        "tool_name": "rowspace_basis",
        "problem": "求矩阵 [[1,2],[2,4]] 的行空间的一组基。",
        "expected": "Matrix([[1, 2]])",
        "check": _equals("Matrix([[1, 2]])"),
    },
    {
        "tool_name": "characteristic_polynomial",
        "problem": "以 t 为不定元，求矩阵 [[1,2],[3,4]] 的首一特征多项式 det(tI-A)。",
        "expected": "t**2 - 5*t - 2",
        "check": _equals("t**2 - 5*t - 2"),
    },
    {
        "tool_name": "eigenvalues",
        "problem": "求矩阵 [[2,1],[0,2]] 的全部特征值，并保留代数重数。",
        "expected": "2,2",
        "check": _equals("2,2"),
    },
    {
        "tool_name": "eigenvectors",
        "problem": "求矩阵 [[2,0],[0,3]] 按特征值分组的特征向量空间基。",
        "expected": "eigenspaces for 2 and 3",
        "check": lambda result: (
            isinstance(result, str)
            and "(2, 1," in result
            and "(3, 1," in result
            and "Matrix" in result
        ),
    },
    {
        "tool_name": "diagonalize_matrix",
        "problem": "对矩阵 A=[[2,0],[0,3]] 求 P 和 D，使 A=P D P^(-1)。",
        "expected": "P: Matrix([[1, 0], [0, 1]]), D: Matrix([[2, 0], [0, 3]])",
        "check": _equals("P: Matrix([[1, 0], [0, 1]]), D: Matrix([[2, 0], [0, 3]])"),
    },
    {
        "tool_name": "jordan_form",
        "problem": "求矩阵 A=[[2,1],[0,2]] 的 Jordan 标准形 J 及变换矩阵 P，使 A=P J P^(-1)。",
        "expected": "P: Matrix([[1, 0], [0, 1]]), J: Matrix([[2, 1], [0, 2]])",
        "check": _equals("P: Matrix([[1, 0], [0, 1]]), J: Matrix([[2, 1], [0, 2]])"),
    },
    {
        "tool_name": "solve_homogeneous_system",
        "problem": "求齐次线性方程组 A x=0 的解空间基，其中 A=[[1,2],[2,4]]。",
        "expected": "Matrix([[-2], [1]])",
        "check": _equals("Matrix([[-2], [1]])"),
    },
    {
        "tool_name": "rank_nullity",
        "problem": "对矩阵 [[1,2,3],[2,4,6]]，同时求其秩与零度，并核对秩-零度关系。",
        "expected": "rank: 1, nullity: 2",
        "check": _equals("rank: 1, nullity: 2"),
    },
    {
        "tool_name": "quadratic_form_definiteness",
        "problem": "判定实对称二次型矩阵 [[2,0],[0,-3]] 的正定性类型。",
        "expected": "indefinite",
        "check": _equals("indefinite"),
    },
    {
        "tool_name": "gram_schmidt",
        "problem": "对实向量 [1,1]、[1,0] 做 Gram-Schmidt 正交化，但不要单位化。",
        "expected": "Matrix([[1/2], [-1/2]]),Matrix([[1], [1]])",
        "check": _equals("Matrix([[1/2], [-1/2]]),Matrix([[1], [1]])"),
    },
    {
        "tool_name": "linear_algebra_inner_product",
        "problem": "计算实向量 a=[1,2,3] 与 b=[4,5,6] 的标准欧氏内积。",
        "expected": "32",
        "check": _equals("32"),
    },
    {
        "tool_name": "vector_norm",
        "problem": "求实向量 [3,4] 的标准欧氏范数。",
        "expected": "5",
        "check": _equals("5"),
    },
    {
        "tool_name": "projection",
        "problem": "将实向量 v=[1,2] 正交投影到由非零向量 u=[1,0] 张成的直线上。",
        "expected": "Matrix([[1], [0]])",
        "check": _equals("Matrix([[1], [0]])"),
    },
    {
        "tool_name": "rule_linear_algebra_symbolic",
        "problem": r"用确定性规则计算 $\begin{pmatrix}1&2\\3&4\end{pmatrix}$ 的行列式。",
        "expected": {"final_answer": "-2"},
        "check": lambda result: isinstance(result, dict) and result.get("final_answer") == "-2",
    },
)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", action="append", default=[], help="Run only this tool name; repeatable")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "advanced_algebra_llm_tools.jsonl",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    selected = set(args.tool)
    cases = [case for case in CASES if not selected or case["tool_name"] in selected]
    unknown = selected.difference(case["tool_name"] for case in CASES)
    if unknown:
        raise ValueError(f"Unknown tool names: {sorted(unknown)}")

    dispatcher = MathToolDispatcher(timeout=10)
    client = InternChatClient(timeout=90, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or client.model
    results: list[dict[str, Any]] = []

    for index, case in enumerate(cases, start=1):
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
                            "Use the one provided native function tool to answer the local "
                            "mathematical task. Extract all required arguments exactly from "
                            "the problem. Return one tool call and no prose."
                        ),
                    },
                    {"role": "user", "content": case["problem"]},
                ],
                tools=dispatcher.openai_tools_for_names([tool_name]),
                tool_choice="required",
                max_tokens=1024,
                temperature=0,
            )
            choice = response.choices[0]
            message = choice.message
            calls = list(message.tool_calls or [])
            record.update(
                {
                    "response_id": response.id,
                    "finish_reason": choice.finish_reason,
                    "response_content": message.content,
                    "reasoning_content": getattr(message, "reasoning_content", None),
                    "tool_call_count": len(calls),
                }
            )
            if len(calls) != 1:
                record["failure_stage"] = "tool_selection"
                raise RuntimeError(f"expected one tool call, received {len(calls)}")

            call = calls[0]
            record["returned_tool"] = call.function.name
            record["raw_arguments"] = call.function.arguments
            if call.function.name != tool_name:
                record["failure_stage"] = "tool_selection"
                raise RuntimeError(f"expected {tool_name}, received {call.function.name}")

            try:
                arguments = json.loads(call.function.arguments)
            except json.JSONDecodeError:
                record["failure_stage"] = "argument_parsing"
                raise
            record["arguments"] = arguments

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
                    "execution_status": execution.status,
                    "result": execution.result,
                }
            )
            if execution.status != "success":
                record["failure_stage"] = "tool_execution"
                record["execution_error"] = execution.message or execution.error
                record["passed"] = False
            elif not bool(case["check"](execution.result)):
                record["failure_stage"] = "result_mismatch"
                record["passed"] = False
            else:
                record["passed"] = True
        except Exception as exc:
            record.setdefault("failure_stage", "api_or_protocol")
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
        "failures_by_stage": {
            stage: sum(item.get("failure_stage") == stage for item in results)
            for stage in sorted(
                {str(item["failure_stage"]) for item in results if item.get("failure_stage")}
            )
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        for item in results:
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
        stream.write(json.dumps({"summary": summary}, ensure_ascii=False) + "\n")
    print(json.dumps({"summary": summary, "output": str(args.output)}, ensure_ascii=False), flush=True)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
