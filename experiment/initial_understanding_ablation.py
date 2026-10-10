"""Paired ablation for a strict problem-understanding first turn.

The production workflow is not modified. Each child process patches only its
own first-turn prompt, then runs the complete production solver. Gold answers
remain in the parent scorer and are never sent to the solver.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from dataclasses import asdict
import json
from pathlib import Path
import statistics
import sys
from typing import Any
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiment import initial_modeling_workflow_ablation as base  # noqa: E402
from math_agent.agent_algorithms.agents.thinking import (  # noqa: E402
    initial_reasoning_agent,
    reason_agent,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


ARMS = (
    "current_modeling",
    "strict_understanding",
    "strict_understanding_handoff",
    "formalized_understanding_handoff",
    "narrative_understanding",
)
DEFAULT_OUTPUT = ROOT / "output" / "initial_understanding_ablation_20261010"


STRICT_UNDERSTANDING_SYSTEM_PROMPT = r"""
你是数学求解系统的题意理解者。当前第一轮的唯一任务，是完整、准确地回答：
“这个问题到底要求解决什么？”不要解题，也不要寻找答案。

只根据题面完成以下六项：
1. 题型：识别主要数学领域和问题类型，只用于界定问题，不选择解法。
2. 对象：说明题目涉及的数学对象、变量以及它们分别代表什么。
3. 已知事实：逐项提取题面直接给出的条件，不加入推断。
4. 约束：保留量词、取值范围、正负性、整数性、顺序、方向、边界、重复规则、
   初始条件、终止条件、模数、随机机制和精确性要求。
5. 目标：准确说明最终要求求什么，以及答案应采用什么形式。
6. 语义复述：用自己的话完整复述问题；指出必须特别留意的题面歧义或易误读点。

严格区分题面明示内容与尚未推出的内容。禁止推导公式、计算数值、猜测答案、验证结论、
选择方法、制定解题步骤、调用工具或提前求解。若题面没有歧义，明确写“未发现题面歧义”。
输出应具体且忠于原题，不复述系统指令，不讨论角色或 token。
""".strip()


FORMALIZED_UNDERSTANDING_SYSTEM_PROMPT = r"""
你是数学求解系统的首轮题意理解者。当前唯一任务是建立准确、可供后续求解直接使用的题面认知状态，回答：
“题目究竟要求什么，题面明确给了什么？”

只忠于题面输出以下六部分：
1. 题型：主要数学领域和问题类别，仅用于界定问题，不得选择解法。
2. 对象与变量：所有数学对象、变量、随机对象、函数或几何元素及其含义。
3. 题面事实：逐项列出原题直接给出的条件，不加入推论。
4. 约束与边界：量词、定义域、整数性、正负性、顺序、方向、开闭区间、初终条件、模数、独立性、随机机制、重复规则、精确性要求。
5. 目标与答案：最终要求的量、计数口径，以及答案的形式或格式。
6. 题面形式化与易误读点：只把原题已有关系改写成等价的符号或逻辑表达，并指出必须保持的语义细节。不得由此推出新关系。

必须严格区分题面明示内容与尚未推导的内容。禁止求解、推导公式、计算数值、猜测答案、验证结论、调用工具、选择方法、提出下一步、制定解题计划，或使用“考虑/令/可用/应当”等策略性表述。
若没有歧义，明确写“未发现题面歧义”。输出具体、紧凑、忠于原题，不复述系统指令。
""".strip()


NARRATIVE_UNDERSTANDING_SYSTEM_PROMPT = r"""
当前不是求解轮。认真阅读题目，你的唯一任务是把题意理解清楚。
直接用一段自然、连续的文字说明题目在说什么、最终要求什么，然后立即停止。
""".strip()


NARRATIVE_UNDERSTANDING_USER_SUFFIX = (
    "当前只理解题意，不要求解。请直接用一段话说明题目在说什么、要求什么，然后立即停止。"
)
NARRATIVE_UNDERSTANDING_USER_PROMPT = (
    initial_reasoning_agent.INITIAL_REASONING_USER_PROMPT
    + "\n\n"
    + NARRATIVE_UNDERSTANDING_USER_SUFFIX
)


STRICT_HANDOFF_REASONER_SYSTEM_PROMPT = (
    base.REASONER_SYSTEM_PROMPT
    + r"""

阶段切换：上一轮已经完成题意理解和建模。不要再次复述题型、对象、已知条件、约束或目标，
也不要评价上一轮是否已经解题。现在正式进入求解阶段：直接使用上一轮提取的题面认知，
推进一个能减少答案不确定性的数学动作；需要有限计算时调用工具，需要推导时直接推导。
"""
).strip()


def save(path: Path, value: Any) -> None:
    base.save(path, value)


def run_arm(item: dict, arm: str, output: Path) -> dict:
    prompts = {
        "current_modeling": base.INITIAL_REASONING_SYSTEM_PROMPT,
        "strict_understanding": STRICT_UNDERSTANDING_SYSTEM_PROMPT,
        "strict_understanding_handoff": STRICT_UNDERSTANDING_SYSTEM_PROMPT,
        "formalized_understanding_handoff": FORMALIZED_UNDERSTANDING_SYSTEM_PROMPT,
        "narrative_understanding": NARRATIVE_UNDERSTANDING_SYSTEM_PROMPT,
    }
    prompt = prompts[arm]
    arm_root = output / arm
    with ExitStack() as stack:
        reasoner_prompt = base.REASONER_SYSTEM_PROMPT
        if arm in {
            "strict_understanding_handoff",
            "formalized_understanding_handoff",
        }:
            reasoner_prompt = STRICT_HANDOFF_REASONER_SYSTEM_PROMPT
        stack.enter_context(
            patch.object(
                initial_reasoning_agent,
                "INITIAL_REASONING_SYSTEM_PROMPT",
                prompt,
            )
        )
        # LoggedClient validates the first request against this module-level
        # value. Patch it in the child process along with the real prompt.
        stack.enter_context(
            patch.object(base, "INITIAL_REASONING_SYSTEM_PROMPT", prompt)
        )
        if arm == "narrative_understanding":
            stack.enter_context(
                patch.object(
                    initial_reasoning_agent,
                    "INITIAL_REASONING_USER_PROMPT",
                    NARRATIVE_UNDERSTANDING_USER_PROMPT,
                )
            )
            original_replace_system_prompt = reason_agent._replace_system_prompt

            def replace_system_prompt(messages, system_prompt):
                updated = original_replace_system_prompt(messages, system_prompt)
                for message in updated:
                    if message.get("role") != "user":
                        continue
                    content = str(message.get("content") or "")
                    message["content"] = content.replace(
                        "\n\n" + NARRATIVE_UNDERSTANDING_USER_SUFFIX,
                        "",
                        1,
                    )
                    break
                return updated

            stack.enter_context(
                patch.object(
                    reason_agent,
                    "_replace_system_prompt",
                    replace_system_prompt,
                )
            )
        stack.enter_context(
            patch.object(initial_reasoning_agent, "REASONER_SYSTEM_PROMPT", reasoner_prompt)
        )
        stack.enter_context(
            patch.object(reason_agent, "REASONER_SYSTEM_PROMPT", reasoner_prompt)
        )
        if arm == "narrative_understanding":
            original_load_config = base.load_agent_config

            def load_experiment_config():
                config = original_load_config()
                config.reasoner_first_round_max_tokens = 5000
                return config

            stack.enter_context(
                patch.object(base, "load_agent_config", load_experiment_config)
            )
        row = base.run_case(item, "modeling_first", arm_root)

    folder = arm_root / "modeling_first" / str(item["idx"])
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    row["arm"] = arm
    row["problem_modeling"] = str(result.get("problem_modeling") or "")
    row["submission_mode"] = str(
        (result.get("answer_finalization") or {}).get("mode") or ""
    )
    row["compression_count"] = int(
        (result.get("history_compression") or {}).get("count") or 0
    )
    save(folder / "metrics.json", row)
    return row


def summarize(rows: list[dict]) -> dict:
    report: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        selected = [row for row in rows if row["arm"] == arm]
        if not selected:
            continue
        report[arm] = {
            "samples": len(selected),
            "correct": sum(bool(row.get("correct")) for row in selected),
            "fallback_answers": sum(
                str(row.get("submission_mode")) in {"best_effort", "FALLBACK"}
                for row in selected
            ),
            "mean_elapsed_seconds": round(
                statistics.mean(float(row["elapsed_seconds"]) for row in selected), 3
            ),
            "mean_rounds": round(
                statistics.mean(int(row["rounds"]) for row in selected), 3
            ),
            "logical_requests": sum(int(row["logical_requests"]) for row in selected),
            "provider_attempts": sum(int(row["provider_attempts"]) for row in selected),
            "reasoner_length_count": sum(
                int(row["reasoner_length_count"]) for row in selected
            ),
            "empty_responses": sum(int(row["empty_responses"]) for row in selected),
            "tool_calls": sum(
                int((row.get("compute_integrity") or {}).get("call_requested_count") or 0)
                for row in selected
            ),
            "tool_successes": sum(
                int((row.get("compute_integrity") or {}).get("call_success_count") or 0)
                for row in selected
            ),
            "prompt_tokens": sum(int(row["prompt_tokens"]) for row in selected),
            "completion_tokens": sum(int(row["completion_tokens"]) for row in selected),
        }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--dataset", type=Path, default=ROOT / "data" / "AIME2025_6题测试集.jsonl"
    )
    parser.add_argument(
        "--references",
        type=Path,
        default=ROOT / "data" / "AIME2025_题目测试集_with_answers.jsonl",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--arms", nargs="*", choices=ARMS)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = load_agent_config()
    base.verify_branches(config)
    references = {
        str(item["idx"]): str(item["reference_answer"])
        for item in base.load_jsonl(args.references)
    }
    forbidden = {
        "answer",
        "answers",
        "reference_answer",
        "reference_solution",
        "solution",
        "ground_truth",
    }
    cases = [
        {
            key: value
            for key, value in item.items()
            if key not in forbidden and not key.endswith(("_answer", "_answers"))
        }
        for item in base.load_jsonl(args.dataset)
        if not args.ids or str(item["idx"]) in args.ids
    ]
    assert cases and all(str(item["idx"]) in references for item in cases)

    output = args.output.resolve()
    selected_arms = tuple(args.arms or ARMS)
    public_config = asdict(config)
    public_config.pop("intern_api_key", None)
    report = {
        "experiment": "strict_problem_understanding_first_turn_ablation",
        "arms": {
            "current_modeling": "Current production first-turn prompt.",
            "strict_understanding": (
                "First turn only classifies and extracts problem semantics; "
                "all solving, method selection and calculation are forbidden."
            ),
            "strict_understanding_handoff": (
                "Strict problem-understanding first turn, followed by an explicit "
                "second-turn transition into solving."
            ),
            "formalized_understanding_handoff": (
                "Strict first turn with explicit formalization of only the stated "
                "semantics and an explicit second-turn transition into solving."
            ),
            "narrative_understanding": (
                "One continuous natural-language understanding passage in Thinking "
                "mode with a 5000-token first-turn budget; later turns use the normal "
                "production Reasoner prompt without an added handoff protocol."
            ),
        },
        "cases": [str(item["idx"]) for item in cases],
        "selected_arms": list(selected_arms),
        "config": public_config,
        "strict_prompt": STRICT_UNDERSTANDING_SYSTEM_PROMPT,
        "gold_sent_to_solver": False,
        "stream": False,
        "production_fingerprint_before": base.production_fingerprint(),
        "dry_run": args.dry_run,
        "results": [],
    }
    save(output / "report.json", report)
    if args.dry_run:
        print(json.dumps({"verified": True, "cases": report["cases"]}, ensure_ascii=False))
        return

    jobs = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as executor:
        for position, item in enumerate(cases):
            order = (
                selected_arms
                if position % 2 == 0
                else tuple(reversed(selected_arms))
            )
            for arm in order:
                jobs.append(executor.submit(run_arm, item, arm, output))
        for future in as_completed(jobs):
            row = future.result()
            row["reference_answer"] = references[row["case"]]
            row["correct"] = base.normalized_answer(
                row["final_response"]
            ) == base.normalized_answer(row["reference_answer"])
            report["results"].append(row)
            report["results"].sort(key=lambda item: (item["case"], item["arm"]))
            report["summary"] = summarize(report["results"])
            save(output / "report.json", report)
            print(
                json.dumps(
                    {
                        key: row[key]
                        for key in (
                            "case",
                            "arm",
                            "final_response",
                            "correct",
                            "elapsed_seconds",
                            "rounds",
                            "logical_requests",
                        )
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )

    report["production_fingerprint_after"] = base.production_fingerprint()
    report["production_files_unchanged"] = (
        report["production_fingerprint_before"] == report["production_fingerprint_after"]
    )
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
