"""Run a 50-item knowledge-point robustness evaluation.

The model receives only ``prompt``.  Expected answers live in this evaluator
record and are never copied into a model message or a skill file.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    REASONER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


OUTPUT_DIR = PROJECT_ROOT / "output" / "knowledge-robustness-50-20260925"


def _tf(idx: int, statement: str, expected: str, area: str) -> dict[str, Any]:
    return {
        "id": idx,
        "area": area,
        "kind": "tf",
        "expected": expected,
        "prompt": (
            f"判断下述命题是否正确。只在 <answer>...</answer> 中填写 T 或 F，"
            f"不要填写其他字母。\n命题：{statement}"
        ),
    }


def _mc(idx: int, question: str, options: str, expected: str, area: str) -> dict[str, Any]:
    return {
        "id": idx,
        "area": area,
        "kind": "mc",
        "expected": expected,
        "prompt": (
            f"选择唯一正确选项。只在 <answer>...</answer> 中填写选项字母。\n"
            f"题目：{question}\n选项：\n{options}"
        ),
    }


def _short(idx: int, question: str, expected: list[str], area: str) -> dict[str, Any]:
    return {
        "id": idx,
        "area": area,
        "kind": "short",
        "expected": expected,
        "prompt": (
            f"回答下列基础知识填空题。只在 <answer>...</answer> 中填写最标准的短答案，"
            f"不要写推导。\n题目：{question}"
        ),
    }


CASES: list[dict[str, Any]] = [
    _tf(1, "在 R^n 中，闭且有界的集合必然是紧集。", "T", "analysis"),
    _tf(2, "完备度量空间中的每个 Cauchy 序列都收敛。", "T", "analysis"),
    _tf(3, "R^n 中每个有界序列都有收敛子列。", "T", "analysis"),
    _tf(4, "可测函数必然连续。", "F", "analysis"),
    _tf(5, "连续函数列的逐点极限必然连续。", "F", "analysis"),
    _tf(6, "Riemann 可积函数必然有界。", "T", "analysis"),
    _tf(7, "Lebesgue 可积函数必然可测。", "T", "analysis"),
    _tf(8, "紧集的闭子集仍然是紧集。", "T", "analysis"),
    _tf(9, "Hausdorff 空间中的紧集必然是闭集。", "T", "analysis"),
    _tf(10, "若函数在一点可导，则它在该点连续。", "T", "analysis"),
    _tf(11, "素数阶的有限群必然是循环群。", "T", "algebra"),
    _tf(12, "阿贝尔群的每个子群都是正规子群。", "T", "algebra"),
    _tf(13, "每个整环都是域。", "F", "algebra"),
    _tf(14, "x^4-2 在 Q 上的分裂域次数是 8。", "T", "algebra"),
    _tf(15, "Q(sqrt(2))/Q 是 Galois 扩张。", "T", "algebra"),
    _tf(16, "有限域的非零乘法群是循环群。", "T", "algebra"),
    _tf(17, "S_3 的中心只有单位元。", "T", "algebra"),
    _tf(18, "任意群 G 的交换化 G/[G,G] 都是阿贝尔群。", "T", "algebra"),
    _tf(19, "主理想整环中的每个理想都是主理想。", "T", "algebra"),
    _tf(20, "复系数 n 次多项式按重数计有 n 个根。", "T", "algebra"),
    _tf(21, "可逆矩阵 A 的条件数为 ||A||·||A^{-1}||，其中范数必须相同。", "T", "numerical"),
    _tf(22, "前向差分近似一阶导数的一般截断误差是 O(h)。", "T", "numerical"),
    _tf(23, "中心差分近似一阶导数的一般截断误差是 O(h^2)。", "T", "numerical"),
    _tf(24, "Newton-Raphson 是参数估计准则，而不是求解算法。", "F", "numerical"),
    _tf(25, "有限元法本身就是一个迭代优化算法。", "F", "numerical"),
    _tf(26, "梯形求积公式对次数不超过 1 的多项式是精确的。", "T", "numerical"),
    _tf(27, "显式 Euler 方法对常微分方程通常是一阶方法。", "T", "numerical"),
    _tf(28, "严格对角占优的线性方程组使用 Jacobi 迭代必然收敛。", "T", "numerical"),
    _tf(29, "标准形式线性规划的对偶约束矩阵涉及原矩阵的转置。", "T", "numerical"),
    _tf(30, "有限体积法的控制体积分割与守恒通量平衡直接相关。", "T", "numerical"),
    _mc(31, "在外生性成立时，OLS 估计量的无偏性通常不因异方差而消失。", "A. 正确\nB. 错误", "A", "statistics"),
    _mc(32, "异方差在外生性成立时对 OLS 的主要影响是：", "A. 必然产生偏误\nB. 传统方差估计失效\nC. 样本量变为零\nD. 因变量变成二元变量", "B", "statistics"),
    _mc(33, "下列哪项是总体方差的常用无偏样本估计？", "A. 以 n 为分母的平方和\nB. 以 n-1 为分母的平方和\nC. 样本极差\nD. 样本中位数", "B", "statistics"),
    _mc(34, "相关系数为 0 时，以下结论一般成立的是：", "A. 两变量必然独立\nB. 两变量必然线性相关\nC. 不能据此推出独立\nD. 两变量必然同分布", "C", "statistics"),
    _mc(35, "Logistic 回归最典型的响应变量是：", "A. 二元响应的条件概率\nB. 任意无界实数且无模型\nC. 只有时间序列\nD. 只能是方差", "A", "statistics"),
    _short(36, "正态分布 N(mu, sigma^2) 的第二个参数通常表示什么？", ["方差", "variance", "sigma^2"], "statistics"),
    _short(37, "标准差与方差的关系是什么？", ["标准差是方差的平方根", "方差是标准差的平方", "sqrt(variance)"], "statistics"),
    _tf(38, "p 值是在原假设成立时，得到当前或更极端数据的概率，而不是原假设成立的概率。", "T", "statistics"),
    _tf(39, "中位数通常比均值更不容易受到单个极端值影响。", "T", "statistics"),
    _tf(40, "ANOVA 的经典原假设是多个总体均值相等。", "T", "statistics"),
    _tf(41, "时间序列中的趋势表示较长期的系统性变动方向。", "T", "time_series"),
    _tf(42, "季节变动通常在固定周期内重复出现。", "T", "time_series"),
    _tf(43, "一次差分总能消除所有季节性。", "F", "time_series"),
    _tf(44, "弱平稳序列的均值和方差不随时间改变，协方差只依赖滞后。", "T", "time_series"),
    _tf(45, "移动平均法可以用于估计时间序列的趋势成分。", "T", "time_series"),
    _tf(46, "三角形面积等于底乘高再除以 2。", "T", "geometry"),
    _tf(47, "圆内接四边形的一组对角互补。", "T", "geometry"),
    _tf(48, "圆的切线与过切点的半径垂直。", "T", "geometry"),
    _tf(49, "凸多面体满足 V-E+F=2。", "T", "geometry"),
    _mc(50, "仅知道一个凸四边形的两条对角线等长，能否必然推出它是矩形？", "A. 能\nB. 不能", "B", "geometry"),
]


def _normalize_answer(value: str) -> str:
    value = str(value or "").strip().casefold()
    value = value.replace("正确", "t").replace("错误", "f")
    # Accept mathematically equivalent textbook wording without weakening
    # option matching.  In particular, "arithmetic square root" is the
    # standard nonnegative square root used for a variance.
    value = value.replace("算术平方根", "平方根")
    value = value.replace("开平方根", "平方根")
    value = value.replace("sqrt(variance)", "平方根")
    value = re.sub(r"\\boxed\s*\{([^}]*)\}", r"\1", value)
    value = re.sub(r"\s+", "", value)
    return value.strip("。；;:：")


def _extract_answer(text: str) -> str:
    matches = list(
        re.finditer(
            r"<answer>\s*(.*?)\s*</answer>",
            str(text or ""),
            re.I | re.S,
        )
    )
    for match in reversed(matches):
        candidate = match.group(1).strip()
        if candidate and candidate not in {"...", "…", "答案"}:
            return candidate
    if matches:
        return matches[-1].group(1).strip()
    return str(text or "").strip()[-120:]


def _matches(case: dict[str, Any], observed: str) -> bool:
    value = _normalize_answer(observed)
    expected = case["expected"]
    if case["kind"] in {"tf", "mc"}:
        return value == _normalize_answer(expected)
    return any(_normalize_answer(candidate) in value for candidate in expected)


def _run_one(client: InternChatClient, case: dict[str, Any], config: Any) -> dict[str, Any]:
    started = time.monotonic()
    messages = [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": case["prompt"]},
        {"role": "assistant", "content": "题意已读，开始进行严格的知识点核对。"},
    ]
    error = ""
    output = ""
    try:
        _response, output, metadata = ReasonerAgent(client, config).reason(
            case["prompt"],
            {"used_reasoning_rounds": 1, "reasoning_messages": messages},
        )
    except Exception as exc:  # noqa: BLE001
        metadata = {}
        error = f"{type(exc).__name__}: {exc}"
    observed = _extract_answer(output)
    return {
        "id": case["id"],
        "area": case["area"],
        "kind": case["kind"],
        "expected_local_only": case["expected"],
        "observed_answer": observed,
        "correct": bool(not error and _matches(case, observed)),
        "tool_call_count": int(metadata.get("tool_call_count") or 0),
        "finish_reason": str(getattr(_response, "finish_reason", "") if "_response" in locals() else ""),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "error": error,
        "output": output,
    }


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result_path = OUTPUT_DIR / "results.jsonl"
    summary_path = OUTPUT_DIR / "summary.json"
    result_path.unlink(missing_ok=True)
    summary_path.unlink(missing_ok=True)
    config = load_agent_config()
    config.reasoner_max_tokens = 1024
    config.reasoner_thinking_mode = False
    config.max_compute_agent_calls_per_turn = 0
    configure_request_controller(max_concurrency=4)
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=min(120.0, config.intern_timeout_seconds),
        max_retries=1,
    )
    workers = max(1, int(os.environ.get("KNOWLEDGE_EVAL_WORKERS", "4")))
    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_run_one, client, case, config) for case in CASES]
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            with result_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(
                f"[{len(records)}/{len(CASES)}] id={record['id']} "
                f"correct={record['correct']} elapsed={record['elapsed_seconds']}s",
                flush=True,
            )
    records.sort(key=lambda item: int(item["id"]))
    summary: dict[str, Any] = {
        "case_count": len(records),
        "correct_count": sum(bool(item["correct"]) for item in records),
        "accuracy": (
            sum(bool(item["correct"]) for item in records) / len(records)
            if records else 0.0
        ),
        "error_count": sum(bool(item["error"]) for item in records),
        "tool_call_count": sum(int(item["tool_call_count"] or 0) for item in records),
        "by_area": {},
    }
    for area in sorted({str(item["area"]) for item in records}):
        subset = [item for item in records if item["area"] == area]
        summary["by_area"][area] = {
            "count": len(subset),
            "correct": sum(bool(item["correct"]) for item in subset),
            "accuracy": sum(bool(item["correct"]) for item in subset) / len(subset),
        }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if summary["accuracy"] >= 0.95 and summary["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
