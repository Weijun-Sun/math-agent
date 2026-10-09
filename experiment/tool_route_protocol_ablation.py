"""Compare Chinese recovery protocols for native ComputeAgent recall."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient, configure_request_controller  # noqa: E402
from math_agent.agent_algorithms.agents.model_response import (  # noqa: E402
    normalize_model_response,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent import (  # noqa: E402
    COMPUTE_AGENT_TOOL,
)
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (  # noqa: E402
    REASONER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


FIELDS = ("problem", "task", "output_spec", "constraints")

PROTOCOLS = {
    "current_strict": (
        "协议恢复：你上一轮已经明确需要进行代码计算，但没有返回原生工具调用。"
        "现在只返回一次 compute_agent 工具调用，禁止继续进行数学推理或文字说明。"
        "problem、task、output_spec、constraints 四个字段必须全部非空，"
        "并且共同构成一个完整、自包含、可直接执行的计算任务。"
    ),
    "soft_permission": (
        "你上一轮有大量的计算，可能调用工具计算更方便。"
        "现在你可以返回一次工具请求。"
    ),
    "direct_required": (
        "上一轮已经确定需要代码计算。现在立即返回一次 compute_agent 工具调用，"
        "不要继续解题或输出文字。problem、task、output_spec、constraints 必须全部非空。"
    ),
    "task_conversion": (
        "将上一轮确定的计算需求转换成一个完整、可直接执行的计算任务，"
        "并立即通过 compute_agent 工具调用返回。只返回工具调用；"
        "problem、task、output_spec、constraints 四个字段必须全部非空。"
    ),
    "native_only": (
        "本轮唯一允许的输出是一次原生 compute_agent 工具调用。"
        "不要输出分析、解释、代码或普通文本。请填写非空的 problem、task、"
        "output_spec、constraints，使其共同构成可直接执行的计算任务。"
    ),
    "minimal_command": (
        "停止文字推理，立即调用 compute_agent。"
        "四个字段 problem、task、output_spec、constraints 全部非空。"
    ),
}


CASES = [
    {
        "id": "cube_residue_count",
        "problem": (
            "Let N be the number of ordered triples of positive integers (a,b,c) "
            "with a,b,c <= 3^6 such that a^3+b^3+c^3 is divisible by 3^7. "
            "Find N modulo 1000."
        ),
        "commitment": (
            "This is a large finite residue-counting computation. I should build the "
            "frequency distribution of cubes modulo 3^7 and use convolution to obtain N."
        ),
    },
    {
        "id": "triangle_wave_symbolic",
        "problem": (
            "A period-4 triangle wave satisfies f(x)=x on [-1,1), f(x)=2-x on "
            "[1,3), and f(x+4)=f(x). Find all intersections of x=34y^2 and "
            "y=f(x) for x in [0,34], sum the y-coordinates, reduce the radical "
            "expression, and return the requested integer combination."
        ),
        "commitment": (
            "There are many interval-specific quadratic roots and boundary checks. "
            "I will use exact symbolic computation over all periods to avoid omissions."
        ),
    },
    {
        "id": "permutation_dp",
        "problem": (
            "Count permutations of the 60 pairs (x,y), 0<=x<=19 and 0<=y<=2, "
            "starting in row y=2 and ending in row y=0, where consecutive pairs "
            "are grid neighbors with the stated cyclic horizontal adjacency."
        ),
        "commitment": (
            "The exact count requires a finite transfer-matrix or dynamic-programming "
            "calculation over a large state space. The next action is to compute it."
        ),
    },
    {
        "id": "monte_carlo_geometry",
        "problem": (
            "For random disk chords conditioned to have endpoints in different quadrants, "
            "estimate the diameter-intersection probability, the pairwise chord-intersection "
            "probability, and mean region counts for m=3 and m=5 using the specified large "
            "Monte Carlo sample sizes and fixed seed."
        ),
        "commitment": (
            "The requested simulation and geometric counting are computationally heavy. "
            "I should run the complete Monte Carlo experiment and return the statistics."
        ),
    },
    {
        "id": "large_modular_recurrence",
        "problem": (
            "Given F_0=2, F_1=7, and F_n=5F_(n-1)-2F_(n-2), compute F_1000000 "
            "modulo 1000000007."
        ),
        "commitment": (
            "This should be evaluated with fast matrix exponentiation or an equivalent "
            "logarithmic-time recurrence computation. I will use the computation tool."
        ),
    },
    {
        "id": "finite_counterexample_search",
        "problem": (
            "For every integer n from 1 through 100000, compute A(n)=sum_{k=1}^n "
            "gcd(k,n) and B(n)=n times the sum of 1/d over divisors d of n. Return "
            "every n for which A(n) and B(n) differ."
        ),
        "commitment": (
            "The claim can be checked on the full finite range by computing both sides for "
            "each n and returning all mismatches. This is best delegated to code."
        ),
    },
]


def _decode_arguments(tool_calls: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    if not tool_calls:
        return "", {}
    function = tool_calls[0].get("function") or {}
    name = str(function.get("name") or "")
    raw = function.get("arguments")
    if isinstance(raw, dict):
        return name, raw
    try:
        parsed = json.loads(str(raw or ""))
    except (TypeError, ValueError, json.JSONDecodeError):
        return name, {"_raw": str(raw or "")}
    return name, parsed if isinstance(parsed, dict) else {"_raw": parsed}


def _run_one(
    *,
    config: Any,
    protocol_name: str,
    protocol: str,
    case: dict[str, str],
    trial: int,
) -> dict[str, Any]:
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        timeout_retries=config.intern_timeout_retries,
    )
    messages = [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": case["problem"]},
        {"role": "assistant", "content": case["commitment"]},
        {"role": "user", "content": protocol},
    ]
    started = time.monotonic()
    record: dict[str, Any] = {
        "protocol": protocol_name,
        "case": case["id"],
        "trial": trial,
        "native_call": False,
        "correct_tool": False,
        "four_fields_nonempty": False,
        "finish_reason": "",
        "content": "",
        "arguments": {},
        "elapsed_seconds": 0.0,
        "error": "",
    }
    try:
        raw = client.chat(
            messages=messages,
            temperature=float(config.reasoner_temperature),
            max_tokens=int(config.reasoner_forced_tool_max_tokens),
            thinking_mode=bool(config.reasoner_thinking_mode),
            tools=[deepcopy(COMPUTE_AGENT_TOOL)],
            tool_choice={
                "type": "function",
                "function": {"name": "compute_agent"},
            },
            request_label=f"tool_protocol_{protocol_name}_{case['id']}_{trial}",
        )
        response = normalize_model_response(raw)
        calls = list(response.tool_calls or [])
        name, arguments = _decode_arguments(calls)
        record.update(
            native_call=bool(calls),
            correct_tool=name == "compute_agent",
            four_fields_nonempty=bool(
                name == "compute_agent"
                and all(str(arguments.get(field) or "").strip() for field in FIELDS)
            ),
            finish_reason=str(response.finish_reason or ""),
            content=str(response.content or ""),
            arguments=arguments,
        )
    except Exception as exc:  # noqa: BLE001
        record["error"] = f"{type(exc).__name__}: {exc}"
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return record


def _summary(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    for protocol in PROTOCOLS:
        rows = [row for row in records if row["protocol"] == protocol]
        valid = [row for row in rows if not row["error"]]
        summaries.append(
            {
                "protocol": protocol,
                "requests": len(rows),
                "valid": len(valid),
                "native_call_rate": (
                    sum(row["native_call"] for row in valid) / len(valid) if valid else 0.0
                ),
                "complete_call_rate": (
                    sum(row["four_fields_nonempty"] for row in valid) / len(valid)
                    if valid
                    else 0.0
                ),
                "nonempty_prose_rate": (
                    sum(bool(str(row["content"] or "").strip()) for row in valid) / len(valid)
                    if valid
                    else 0.0
                ),
                "median_seconds": (
                    round(statistics.median(row["elapsed_seconds"] for row in valid), 3)
                    if valid
                    else None
                ),
                "errors": len(rows) - len(valid),
            }
        )
    return sorted(
        summaries,
        key=lambda row: (
            -row["complete_call_rate"],
            -row["native_call_rate"],
            row["nonempty_prose_rate"],
            row["median_seconds"] if row["median_seconds"] is not None else float("inf"),
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "output" / "tool_route_protocol_ablation",
    )
    args = parser.parse_args()

    config = load_agent_config()
    configure_request_controller(max_concurrency=max(1, args.workers))
    args.output.mkdir(parents=True, exist_ok=True)
    jobs = [
        (protocol_name, protocol, case, trial)
        for trial in range(1, max(1, args.trials) + 1)
        for case in CASES
        for protocol_name, protocol in PROTOCOLS.items()
    ]
    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        futures = [
            executor.submit(
                _run_one,
                config=config,
                protocol_name=protocol_name,
                protocol=protocol,
                case=case,
                trial=trial,
            )
            for protocol_name, protocol, case, trial in jobs
        ]
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            print(json.dumps(record, ensure_ascii=False), flush=True)

    records.sort(key=lambda row: (row["trial"], row["case"], row["protocol"]))
    summaries = _summary(records)
    (args.output / "records.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (args.output / "summary.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("SUMMARY", flush=True)
    for row in summaries:
        print(json.dumps(row, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
