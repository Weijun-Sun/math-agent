"""自动迭代优化ComputeAgent配置
通过多轮实验自动寻找最优配置

策略：
1. 第一轮：测试baseline和几个关键变体
2. 分析结果，找出最优方向
3. 第二轮：基于第一轮结果，测试改进版本
4. 继续迭代，直到收敛或达到目标

目标：
- 成功率 > 90%
- 第一轮直接成功率 > 50%
- 平均时间 < 40秒
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from dataclasses import dataclass, replace
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import compute_solver  # noqa: E402


# 真实复杂问题
REAL_PROBLEM = {
    "id": "disk_chord_monte_carlo",
    "problem": (
        "Disk divided into 4 quadrants by perpendicular diameters (x- and y-axes). "
        "A random chord = two points chosen uniformly on the perimeter conditioned on lying in different quadrants. "
        "Analytical claims: (i) P(random chord intersects a given diameter) = 2/3; "
        "(ii) P(two independent random chords intersect inside disk) = 17/36; "
        "(iii) For 2 diameters + m random chords, expected number of regions E[R] = 1 + (2+m) + E[I] "
        "where E[I] = 1 + 2m(2/3) + C(m,2)*(17/36)."
    ),
    "task": (
        "Run Monte Carlo with N=400000 trials to estimate (i) and (ii). "
        "For m=3 and m=5 random chords plus the 2 diameters, generate random arrangements, "
        "count the actual number of regions (using a planar subdivision / Euler characteristic method), "
        "and compare against the formula 1 + (2+m) + E[I]. "
        "Report estimates with standard errors and the formula predictions."
    ),
    "output_spec": (
        "Estimated P(intersects diameter) with SE, estimated P(two chords intersect) with SE, "
        "exact values 2/3 and 17/36. For m=3 and m=5: simulated mean region count with SE vs formula prediction."
    ),
    "constraints": (
        "N >= 400000 for probability estimates. Use fixed seed. "
        "For region counting with m=3 and m=5 use at least 2000 trials each. "
        "Implement region counting robustly via arrangement face enumeration."
    ),
}


@dataclass
class Config:
    name: str
    first_round_tokens: int
    max_repairs: int
    timeout: float
    prompt: str
    generation: int  # 第几代


# Prompt模板（保留你的风格）
def make_prompt(variant: str) -> str:
    """生成prompt变体"""

    if variant == "baseline":
        return (
            "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
            "禁止任何其他的思考的内容。\n"
            "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
        )

    elif variant == "quality":
        return (
            "我都说了你只负责写代码，不要做其他任何的思考。\n"
            "用<python_code>标签包裹**完整、可执行、没有语法错误**的代码。\n"
            "我要的代码呢？？？立即输出！"
        )

    elif variant == "ultra_direct":
        return (
            "立即输出代码！用<python_code>包裹！\n"
            "禁止分析！只要完整可执行代码！\n"
            "我要的代码呢？？？"
        )

    elif variant == "structured":
        return (
            "我要的代码呢？？？\n"
            "用<python_code>包裹完整代码。\n"
            "要求：1)可执行 2)无语法错误 3)实现所有功能\n"
            "立即输出！"
        )

    elif variant == "minimal":
        return "立即输出完整代码！用<python_code>包裹！我要的代码呢？？？"

    else:
        return variant  # 自定义prompt


def run_test(client: InternChatClient, base_config: Any, config: Config) -> dict:
    """运行单次测试"""

    # Monkey patch
    compute_solver.SECOND_ROUND_CODE_PROMPT = config.prompt

    modified_config = replace(
        base_config,
        compute_agent_first_round_max_tokens=config.first_round_tokens,
        compute_max_code_repairs=config.max_repairs,
        compute_timeout_seconds=config.timeout,
    )

    solver = compute_solver.PersistentComputeSolver(client=client, config=modified_config)

    start = time.time()

    try:
        result = solver.solve(
            problem=REAL_PROBLEM["problem"],
            task=REAL_PROBLEM["task"],
            prompt_context=REAL_PROBLEM["output_spec"],
            done_when=REAL_PROBLEM["constraints"],
            budget_seconds=300.0,
        )

        elapsed = time.time() - start
        events = result.get("events", [])

        # 分析
        second_round = any(e.get("event_type") == "compute_second_code_round_requested" for e in events)
        repairs = sum(1 for e in events if e.get("event_type") == "compute_repair_requested")

        first_round_info = None
        for e in events:
            if e.get("event_type") == "compute_second_code_round_requested":
                first_round_info = {
                    "chars": e.get("response_chars", 0),
                    "finish_reason": e.get("finish_reason", ""),
                }
                break

        return {
            "config_name": config.name,
            "success": result.get("status") == "success",
            "elapsed": elapsed,
            "second_round": second_round,
            "repairs": repairs,
            "first_round_info": first_round_info,
            "status": result.get("status"),
            "has_output": bool(result.get("stdout", "")),
        }

    except Exception as exc:
        return {
            "config_name": config.name,
            "success": False,
            "elapsed": time.time() - start,
            "error": str(exc)[:200],
            "second_round": False,
            "repairs": 0,
        }


def evaluate_config(results: list[dict]) -> dict:
    """评估配置性能"""
    if not results:
        return {"score": 0}

    success_rate = sum(1 for r in results if r["success"]) / len(results)
    first_round_rate = sum(1 for r in results if r["success"] and not r.get("second_round", True)) / len(results)
    avg_time = sum(r["elapsed"] for r in results) / len(results)
    avg_repairs = sum(r.get("repairs", 0) for r in results) / len(results)

    # 评分公式
    score = (
        success_rate * 100 +  # 成功率权重最高
        first_round_rate * 50 +  # 第一轮成功加分
        max(0, (60 - avg_time)) +  # 时间快加分
        max(0, (2 - avg_repairs)) * 10  # repair少加分
    )

    return {
        "score": score,
        "success_rate": success_rate,
        "first_round_rate": first_round_rate,
        "avg_time": avg_time,
        "avg_repairs": avg_repairs,
    }


def main():
    print("="*80)
    print("ComputeAgent自动迭代优化实验")
    print("="*80)
    print()

    # 初始化
    base_config = load_agent_config()
    configure_request_controller(
        max_concurrency=base_config.intern_max_concurrency,
        breaker_threshold=base_config.intern_rate_limit_breaker,
        base_delay=base_config.intern_rate_limit_base_delay,
    )

    client = InternChatClient(
        api_key=base_config.intern_api_key,
        base_url=base_config.intern_base_url,
        model=base_config.intern_model,
        timeout=base_config.api_timeout_seconds,
        max_retries=base_config.intern_max_retries,
    )

    output_dir = PROJECT_ROOT / "output" / "auto_optimize"
    output_dir.mkdir(parents=True, exist_ok=True)

    all_results = []
    best_config = None
    best_score = 0

    # 第一代：基础测试
    print("\n" + "="*80)
    print("第1代：基础配置测试")
    print("="*80)

    gen1_configs = [
        Config("baseline_256", 256, 1, 30, make_prompt("baseline"), 1),
        Config("baseline_512", 512, 1, 30, make_prompt("baseline"), 1),
        Config("quality_256", 256, 1, 30, make_prompt("quality"), 1),
        Config("quality_512", 512, 1, 30, make_prompt("quality"), 1),
    ]

    gen1_results = {}
    for config in gen1_configs:
        print(f"\n测试: {config.name}")
        print(f"  tokens={config.first_round_tokens}, repairs={config.max_repairs}")

        result = run_test(client, base_config, config)
        all_results.append({**result, "generation": 1})
        gen1_results[config.name] = result

        status = "✅" if result["success"] else "❌"
        print(f"  {status} {result['elapsed']:.1f}s, 第二轮={'是' if result.get('second_round') else '否'}")

        time.sleep(2)

    # 分析第一代
    print("\n" + "-"*80)
    print("第1代结果分析")
    print("-"*80)

    for name, result in gen1_results.items():
        metrics = evaluate_config([result])
        print(f"{name:20s} 分数={metrics['score']:.1f} 成功={'✅' if result['success'] else '❌'}")

        if metrics["score"] > best_score:
            best_score = metrics["score"]
            best_config = name

    print(f"\n🏆 第1代最优: {best_config} (分数={best_score:.1f})")

    # 第二代：基于第一代结果优化
    print("\n" + "="*80)
    print("第2代：优化配置")
    print("="*80)

    # 分析第一代的最优方向
    best_result = gen1_results[best_config]

    # 决策：是否需要更多token、更多repairs
    need_more_tokens = best_result.get("second_round", False)
    need_more_repairs = best_result.get("repairs", 0) > 0

    print(f"\n分析结果:")
    print(f"  需要更多token? {'是' if need_more_tokens else '否'}")
    print(f"  需要更多repairs? {'是' if need_more_repairs else '否'}")

    # 生成第二代配置
    gen2_configs = []

    if "quality" in best_config:
        best_prompt = "quality"
    else:
        best_prompt = "baseline"

    if need_more_tokens:
        gen2_configs.append(Config("gen2_768_tokens", 768, 1, 30, make_prompt(best_prompt), 2))
        gen2_configs.append(Config("gen2_1024_tokens", 1024, 1, 30, make_prompt(best_prompt), 2))

    if need_more_repairs:
        tokens = 512 if "512" in best_config else 256
        gen2_configs.append(Config("gen2_2repairs", tokens, 2, 30, make_prompt(best_prompt), 2))
        gen2_configs.append(Config("gen2_3repairs", tokens, 3, 30, make_prompt(best_prompt), 2))

    # 尝试新prompt变体
    tokens = 512 if "512" in best_config else 256
    gen2_configs.append(Config("gen2_ultra_direct", tokens, 1, 30, make_prompt("ultra_direct"), 2))
    gen2_configs.append(Config("gen2_structured", tokens, 1, 30, make_prompt("structured"), 2))
    gen2_configs.append(Config("gen2_minimal", tokens, 1, 30, make_prompt("minimal"), 2))

    # 组合配置
    gen2_configs.append(Config("gen2_combo", 512, 2, 45, make_prompt(best_prompt), 2))

    gen2_results = {}
    for config in gen2_configs:
        print(f"\n测试: {config.name}")
        print(f"  tokens={config.first_round_tokens}, repairs={config.max_repairs}")

        result = run_test(client, base_config, config)
        all_results.append({**result, "generation": 2})
        gen2_results[config.name] = result

        status = "✅" if result["success"] else "❌"
        print(f"  {status} {result['elapsed']:.1f}s, 第二轮={'是' if result.get('second_round') else '否'}")

        time.sleep(2)

    # 分析第二代
    print("\n" + "-"*80)
    print("第2代结果分析")
    print("-"*80)

    for name, result in gen2_results.items():
        metrics = evaluate_config([result])
        print(f"{name:25s} 分数={metrics['score']:.1f} 成功={'✅' if result['success'] else '❌'}")

        if metrics["score"] > best_score:
            best_score = metrics["score"]
            best_config = name

    print(f"\n🏆 第2代最优: {best_config} (分数={best_score:.1f})")

    # 保存结果
    timestamp = int(time.time())
    result_file = output_dir / f"auto_optimize_{timestamp}.json"

    with result_file.open("w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "problem": REAL_PROBLEM,
            "all_results": all_results,
            "best_config": best_config,
            "best_score": best_score,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存: {result_file}")

    # 最终报告
    print("\n" + "="*80)
    print("最终推荐配置")
    print("="*80)

    all_configs = {**gen1_results, **gen2_results}
    best_final = all_configs[best_config]

    print(f"\n🏆 最优配置: {best_config}")
    print(f"   成功: {'✅' if best_final['success'] else '❌'}")
    print(f"   耗时: {best_final['elapsed']:.1f}秒")
    print(f"   第二轮: {'是' if best_final.get('second_round') else '否'}")
    print(f"   Repairs: {best_final.get('repairs', 0)}次")
    print()

    # 生成配置建议
    print("建议修改 config.py:")
    for config in gen1_configs + gen2_configs:
        if config.name == best_config:
            print(f"  compute_agent_first_round_max_tokens: {config.first_round_tokens}")
            print(f"  compute_max_code_repairs: {config.max_repairs}")
            print(f"  compute_timeout_seconds: {config.timeout}")
            print()
            print("建议修改 compute_solver.py:")
            print(f'  SECOND_ROUND_CODE_PROMPT = """')
            print(f"  {config.prompt}")
            print(f'  """')
            break


if __name__ == "__main__":
    main()
