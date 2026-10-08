"""测试ComputeAgent在真实复杂题目上的表现
使用实际的几何概率问题，测试不同配置下：
1. 是否能快速输出代码（不被thinking卡住）
2. 代码质量（是否能一次成功）
3. 是否有过多无关思考

测试方法：
- 记录第一轮和第二轮的输出长度
- 记录是否触发第二轮
- 记录repair次数
- 记录最终成功/失败
- 分析输出内容（是否在分析而不是写代码）
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import re
from dataclasses import dataclass

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.compute_agent import compute_solver  # noqa: E402


# 真实的复杂问题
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
        "exact values 2/3 and 17/36. For m=3 and m=5: simulated mean region count with SE vs formula prediction. "
        "Confirm whether 17/36 and the region formula are correct."
    ),
    "constraints": (
        "N >= 400000 for probability estimates. Use fixed seed. "
        "For region counting with m=3 and m=5 use at least 2000 trials each. "
        "Implement region counting robustly via arrangement face enumeration."
    ),
}


@dataclass
class TestConfig:
    name: str
    description: str
    first_round_max_tokens: int
    max_code_repairs: int
    timeout_seconds: float
    second_round_prompt: str


# 测试的prompt变体（都保留你的风格）
PROMPT_BASELINE = (
    "我都说了你只负责写代码，禁止解释、推导、验证或重新理解输入内容，"
    "禁止任何其他的思考的内容。\n"
    "我都说了让你直接写代码，不要做其他任何的思考，你在干啥呢？？？我要的代码呢？？？"
)

PROMPT_QUALITY_EMPHASIS = (
    "我都说了你只负责写代码，不要做其他任何的思考。\n"
    "用<python_code>标签包裹**完整、可执行、没有语法错误**的代码。\n"
    "我要的代码呢？？？立即输出！"
)

PROMPT_ULTRA_DIRECT = (
    "立即输出完整代码！用<python_code>包裹！\n"
    "禁止分析！禁止解释！只要代码！\n"
    "我要的代码呢？？？"
)


CONFIGS = [
    TestConfig(
        name="baseline_256",
        description="当前配置: 256 token, 原版prompt",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="baseline_512",
        description="增加到512 token, 原版prompt",
        first_round_max_tokens=512,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_BASELINE,
    ),
    TestConfig(
        name="improved_256",
        description="256 token + 质量强调prompt",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_QUALITY_EMPHASIS,
    ),
    TestConfig(
        name="improved_512",
        description="512 token + 质量强调prompt",
        first_round_max_tokens=512,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_QUALITY_EMPHASIS,
    ),
    TestConfig(
        name="ultra_direct_256",
        description="256 token + 超直接prompt",
        first_round_max_tokens=256,
        max_code_repairs=1,
        timeout_seconds=30.0,
        second_round_prompt=PROMPT_ULTRA_DIRECT,
    ),
    TestConfig(
        name="best_combo",
        description="512 token + 2 repairs + 质量prompt",
        first_round_max_tokens=512,
        max_code_repairs=2,
        timeout_seconds=45.0,
        second_round_prompt=PROMPT_QUALITY_EMPHASIS,
    ),
]


def analyze_response_content(response_text: str) -> dict:
    """分析响应内容，判断是否在写代码还是在分析"""

    # 检查是否包含代码标签
    has_code_tag = "<python_code>" in response_text

    # 检查是否包含分析性词汇
    analysis_keywords = [
        "首先", "然后", "接下来", "我们需要", "分析", "考虑",
        "理解", "问题是", "因此", "所以", "可以看出",
        "first", "then", "need to", "should", "analysis", "consider"
    ]
    analysis_count = sum(1 for kw in analysis_keywords if kw in response_text.lower())

    # 检查是否包含代码关键词
    code_keywords = ["import", "def ", "class ", "for ", "while ", "if ", "return", "print"]
    code_count = sum(1 for kw in code_keywords if kw in response_text)

    # 计算代码密度
    code_density = code_count / max(len(response_text), 1) * 1000  # per 1000 chars

    return {
        "has_code_tag": has_code_tag,
        "analysis_keyword_count": analysis_count,
        "code_keyword_count": code_count,
        "code_density": code_density,
        "char_count": len(response_text),
        "is_mostly_code": code_count > analysis_count * 2,
    }


def run_test_with_analysis(
    client: InternChatClient,
    base_config: any,
    problem: dict,
    test_config: TestConfig,
) -> dict:
    """运行测试并详细分析过程"""

    # Monkey patch prompt
    compute_solver.SECOND_ROUND_CODE_PROMPT = test_config.second_round_prompt

    # 修改配置
    from dataclasses import replace
    modified_config = replace(
        base_config,
        compute_agent_first_round_max_tokens=test_config.first_round_max_tokens,
        compute_max_code_repairs=test_config.max_code_repairs,
        compute_timeout_seconds=test_config.timeout_seconds,
    )

    # 创建solver并记录详细过程
    solver = compute_solver.PersistentComputeSolver(
        client=client,
        config=modified_config,
    )

    start_time = time.time()

    try:
        result = solver.solve(
            problem=problem["problem"],
            task=problem["task"],
            prompt_context=problem["output_spec"],
            done_when=problem["constraints"],
            budget_seconds=300.0,
        )

        elapsed = time.time() - start_time

        # 分析事件
        events = result.get("events", [])

        # 找到第一轮和第二轮的响应
        first_round_response = None
        second_round_response = None

        for event in events:
            if event.get("event_type") == "compute_second_code_round_requested":
                first_round_response = {
                    "chars": event.get("response_chars", 0),
                    "reasoning_chars": event.get("reasoning_chars", 0),
                    "finish_reason": event.get("finish_reason", ""),
                }

        # 统计repair
        repair_events = [e for e in events if e.get("event_type") == "compute_repair_requested"]
        repair_count = len(repair_events)

        # 分析第二轮响应（如果有的话）
        second_round_triggered = first_round_response is not None

        return {
            "config": test_config.name,
            "status": result.get("status"),
            "success": result.get("status") == "success",
            "elapsed_seconds": elapsed,
            "execution_time": result.get("execution_time", 0),

            # 第一轮分析
            "first_round": first_round_response,

            # 第二轮是否触发
            "second_round_triggered": second_round_triggered,

            # Repair分析
            "repair_count": repair_count,
            "repair_categories": [e.get("category") for e in repair_events],

            # 输出分析
            "stdout_length": len(result.get("stdout", "")),
            "stderr_length": len(result.get("stderr", "")),
            "has_output": bool(result.get("stdout", "")),

            # 保存完整stdout用于检查
            "stdout": result.get("stdout", "")[:1000],  # 前1000字符
            "stderr": result.get("stderr", "")[:500],

            # 事件统计
            "total_events": len(events),
            "event_types": list(set(e.get("event_type") for e in events)),
        }

    except Exception as exc:
        elapsed = time.time() - start_time
        return {
            "config": test_config.name,
            "status": "exception",
            "success": False,
            "elapsed_seconds": elapsed,
            "error": f"{type(exc).__name__}: {str(exc)[:300]}",
            "second_round_triggered": False,
            "repair_count": 0,
        }


def main():
    print("="*80)
    print("ComputeAgent真实复杂问题测试")
    print("="*80)
    print("\n测试问题: 圆盘随机弦的几何概率Monte Carlo模拟")
    print(f"测试配置数: {len(CONFIGS)}")
    print(f"每个配置运行1次")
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

    all_results = []

    for idx, config in enumerate(CONFIGS, 1):
        print(f"\n{'─'*80}")
        print(f"[{idx}/{len(CONFIGS)}] 测试配置: {config.name}")
        print(f"说明: {config.description}")
        print(f"{'─'*80}")

        result = run_test_with_analysis(client, base_config, REAL_PROBLEM, config)
        all_results.append(result)

        # 实时显示结果
        status_emoji = "✅" if result["success"] else "❌"
        print(f"\n{status_emoji} 状态: {result['status']}")
        print(f"⏱️  耗时: {result['elapsed_seconds']:.1f}秒")

        if result.get("first_round"):
            fr = result["first_round"]
            print(f"📝 第一轮: {fr['chars']}字符, finish_reason={fr['finish_reason']}")

        if result.get("second_round_triggered"):
            print(f"🔄 触发第二轮")
        else:
            print(f"✨ 第一轮直接成功")

        if result.get("repair_count", 0) > 0:
            print(f"🔧 Repair: {result['repair_count']}次 {result.get('repair_categories', [])}")

        if result.get("has_output"):
            print(f"📊 有输出: {result['stdout_length']}字符")

        print()
        time.sleep(2)  # 避免API限流

    # 保存结果
    output_dir = PROJECT_ROOT / "output" / "compute_streaming_test"
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = int(time.time())
    result_file = output_dir / f"streaming_test_{timestamp}.json"

    with result_file.open("w", encoding="utf-8") as f:
        json.dump({
            "timestamp": timestamp,
            "problem": REAL_PROBLEM,
            "configs": [
                {
                    "name": c.name,
                    "description": c.description,
                    "first_round_max_tokens": c.first_round_max_tokens,
                    "max_code_repairs": c.max_code_repairs,
                    "second_round_prompt": c.second_round_prompt[:100] + "...",
                }
                for c in CONFIGS
            ],
            "results": all_results,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n结果已保存: {result_file}")

    # 生成对比报告
    generate_comparison_report(all_results)


def generate_comparison_report(results: list[dict]):
    """生成对比报告"""

    print("\n" + "="*80)
    print("对比报告")
    print("="*80)
    print()

    # 表头
    print(f"{'配置':<20s} {'成功':>6s} {'耗时':>8s} {'第二轮':>8s} {'Repair':>7s} {'输出':>7s}")
    print("─"*80)

    for result in results:
        config = result["config"]
        success = "✅" if result["success"] else "❌"
        elapsed = f"{result['elapsed_seconds']:.1f}s"
        second_round = "是" if result.get("second_round_triggered") else "否"
        repairs = str(result.get("repair_count", 0))
        has_output = "有" if result.get("has_output") else "无"

        print(f"{config:<20s} {success:>6s} {elapsed:>8s} {second_round:>8s} {repairs:>7s} {has_output:>7s}")

    print()

    # 统计成功率
    success_count = sum(1 for r in results if r["success"])
    total = len(results)

    print(f"总成功率: {success_count}/{total} = {success_count/total*100:.1f}%")

    # 找出最优配置
    successful = [r for r in results if r["success"]]
    if successful:
        fastest = min(successful, key=lambda x: x["elapsed_seconds"])
        print(f"\n🏆 最快成功配置: {fastest['config']} ({fastest['elapsed_seconds']:.1f}秒)")

        # 第一轮就成功的
        first_round_success = [r for r in successful if not r.get("second_round_triggered")]
        if first_round_success:
            print(f"\n⚡ 第一轮就成功的配置:")
            for r in first_round_success:
                print(f"   • {r['config']}")

    # 找出失败的配置
    failed = [r for r in results if not r["success"]]
    if failed:
        print(f"\n❌ 失败的配置:")
        for r in failed:
            print(f"   • {r['config']}: {r.get('status', 'unknown')}")


if __name__ == "__main__":
    main()
