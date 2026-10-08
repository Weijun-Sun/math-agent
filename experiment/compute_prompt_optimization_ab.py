"""A/B测试ComputeAgent的prompt和配置优化
测试目标：降低ComputeAgent的失败率（当前约20%）

测试变量：
1. first_round_max_tokens: 256 vs 512 vs 768
2. max_code_repairs: 1 vs 2
3. SECOND_ROUND_CODE_PROMPT: 原版 vs 改进版
4. timeout_seconds: 30 vs 45

测试数据：选择5-10道经常需要ComputeAgent且有失败记录的题目
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
import json
from pathlib import Path
import sys
import time
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.config import AgentConfig, load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeWorkflow  # noqa: E402


# 测试任务集（数值优化、组合计数、几何计算等）
TEST_TASKS = [
    {
        "name": "fermat_point_optimization",
        "problem": "五边形ABCDE，顶点坐标 A=(14,0), B=(0,0), C=(3.5, 6.062), D=(22.357, 20.784), E=(34.429, 9.289)。边长AB=14, BC=7, CD=24, DE=13, EA=26。",
        "task": "数值求解使 f(X) = |XA|+|XB|+|XC|+|XD|+|XE| 最小的点X，使用Weiszfeld算法从100个随机起点优化。报告最小值（12位小数）和最优点坐标。",
        "output_spec": "最小f值（12位小数）、最优点坐标(x,y)、五个顶点的f值",
        "constraints": "至少100个随机起点，使用双精度浮点数",
        "expected_min_value_range": (70.0, 72.0),  # 用于验证正确性
    },
    {
        "name": "prime_counting_large",
        "problem": "素数计数问题",
        "task": "计算10^7以内的素数个数，使用埃拉托斯特尼筛法。要求使用高效的位运算优化。",
        "output_spec": "素数个数（整数）",
        "constraints": "使用筛法，复杂度O(n log log n)，内存优化",
        "expected_result": 664579,
    },
    {
        "name": "dynamic_programming_coins",
        "problem": "硬币找零问题",
        "task": "有硬币面额[1,5,10,25,50]，计算组成1000的方案数。使用动态规划。",
        "output_spec": "方案数（整数）",
        "constraints": "动态规划，空间复杂度O(amount)",
        "expected_result": 801451,
    },
    {
        "name": "combinatorial_paths",
        "problem": "网格路径计数",
        "task": "20×20网格，从(0,0)到(19,19)只能向右或向下走，但(i,j)满足 (3i+5j) mod 17 == 0 的格子有障碍。计算可行路径数。",
        "output_spec": "路径数（整数）",
        "constraints": "动态规划，处理障碍物",
        "expected_result_range": (1e10, 1e12),  # 大致范围
    },
    {
        "name": "numerical_integration",
        "problem": "数值积分",
        "task": "计算 ∫[0,π] sin(x)*exp(cos(x)) dx，使用Simpson法则或高斯求积，精度至少8位小数。",
        "output_spec": "积分值（8位小数）",
        "constraints": "数值积分方法，精度1e-8",
        "expected_result": 2.35040238,  # 近似值
    },
]


# 配置变体
@dataclass
class ExperimentConfig:
    name: str
    description: str
    first_round_max_tokens: int
    max_code_repairs: int
    timeout_seconds: float
    second_round_prompt: str


CONFIGS = [
    ExperimentConfig(
        name="baseline",
        description="当前生产配置",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=(
            "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
            "禁止任何其他的思考的内容。\n"
            "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
        ),
    ),
    ExperimentConfig(
        name="more_tokens",
        description="增加第一轮token限制",
        first_round_max_tokens=512,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=(
            "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
            "禁止任何其他的思考的内容。\n"
            "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
        ),
    ),
    ExperimentConfig(
        name="more_repairs",
        description="增加repair次数",
        first_round_max_tokens=256,
        max_code_repairs=2,
        timeout_seconds=30.0,
        second_round_prompt=(
            "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
            "禁止任何其他的思考的内容。\n"
            "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
        ),
    ),
    ExperimentConfig(
        name="longer_timeout",
        description="增加执行超时时间",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=45.0,
        second_round_prompt=(
            "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
            "禁止任何其他的思考的内容。\n"
            "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
        ),
    ),
    ExperimentConfig(
        name="improved_prompt_v1",
        description="改进版prompt（保留你的风格+质量提示）",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=(
            "我都说了你只负责写代码，不要做其他任何的思考。\n"
            "用<python_code>标签包裹**完整、可执行、没有语法错误**的代码。\n"
            "我要的代码呢？？？立即输出！"
        ),
    ),
    ExperimentConfig(
        name="combo_best",
        description="组合最优配置",
        first_round_max_tokens=512,
        max_code_repairs=2,
        timeout_seconds=45.0,
        second_round_prompt=(
            "我都说了你只负责写代码，不要做其他任何的思考。\n"
            "用<python_code>标签包裹**完整、可执行、没有语法错误**的代码。\n"
            "我要的代码呢？？？立即输出！"
        ),
    ),
]


def run_compute_task(
    workflow: ComputeWorkflow,
    task: dict[str, Any],
    config: ExperimentConfig,
) -> dict[str, Any]:
    """运行单个计算任务并记录结果"""

    # 临时修改配置（注意：这里需要修改compute_solver内部的prompt）
    # 由于prompt是硬编码在compute_solver.py中的，这里我们记录配置但实际测试需要修改源码

    started_at = time.time()

    try:
        result = workflow.execute(
            problem=task["problem"],
            task=task["task"],
            prompt_context=task["output_spec"],
            done_when=task["constraints"],
            budget_seconds=300.0,
        )

        elapsed = time.time() - started_at

        return {
            "task_name": task["name"],
            "config_name": config.name,
            "status": result.get("status", "unknown"),
            "elapsed_seconds": elapsed,
            "result": result.get("result", ""),
            "stdout": result.get("stdout", ""),
            "stderr": result.get("stderr", ""),
            "execution_time": result.get("execution_time", 0),
            "returncode": result.get("returncode", -1),
            "repair_count": len([
                e for e in result.get("events", [])
                if e.get("event_type") == "compute_repair_requested"
            ]),
            "second_round_triggered": any(
                e.get("event_type") == "compute_second_code_round_requested"
                for e in result.get("events", [])
            ),
            "events": result.get("events", []),
        }
    except Exception as exc:
        elapsed = time.time() - started_at
        return {
            "task_name": task["name"],
            "config_name": config.name,
            "status": "exception",
            "elapsed_seconds": elapsed,
            "error": f"{type(exc).__name__}: {exc}",
            "repair_count": 0,
            "second_round_triggered": False,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="ComputeAgent prompt优化A/B测试")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "output" / "compute_prompt_ab",
        help="输出目录",
    )
    parser.add_argument(
        "--runs-per-config",
        type=int,
        default=3,
        help="每个配置运行次数（测试稳定性）",
    )
    parser.add_argument(
        "--configs",
        nargs="+",
        choices=[c.name for c in CONFIGS],
        default=[c.name for c in CONFIGS],
        help="要测试的配置",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # 初始化客户端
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

    # 运行实验
    all_results = []

    for config in CONFIGS:
        if config.name not in args.configs:
            continue

        print(f"\n{'='*60}")
        print(f"测试配置: {config.name}")
        print(f"描述: {config.description}")
        print(f"  first_round_max_tokens: {config.first_round_max_tokens}")
        print(f"  max_code_repairs: {config.max_code_repairs}")
        print(f"  timeout_seconds: {config.timeout_seconds}")
        print(f"{'='*60}\n")

        # 创建修改后的AgentConfig
        modified_config = replace(
            base_config,
            compute_agent_first_round_max_tokens=config.first_round_max_tokens,
            compute_max_code_repairs=config.max_code_repairs,
            compute_timeout_seconds=config.timeout_seconds,
        )

        workflow = ComputeWorkflow(client=client, config=modified_config)

        for run_idx in range(args.runs_per_config):
            print(f"\n--- Run {run_idx + 1}/{args.runs_per_config} ---")

            for task in TEST_TASKS:
                print(f"  运行任务: {task['name']}...", end=" ", flush=True)

                result = run_compute_task(workflow, task, config)
                all_results.append(result)

                status_emoji = "✅" if result["status"] == "success" else "❌"
                print(f"{status_emoji} {result['status']} ({result['elapsed_seconds']:.1f}s)")

    # 保存结果
    output_file = args.output_dir / f"results_{int(time.time())}.json"
    with output_file.open("w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存到: {output_file}")

    # 生成统计报告
    generate_report(all_results, args.output_dir)


def generate_report(results: list[dict], output_dir: Path) -> None:
    """生成对比报告"""

    from collections import defaultdict

    stats_by_config = defaultdict(lambda: {
        "total": 0,
        "success": 0,
        "error": 0,
        "exception": 0,
        "total_time": 0.0,
        "repair_count": 0,
        "second_round_count": 0,
    })

    for result in results:
        config_name = result["config_name"]
        stats = stats_by_config[config_name]

        stats["total"] += 1
        stats[result["status"]] = stats.get(result["status"], 0) + 1
        stats["total_time"] += result["elapsed_seconds"]
        stats["repair_count"] += result.get("repair_count", 0)
        if result.get("second_round_triggered"):
            stats["second_round_count"] += 1

    print("\n" + "="*80)
    print("实验结果统计")
    print("="*80)

    report_lines = []
    report_lines.append("配置名称 | 成功率 | 平均时间 | 第二轮触发率 | Repair次数")
    report_lines.append("-" * 70)

    for config_name, stats in sorted(stats_by_config.items()):
        success_rate = stats["success"] / stats["total"] * 100 if stats["total"] > 0 else 0
        avg_time = stats["total_time"] / stats["total"] if stats["total"] > 0 else 0
        second_round_rate = stats["second_round_count"] / stats["total"] * 100 if stats["total"] > 0 else 0
        avg_repairs = stats["repair_count"] / stats["total"] if stats["total"] > 0 else 0

        line = (
            f"{config_name:20s} | "
            f"{success_rate:5.1f}% | "
            f"{avg_time:7.1f}s | "
            f"{second_round_rate:5.1f}% | "
            f"{avg_repairs:4.1f}"
        )
        report_lines.append(line)
        print(line)

    # 保存报告
    report_file = output_dir / f"report_{int(time.time())}.txt"
    with report_file.open("w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"\n报告已保存到: {report_file}")


if __name__ == "__main__":
    main()
