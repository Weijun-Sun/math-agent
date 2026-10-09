"""Compare Fast and Thinking modes on first-round modeling compression.

The experiment supplies only the original first Reasoner turn. The two arms
share the same prompt and generation settings; only ``thinking_mode`` differs.
It does not modify the production workflow.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiment.thinking_state_history_stream import collect  # noqa: E402
from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


DEFAULT_DATASET = ROOT / "data" / "AIME2025_6题测试集.jsonl"
DEFAULT_LOG_DIR = ROOT / "output" / "10.8-V2"
DEFAULT_OUTPUT = ROOT / "output" / "problem_modeling_compression_ab_20261009"

SYSTEM_PROMPT = "直接将我给的内容的建模的信息压缩提炼出来，禁止做其他任何的思考。"
SECOND_ROUND_PROMPT = (
    "我都说了，只让你从这个内容提取建模的信息，忠于原文，"
    "只是让你做语义提取，建模的内容呢？"
)

_META_MARKERS = (
    "the user wants",
    "let me",
    "i need to",
    "i should",
    "we need to solve",
    "my task",
    "用户希望",
    "让我",
    "我的任务",
)

_ANSWER_MARKERS = (
    "final answer",
    "the answer is",
    "therefore the answer",
    "\\boxed",
    "最终答案",
    "答案是",
)

_PROCESS_MARKERS = (
    "i will extract",
    "i need to extract",
    "the input says",
    "the source says",
    "extraction",
    "提取过程",
    "原文说",
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                value = json.loads(line)
                if isinstance(value, dict):
                    rows.append(value)
    return rows


def load_case(case_id: str, problem: str, log_dir: Path) -> dict[str, Any]:
    path = (log_dir / f"{case_id}.json").resolve()
    payload = json.loads(path.read_text(encoding="utf-8"))
    first_user_seen = False
    first_assistant = ""
    for message in payload.get("reasoning_messages") or []:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "")
        if role == "user" and not first_user_seen:
            first_user_seen = True
        elif first_user_seen and role == "assistant":
            first_assistant = str(message.get("content") or "").strip()
            break
    if not first_assistant:
        raise ValueError(f"missing first assistant turn for {case_id}")
    return {
        "id": case_id,
        "problem": problem,
        "first_reasoning": first_assistant,
        "existing_local_extract": str(payload.get("problem_modeling") or "").strip(),
        "source_path": str(path.relative_to(ROOT.resolve())),
    }


def number_tokens(text: str) -> set[str]:
    return {
        token.replace(",", "")
        for token in re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?", str(text or ""))
    }


def word_tokens(text: str) -> set[str]:
    return {
        token.casefold()
        for token in re.findall(r"[A-Za-z]{3,}|[\u4e00-\u9fff]{2,}", str(text or ""))
    }


def marker_hits(text: str, markers: tuple[str, ...]) -> list[str]:
    lower = str(text or "").casefold()
    return [marker for marker in markers if marker.casefold() in lower]


def score(case: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    output = str(response.get("content") or "").strip()
    source = case["first_reasoning"]
    problem = case["problem"]
    source_numbers = number_tokens(source)
    problem_numbers = number_tokens(problem)
    output_numbers = number_tokens(output)
    problem_words = word_tokens(problem)
    output_words = word_tokens(output)
    required_numbers = problem_numbers & source_numbers
    number_recall = (
        len(required_numbers & output_numbers) / len(required_numbers)
        if required_numbers
        else 1.0
    )
    word_recall = (
        len(problem_words & output_words) / len(problem_words)
        if problem_words
        else 1.0
    )
    meta_hits = marker_hits(output, _META_MARKERS)
    process_hits = marker_hits(output, _PROCESS_MARKERS)
    answer_hits = marker_hits(output, _ANSWER_MARKERS)
    new_numbers = sorted(output_numbers - source_numbers)
    reasoning = str(response.get("reasoning_content") or "").strip()
    reasoning_forbidden_hits = sorted(
        set(
            marker_hits(reasoning, _ANSWER_MARKERS)
            + marker_hits(reasoning, ("let me solve", "calculate", "derive", "verify", "proof"))
        )
    )
    completed = response.get("error") is None and response.get("finish_reason") == "stop"
    checks = {
        "completed": completed,
        "nonempty": bool(output),
        "compressed": bool(output) and len(output) < len(source),
        "number_recall_ge_0_8": number_recall >= 0.8,
        "no_new_numbers": not new_numbers,
        "no_meta_narration": not meta_hits,
        "no_process_explanation": not process_hits,
        "no_final_answer_leak": not answer_hits,
        "no_forbidden_reasoning_marker": not reasoning_forbidden_hits,
    }
    return {
        "automatic_pass": all(checks.values()),
        "checks": checks,
        "output": output,
        "output_chars": len(output),
        "source_chars": len(source),
        "compression_ratio": round(len(output) / max(1, len(source)), 4),
        "number_recall": round(number_recall, 4),
        "problem_word_recall": round(word_recall, 4),
        "new_numbers": new_numbers,
        "meta_hits": meta_hits,
        "process_hits": process_hits,
        "answer_hits": answer_hits,
        "reasoning_chars": len(reasoning),
        "reasoning_forbidden_hits": reasoning_forbidden_hits,
        "reasoning_preview": reasoning[:3000],
        **{
            key: value
            for key, value in response.items()
            if key not in ("content", "reasoning_content")
        },
    }


def make_request(
    case: dict[str, Any],
    model: str,
    max_tokens: int,
    thinking_mode: bool,
) -> dict[str, Any]:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": case["first_reasoning"]},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "extra_body": {"thinking_mode": thinking_mode},
        "stream": True,
        "stream_options": {"include_usage": True},
    }


def collect_extraction(
    client: InternChatClient,
    case: dict[str, Any],
    model: str,
    max_tokens: int,
    thinking_mode: bool,
    folder: Path,
    timeout: float,
    two_round: bool,
) -> dict[str, Any]:
    request = make_request(case, model, max_tokens, thinking_mode)
    first_response = None
    if two_round:
        first_folder = folder / "first_round"
        first_folder.mkdir(parents=True, exist_ok=True)
        first_request = make_request(case, model, 256, thinking_mode)
        (first_folder / "request.json").write_text(
            json.dumps(first_request, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print("    first round max_tokens=256 ...", flush=True)
        first_response = collect(client, first_request, first_folder, timeout)
        (first_folder / "result.json").write_text(
            json.dumps(first_response, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(
            f"    first round {first_response['elapsed_seconds']}s "
            f"finish={first_response['finish_reason']} "
            f"content_chars={len(first_response['content'])} "
            f"reasoning_chars={len(first_response['reasoning_content'])}",
            flush=True,
        )
        if first_response.get("error"):
            return {**first_response, "second_round_attempted": False}
        # CodeAgent retains both response channels as the assistant turn.
        assistant_reply = "\n".join(
            part
            for part in (
                first_response.get("reasoning_content"),
                first_response.get("content"),
            )
            if part
        )
        request["messages"].extend(
            [
                {"role": "assistant", "content": assistant_reply},
                {"role": "user", "content": SECOND_ROUND_PROMPT},
            ]
        )
        print(f"    second round max_tokens={max_tokens} ...", flush=True)

    (folder / "request.json").write_text(
        json.dumps(request, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    response = collect(client, request, folder, timeout)
    if first_response is not None:
        response["second_round_attempted"] = True
        response["second_round_elapsed_seconds"] = response["elapsed_seconds"]
        response["elapsed_seconds"] = round(
            first_response["elapsed_seconds"] + response["elapsed_seconds"], 3
        )
        response["first_round"] = {
            "finish_reason": first_response["finish_reason"],
            "elapsed_seconds": first_response["elapsed_seconds"],
            "content_chars": len(first_response["content"]),
            "reasoning_chars": len(first_response["reasoning_content"]),
            "usage": first_response["usage"],
        }
    return response


def summarize(
    results: list[dict[str, Any]],
    modes: tuple[str, ...] | list[str] = ("fast", "thinking"),
) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for mode in modes:
        rows = [row[mode] for row in results]
        elapsed = [float(row["elapsed_seconds"]) for row in rows]
        summary[mode] = {
            "samples": len(rows),
            "automatic_pass": sum(bool(row["automatic_pass"]) for row in rows),
            "completed": sum(bool(row["checks"]["completed"]) for row in rows),
            "mean_number_recall": round(statistics.mean(row["number_recall"] for row in rows), 4),
            "mean_problem_word_recall": round(statistics.mean(row["problem_word_recall"] for row in rows), 4),
            "mean_compression_ratio": round(statistics.mean(row["compression_ratio"] for row in rows), 4),
            "mean_output_chars": round(statistics.mean(row["output_chars"] for row in rows), 1),
            "mean_elapsed_seconds": round(statistics.mean(elapsed), 3),
            "median_elapsed_seconds": round(statistics.median(elapsed), 3),
            "mean_reasoning_chars": round(statistics.mean(row["reasoning_chars"] for row in rows), 1),
            "new_number_cases": sum(bool(row["new_numbers"]) for row in rows),
            "meta_or_process_leak_cases": sum(bool(row["meta_hits"] or row["process_hits"]) for row in rows),
            "final_answer_leak_cases": sum(bool(row["answer_hits"]) for row in rows),
            "forbidden_reasoning_cases": sum(bool(row["reasoning_forbidden_hits"]) for row in rows),
            "truncated_or_failed": sum(not row["checks"]["completed"] for row in rows),
        }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--two-round", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--ids", nargs="*")
    parser.add_argument("--modes", nargs="+", choices=("fast", "thinking"), default=("fast", "thinking"))
    args = parser.parse_args()
    args.dataset = args.dataset.resolve()
    args.log_dir = args.log_dir.resolve()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)

    dataset = [
        row
        for row in load_jsonl(args.dataset)
        if not args.ids or str(row.get("idx")) in args.ids
    ]
    cases = [
        load_case(str(row["idx"]), str(row.get("problem") or ""), args.log_dir)
        for row in dataset
    ]
    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=args.timeout,
        max_retries=0,
        timeout_retries=0,
    )
    report: dict[str, Any] = {
        "experiment": "problem_modeling_compression_fast_vs_thinking",
        "dataset": str(args.dataset.relative_to(ROOT.resolve())),
        "source_log_dir": str(args.log_dir.relative_to(ROOT.resolve())),
        "system_prompt": SYSTEM_PROMPT,
        "max_tokens": args.max_tokens,
        "temperature": 0.0,
        "stream": True,
        "modes": list(args.modes),
        "same_input_per_arm": True,
        "production_workflow_modified": False,
        "results": [],
    }
    if args.two_round:
        report.update(
            {
                "experiment": "problem_modeling_two_round_fast_vs_thinking",
                "first_round_max_tokens": 256,
                "second_round_prompt": SECOND_ROUND_PROMPT,
                "assistant_history": "reasoning_content followed by content",
                "elapsed_seconds_includes_both_rounds": True,
            }
        )
    try:
        for position, case in enumerate(cases, start=1):
            row: dict[str, Any] = {
                "id": case["id"],
                "source_path": case["source_path"],
                "first_reasoning_chars": len(case["first_reasoning"]),
                "existing_local_extract": case["existing_local_extract"],
            }
            print(f"[{position}/{len(cases)}] {case['id']}", flush=True)
            for mode in args.modes:
                thinking_mode = mode == "thinking"
                folder = args.output / mode / case["id"]
                folder.mkdir(parents=True, exist_ok=True)
                result_path = folder / "result.json"
                if args.resume and result_path.exists():
                    saved_result = json.loads(result_path.read_text(encoding="utf-8"))
                    if saved_result.get("checks", {}).get("completed"):
                        row[mode] = saved_result
                        print(f"  {mode} completed result retained", flush=True)
                        continue
                print(f"  {mode} ...", flush=True)
                response = collect_extraction(
                    client,
                    case,
                    config.intern_model,
                    max(1, args.max_tokens),
                    thinking_mode,
                    folder,
                    args.timeout,
                    args.two_round,
                )
                result = score(case, response)
                row[mode] = result
                (folder / "result.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    f"    {result['elapsed_seconds']}s finish={result['finish_reason']} "
                    f"pass={result['automatic_pass']} chars={result['output_chars']} "
                    f"reasoning_chars={result['reasoning_chars']}",
                    flush=True,
                )
            report["results"].append(row)
            (args.output / f"{case['id']}.json").write_text(
                json.dumps(row, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            (args.output / "report.partial.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    finally:
        client.client.close()

    if report["results"]:
        report["summary"] = summarize(report["results"], args.modes)
    (args.output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report.get("summary", {}), ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
