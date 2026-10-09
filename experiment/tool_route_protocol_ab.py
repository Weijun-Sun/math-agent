"""Compare Chinese recovery prompts for native compute-agent recall."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
import time
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from llm_client import InternChatClient  # noqa: E402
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


DATASET = PROJECT_ROOT / "data" / "AIME2025_6题测试集.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "output" / "tool_route_protocol_ab"
FIELDS = ("problem", "task", "output_spec", "constraints")
MAX_WORKERS = 6


PROTOCOLS = {
    "current_strict": (
        "协议恢复：你上一轮已经明确需要进行代码计算，但没有返回原生工具调用。"
        "现在只返回一次 compute_agent 工具调用，禁止继续进行数学推理或文字说明。"
        "problem、task、output_spec、constraints 四个字段必须全部非空，"
        "并且共同构成一个完整、自包含、可直接执行的计算任务。"
    ),
    "user_soft": (
        "你上一轮有大量的计算，可能调用工具计算更方便。"
        "现在你可以返回一次 compute_agent 工具请求。"
    ),
    "concise_imperative": (
        "上一轮已确定需要计算。现在立即返回一次 compute_agent 工具调用，"
        "只填写 problem、task、output_spec、constraints 四个非空字段，不要输出其他内容。"
    ),
    "convert_and_call": (
        "你上一轮提出了明确的计算步骤。请将该步骤转换为完整、自包含、可直接执行的计算任务，"
        "并立即返回一次 compute_agent 工具调用；只返回工具调用，不要继续推理。"
    ),
    "helpful_direct": (
        "你上一轮包含大量计算，使用代码工具会更方便。现在请直接返回一次 compute_agent 工具请求。"
        "请求中写清计算对象、具体操作、所需输出和约束，不要继续文字推理。"
    ),
}


COMPUTE_COMMITMENTS = {
    "AIME2025-I-13": (
        "下一步需要对随机弦的相交事件进行大规模模拟，并计算 m=3、5 时的平均区域数。"
        "这些有限重复计算适合交给代码工具。"
    ),
    "AIME2025-I-14": (
        "下一步需要建立坐标，对满足边长和角度条件的五边形构型求解坐标，"
        "再对距离和的候选极小点进行精确计算。"
    ),
    "AIME2025-I-15": (
        "下一步需要统计 1 到 3^6 中每个整数立方模 3^7 的频数，"
        "再用频数卷积计算有序三元组总数。"
    ),
    "AIME2025-II-13": (
        "下一步需要用精确有理数迭代给定递推到第 2025 项，并计算约分后分子分母之和模 1000。"
    ),
    "AIME2025-II-14": (
        "下一步需要建立坐标变量，枚举几何位置分支并求解距离方程组，"
        "筛选三角形内部的有效解后计算面积。"
    ),
    "AIME2025-II-15": (
        "下一步需要对参数 k 建立驻点与等值条件，使用符号消元求出全部有限候选值，"
        "再逐个检查正数域上的极小值条件。"
    ),
}


def load_cases() -> list[dict[str, str]]:
    cases: list[dict[str, str]] = []
    with DATASET.open(encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            idx = str(item["idx"])
            cases.append(
                {
                    "idx": idx,
                    "problem": str(item["problem"]),
                    "commitment": COMPUTE_COMMITMENTS[idx],
                }
            )
    return cases


def decode_call(call: dict[str, Any]) -> tuple[str, dict[str, Any], bool]:
    function = call.get("function") if isinstance(call, dict) else {}
    function = function if isinstance(function, dict) else {}
    name = str(function.get("name") or "")
    raw = function.get("arguments", "")
    try:
        arguments = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
        parse_ok = isinstance(arguments, dict)
    except (TypeError, ValueError, json.JSONDecodeError):
        arguments = {"_raw": str(raw)}
        parse_ok = False
    return name, arguments, parse_ok


def run_one(
    client: InternChatClient,
    case: dict[str, str],
    protocol_name: str,
    protocol: str,
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    messages = [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": case["problem"]},
        {"role": "assistant", "content": case["commitment"]},
        {"role": "user", "content": protocol},
    ]
    started = time.perf_counter()
    try:
        raw = client.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            thinking_mode=True,
            tools=[COMPUTE_AGENT_TOOL],
            tool_choice="auto",
            request_label=f"tool_route_protocol_{protocol_name}_{case['idx']}",
        )
        response = normalize_model_response(raw)
        calls = list(response.tool_calls or [])
        decoded = [decode_call(call) for call in calls]
        compute_calls = [item for item in decoded if item[0] == "compute_agent"]
        arguments = compute_calls[0][1] if compute_calls else {}
        parse_ok = bool(compute_calls and compute_calls[0][2])
        missing = [field for field in FIELDS if not str(arguments.get(field) or "").strip()]
        content = str(response.content or "")
        return {
            "protocol": protocol_name,
            "idx": case["idx"],
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "finish_reason": str(response.finish_reason or ""),
            "native_call": bool(compute_calls),
            "arguments_parse_ok": parse_ok,
            "fields_complete": bool(compute_calls and parse_ok and not missing),
            "missing_fields": missing,
            "content_pollution": bool(content.strip()),
            "content": content,
            "arguments": arguments,
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "protocol": protocol_name,
            "idx": case["idx"],
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "finish_reason": "",
            "native_call": False,
            "arguments_parse_ok": False,
            "fields_complete": False,
            "missing_fields": list(FIELDS),
            "content_pollution": False,
            "content": "",
            "arguments": {},
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> int:
    config = load_agent_config()
    cases = load_cases()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result_path = OUTPUT_DIR / "results.jsonl"
    summary_path = OUTPUT_DIR / "summary.json"
    result_path.write_text("", encoding="utf-8")

    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
    )
    jobs = [
        (case, name, protocol)
        for name, protocol in PROTOCOLS.items()
        for case in cases
    ]
    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [
            executor.submit(
                run_one,
                client,
                case,
                name,
                protocol,
                int(config.reasoner_forced_tool_max_tokens),
                float(config.reasoner_temperature),
            )
            for case, name, protocol in jobs
        ]
        for future in as_completed(futures):
            record = future.result()
            records.append(record)
            with result_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(
                f"{record['protocol']:>18} {record['idx']} "
                f"call={int(record['native_call'])} complete={int(record['fields_complete'])} "
                f"pollution={int(record['content_pollution'])} "
                f"seconds={record['elapsed_seconds']} error={record['error']}",
                flush=True,
            )

    summary: dict[str, Any] = {}
    for name in PROTOCOLS:
        subset = [record for record in records if record["protocol"] == name]
        total = len(subset)
        summary[name] = {
            "total": total,
            "native_call_rate": sum(record["native_call"] for record in subset) / total,
            "complete_request_rate": sum(record["fields_complete"] for record in subset) / total,
            "content_pollution_rate": sum(record["content_pollution"] for record in subset) / total,
            "error_rate": sum(bool(record["error"]) for record in subset) / total,
            "average_seconds": round(
                sum(float(record["elapsed_seconds"]) for record in subset) / total,
                3,
            ),
        }
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print(f"RESULTS={result_path}", flush=True)
    print(f"SUMMARY={summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
