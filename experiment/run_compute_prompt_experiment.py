"""ComputeAgent配置优化实验
直接可运行的A/B测试脚本，通过monkey patch修改prompt

运行方式：
python experiment/run_compute_prompt_experiment.py

输出：
- 每个配置的成功率、平均时间、repair触发率
- 详细的JSON日志
- 对比报告
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from typing import Any
from dataclasses import dataclass
from collections import defaultdict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import compute_solver  # noqa: E402


# 测试用的计算任务（从简单到复杂）
TEST_TASKS = [
    {
        "id": "prime_count_small",
        "problem": "计算1000以内的素数个数",
        "task": "使用埃拉托斯特尼筛法计算1000以内有多少个素数。输出格式：print('RESULT =', count)",
        "output_spec": "素数个数",
        "constraints": "使用筛法，输出RESULT = 数字",
        "expected": 168,
    },
    {
        "id": "fibonacci_large",
        "problem": "计算斐波那契数列第50项模1000000007",
        "task": "计算斐波那契数列F(50) mod 1000000007。使用矩阵快速幂或迭代方法。输出格式：print('RESULT =', result)",
        "output_spec": "F(50) mod 1000000007",
        "constraints": "高效算法，输出RESULT = 数字",
        "expected": 586268941,
    },
    {
        "id": "coin_change",
        "problem": "硬币找零动态规划",
        "task": "有硬币[1,5,10,25]，计算组成100的方案数。动态规划。输出格式：print('RESULT =', ways)",
        "output_spec": "方案数",
        "constraints": "动态规划，输出RESULT = 数字",
        "expected": 242,
    },
    {
        "id": "grid_paths",
        "problem": "网格路径计数",
        "task": "10x10网格从(0,0)到(9,9)只能向右或向下，格子(i,j)满足(2*i+3*j)%7==0时有障碍。计算路径数。输出格式：print('RESULT =', paths)",
        "output_spec": "路径数",
        "constraints": "动态规划处理障碍，输出RESULT = 数字",
        "expected_range": (1000, 100000),
    },
    {
        "id": "numerical_sum",
        "problem": "数值求和",
        "task": "计算 sum(sqrt(i) for i in range(1, 1001))，四舍五入到整数。输出格式：print('RESULT =', int(round(total)))",
        "output_spec": "求和结果的整数部分",
        "constraints": "数值计算，输出RESULT = 数字",
        "expected": 21097,
    },
]


@dataclass
class TestConfig:
    """测试配置"""
    name: str
    description: str
    first_round_max_tokens: int
    max_code_repairs: int
    timeout_seconds: float
    second_round_prompt: str


# 配置变体（保留你的风格）
PROMPT_BASELINE = (
    "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
    "禁止任何其他的思考的内容。\n"
    "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
)

PROMPT_IMPROVED = (
    "我都说了你只负责写代码，不要做其他任何的思考。\n"
    "用<python_code>标签包裹**完整、可执行、没有语法错误**的代码。\n"
    "我要的代码呢？？？立即输出！"
)

PROMPT_ULTRA_AGGRESSIVE = (
    "立即输出代码！用<python_code>包裹！\n"
    "禁止任何文字！只要完整可执行的代码！\n"
    "我要的代码呢？？？现在就输出！！！"
)

CONFIGS = [
    TestConfig(
        name="baseline",
        description="当前生产配置",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="more_tokens",
        description="增加第一轮token到512",
        first_round_max_tokens=512,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="more_repairs",
        description="增加repair到2次",
        first_round_max_tokens=256,
        max_code_repairs=2,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="improved_prompt",
        description="改进prompt（保留风格+质量提示）",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_IMPROVED,
    ),
    TestConfig(
        name="combo_tokens_repairs",
        description="512 token + 2 repairs",
        first_round_max_tokens=512,
        max_code_repairs=2,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="combo_best",
        description="512 token + 2 repairs + 改进prompt",
        first_round_max_tokens=512,
        max_code_repairs=2,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_IMPROVED,
    ),
    TestConfig(
        name="ultra_aggressive",
        description="超aggressive prompt测试",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_ULTRA_AGGRESSIVE,
    ),
]


def monkey_patch_prompt(new_prompt: str) -> None:
    """临时替换SECOND_ROUND_CODE_PROMPT"""
    compute_solver.SECOND_ROUND_CODE_PROMPT = new_prompt


def run_single_test(
    client: InternChatClient,
    base_config: Any,
    task: dict,
    test_config: TestConfig,
) -> dict[str, Any]:
    """运行单个测试"""

    # Monkey patch prompt
    monkey_patch_prompt(test_config.second_round_prompt)

    # 创建修改后的config
    from dataclasses import replace
    modified_config = replace(
        base_config,
        compute_agent_first_round_max_tokens=test_config.first_round_max_tokens,
        compute_max_code_repairs=test_config.max_code_repairs,
        compute_timeout_seconds=test_config.timeout_seconds,
    )

    # 创建solver
    solver = compute_solver.PersistentComputeSolver(
        client=client,
        config=modified_config,
    )

    start_time = time.time()

    try:
        result = solver.solve(
            problem=task["problem"],
            task=task["task"],
            prompt_context=task["output_spec"],
            done_when=task["constraints"],
            budget_seconds=180.0,
        )

        elapsed = time.time() - start_time

        # 提取RESULT
        import re
        result_match = re.search(r'RESULT\s*=\s*(\d+)', result.get("stdout", ""))
        computed_result = int(result_match.group(1)) if result_match else None

        # 检查正确性
        is_correct = False
        if "expected" in task and computed_result is not None:
            is_correct = computed_result == task["expected"]
        elif "expected_range" in task and computed_result is not None:
            low, high = task["expected_range"]
            is_correct = low <= computed_result <= high

        # 统计事件
        events = result.get("events", [])
        second_round_triggered = any(
            e.get("event_type") == "compute_second_code_round_requested"
            for e in events
        )
        repair_count = sum(
            1 for e in events
            if e.get("event_type") == "compute_repair_requested"
        )

        return {
            "task_id": task["id"],
            "config": test_config.name,
            "status": result.get("status"),
            "success": result.get("status") == "success",
            "correct": is_correct,
            "elapsed_seconds": elapsed,
            "computed_result": computed_result,
            "expected_result": task.get("expected"),
            "execution_time": result.get("execution_time", 0),
            "second_round_triggered": second_round_triggered,
            "repair_count": repair_count,
            "stdout": result.get("stdout", "")[:500],  # 截断
            "stderr": result.get("stderr", "")[:500],
        }

    except Exception as exc:
        elapsed = time.time() - start_time
        return {
            "task_id": task["id"],
            "config": test_config.name,
            "status": "exception",
            "success": False,
            "correct": False,
            "elapsed_seconds": elapsed,
            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            "second_round_triggered": False,
            "repair_count": 0,
        }


def main() -> None:
    print("="*80)
    print("ComputeAgent 配置优化实验")
    print("="*80)
    print(f"\n测试任务数: {len(TEST_TASKS)}")
    print(f"测试配置数: {len(CONFIGS)}")
    print(f"总测试次数: {len(TEST_TASKS) * len(CONFIGS)}")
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

    # 运行实验
    all_results = []

    for config in CONFIGS:
        print(f"\n{'─'*80}")
        print(f"测试配置: {config.name}")
        print(f"说明: {config.description}")
        print(f"  • first_round_max_tokens: {config.first_round_max_tokens}")
        print(f"  • max_code_repairs: {config.max_code_repairs}")
        print(f"  • timeout: {config.timeout_seconds}s")
        print(f"{'─'*80}")

        for task in TEST_TASKS:
            print(f"  运行 [{task['id']:20s}] ", end="", flush=True)

            result = run_single_test(client, base_config, task, config)
            all_results.append(result)

            # 状态显示
            if result["success"] and result["correct"]:
                status = "✅ 成功+正确"
            elif result["success"]:
                status = "⚠️  成功但结果不对"
            else:
                status = f"❌ 失败({result['status']})"

            print(f"{status:20s} {result['elapsed_seconds']:5.1f}s", flush=True)

            # 避免API限流
            time.sleep(1)

    # 保存结果
    output_dir = PROJECT_ROOT / "output" / "compute_experiments"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = int(time.time())
    result_file = output_dir / f"results_{timestamp}.json"

    with result_file.open("w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "configs": [
                {
                    "name": c.name,
                    "description": c.description,
                    "first_round_max_tokens": c.first_round_max_tokens,
                    "max_code_repairs": c.max_code_repairs,
                    "timeout_seconds": c.timeout_seconds,
                }
                for c in CONFIGS
            ],
            "tasks": TEST_TASKS,
            "results": all_results,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n\n结果已保存到: {result_file}")

    # 生成统计报告
    generate_report(all_results, output_dir, timestamp)


def generate_report(results: list[dict], output_dir: Path, timestamp: int) -> None:
    """生成详细统计报告"""

    stats = defaultdict(lambda: {
        "total": 0,
        "success": 0,
        "correct": 0,
        "total_time": 0.0,
        "second_round_count": 0,
        "repair_count": 0,
    })

    for result in results:
        config = result["config"]
        s = stats[config]

        s["total"] += 1
        if result["success"]:
            s["success"] += 1
        if result.get("correct"):
            s["correct"] += 1
        s["total_time"] += result["elapsed_seconds"]
        if result.get("second_round_triggered"):
            s["second_round_count"] += 1
        s["repair_count"] += result.get("repair_count", 0)

    # 打印报告
    print("\n" + "="*80)
    print("实验结果统计")
    print("="*80)
    print()

    # 表头
    print(f"{'配置名称':<25s} {'成功率':>8s} {'正确率':>8s} {'平均耗时':>10s} {'第二轮':>8s} {'Repair':>8s}")
    print("─"*80)

    report_lines = []
    report_lines.append("配置名称,成功率(%),正确率(%),平均耗时(s),第二轮触发率(%),平均Repair次数")

    for config_name in [c.name for c in CONFIGS]:
        s = stats[config_name]
        if s["total"] == 0:
            continue

        success_rate = s["success"] / s["total"] * 100
        correct_rate = s["correct"] / s["total"] * 100
        avg_time = s["total_time"] / s["total"]
        second_round_rate = s["second_round_count"] / s["total"] * 100
        avg_repairs = s["repair_count"] / s["total"]

        # 终端显示
        print(f"{config_name:<25s} {success_rate:7.1f}% {correct_rate:7.1f}% {avg_time:9.1f}s {second_round_rate:7.1f}% {avg_repairs:7.2f}")

        # CSV行
        report_lines.append(f"{config_name},{success_rate:.1f},{correct_rate:.1f},{avg_time:.1f},{second_round_rate:.1f},{avg_repairs:.2f}")

    print()

    # 保存CSV报告
    report_file = output_dir / f"report_{timestamp}.csv"
    with report_file.open("w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))

    print(f"CSV报告已保存到: {report_file}")

    # 分析最优配置
    print("\n" + "="*80)
    print("推荐配置")
    print("="*80)

    best_success = max(stats.items(), key=lambda x: x[1]["success"] / x[1]["total"] if x[1]["total"] > 0 else 0)
    best_correct = max(stats.items(), key=lambda x: x[1]["correct"] / x[1]["total"] if x[1]["total"] > 0 else 0)
    best_time = min(stats.items(), key=lambda x: x[1]["total_time"] / x[1]["total"] if x[1]["total"] > 0 else float('inf'))

    print(f"\n• 最高成功率: {best_success[0]} ({best_success[1]['success']/best_success[1]['total']*100:.1f}%)")
    print(f"• 最高正确率: {best_correct[0]} ({best_correct[1]['correct']/best_correct[1]['total']*100:.1f}%)")
    print(f"• 最快速度: {best_time[0]} ({best_time[1]['total_time']/best_time[1]['total']:.1f}s)")
    print()


if __name__ == "__main__":
    main()
