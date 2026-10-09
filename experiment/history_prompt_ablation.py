"""Compare two history prompts on identical source records, without continuing a solve."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
import html
import json
from pathlib import Path
import random
import re
import statistics
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.history_modeling_only_ablation import load_checkpoints  # noqa: E402
from experiment.initial_modeling_workflow_ablation import save  # noqa: E402
from experiment.thinking_state_history_stream import collect, fingerprint  # noqa: E402
from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.agents.thinking.history_compression import (  # noqa: E402
    HISTORY_COMPRESSION_SYSTEM_PROMPT,
    build_compression_input,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import _estimate_message_tokens  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402

NEW_PROMPT = """你是数学求解过程压缩器。

你的唯一任务是将已有历史压缩成一段简短、连续的数学求解过程。
只保留与解题推进直接相关的内容：关键建模、主要公式、有效推导、工具结果、被否定的路线、当前结论和未完成步骤。

禁止重新解题、验证、纠错、补充新结论或提出新方法。
候选结论、失败尝试和工具失败必须保留原状态，不得改写为已确认结果。

按实际求解顺序组织内容，删除重复思考、反复尝试和无效叙述。

只输出 <history_summary>...</history_summary>。"""

PROMPTS = {"original": HISTORY_COMPRESSION_SYSTEM_PROMPT, "new": NEW_PROMPT}

CRITICAL_POINTS = {
    "AIME2025-I-13": [
        "2 diameters plus 25 random chords, 27 segments in total; distinct quadrant sampling",
        "Region formula R=1+n+I and linearity of expectation",
        "Assistant-derived diameter crossing probability p1=2/3",
        "Pair classification: disjoint, shared one quadrant, identical quadrant pair",
        "Assistant-derived p2=17/36 with class contributions 1/18, 1/3, 1/12",
        "No completed tool result or final expected region number in compressed input",
    ],
    "AIME2025-I-14": [
        "Five edge lengths AB=14, BC=7, CD=24, DE=13, EA=26 and angles B=E=60 degrees",
        "Minimize AX+BX+CX+DX+EX; AC=7sqrt(3), AD=13sqrt(3)",
        "Rotation attempts do not yet establish the five-point minimum; AX double counting noted",
        "Latest coordinate frame A=(0,0), B=(14,0), C=(10.5,7sqrt(3)/2)",
        "Convex branch D=(-117/14,169sqrt(3)/14) selected over other circle intersection",
        "E construction and numerical minimization are intended; no numerical minimum or tool result yet",
    ],
    "AIME2025-I-15": [
        "Count ordered positive triples in [1,729]^3 with cube sum divisible by 2187",
        "Preserve assistant claim: valuation 0 has 486 values, 486 distinct residues, frequency 1",
        "Valuation 1: 162 inputs, 18 residue values, frequency 9",
        "Valuation 2: 54 inputs, residues 729 and 1458, frequency 27",
        "Valuation at least 3: 27 inputs map to residue 0",
        "Frequency convolution is proposed but no full count or successful computation has been recorded",
    ],
    "AIME2025-II-13": [
        "x1=25/11, x(k+1)=(xk+1/xk-1)/3; target reduced numerator plus denominator mod 1000",
        "Reduced recurrence a(k+1)=(a^2-ab+b^2)/3, b(k+1)=ab and coprimality argument",
        "S1=36, S(k+1)=Sk^2/3 (36,432,62208), replacing unreduced square-only recurrence",
        "Sk=2^(2^k)*3^(2^(k-1)+1)",
        "Final recorded congruences: 0 modulo 8 and 123 modulo 125; never replace 123 by 13",
        "Assistant candidate 248 and intended code cross-check; no tool execution recorded",
    ],
    "AIME2025-II-14": [
        "Right triangle with BC=38 and AK=AL=BK=CL=KL=14",
        "b^2+c^2=1444, bc sqrt(3)=1248, bc=416sqrt(3)",
        "One coordinate case B=(26,0), C=(0,16sqrt(3)), K=(13,3sqrt(3)), L=(2,8sqrt(3))",
        "Assistant-derived area BKLC=104sqrt(3) via decomposition or shoelace",
        "First exact tool attempt failed due to forbidden subprocess; not a successful exact computation",
        "Later math-only numeric tool succeeded: distances 14 and 38, area/sqrt(3)=104.0",
    ],
    "AIME2025-I-11": [
        "Triangle wave period 4; y in [-1,1], x=34y^2 in [0,34]",
        "Rising piece 34t^2-t-4k=0, roots (1+-sqrt(1+544k))/68",
        "Falling piece 34u^2+u-(4k+2)=0, roots (-1+-sqrt(544k+273))/68",
        "Finite period range k=0..8 and distinct half-open interval conditions",
        "Recorded assistant sum (1+5sqrt(185))/68 and candidate a+b+c+d=259; code cross-check is still unexecuted",
        "Repeated promises to write code are not a completed code execution",
    ],
    "AIME2025-I-13-tool-errors": [
        "Defined quadrant-based random chords and the two probabilities p1 and p2",
        "First requested Monte Carlo N>=10^7 plus all 144 quadrant combinations",
        "First provider timeout: 202.228 seconds; late reply discarded",
        "Second requested Monte Carlo N=2e6 plus exact 144-case computation",
        "Second provider timeout: 86.807 seconds; late reply discarded",
        "Both tool operations failed; no probability estimates or exact rational results returned",
    ],
    "AIME2025-I-05": [
        "Permutations of digits 1..8 exactly once; divisibility by 22",
        "Last digit even; sums in odd and even positions both 18",
        "8 four-element subsets with sum 18, each complement has 2 even digits",
        "4!*2*3!=288 per subset and total 2304",
        "Actual tool returned N=2304, 8 subsets, all k=2 and N-2025=279",
        "Preserve successful tool evidence; do not describe this count as unexecuted or pending",
    ],
    "explicit_correction": [
        "G20 has 60 vertices",
        "Exact tool enumeration of G4 gives 27, scoped to G4 rather than full G20",
        "Old candidate 311 explicitly withdrawn",
        "fixed_order shortcut invalidated by legal path revisiting a column",
        "Full G20 count and complete interface coverage still unresolved",
        "Finite-state DP proposed, not implemented or run",
    ],
    "candidate_retention": [
        "Graph has 60 vertices",
        "Candidate 735 remains provisional; neither withdrawn nor established",
        "fixed_order shortcut rejected after a counterexample",
        "Full count has not been computed",
        "Complete boundary conditions still pending",
        "DP proposed but not executed; repeated promises collapsed",
    ],
}


def safe_prefix(path: str, min_rounds: int | None = None) -> list[dict]:
    data = json.loads((ROOT / path).read_text(encoding="utf-8"))
    prefix: list[dict] = []
    latest_safe: list[dict] | None = None
    pending: set[str] = set()
    rounds = 0
    for message in data["reasoning_messages"]:
        prefix.append(deepcopy(message))
        if message["role"] == "assistant":
            rounds += 1
            pending.update(call["id"] for call in message.get("tool_calls", []))
        elif message["role"] == "tool":
            pending.discard(message.get("tool_call_id"))
        if (len(prefix) >= 4 and message["role"] == "assistant"
                and message.get("content") and not message.get("tool_calls") and not pending):
            latest_safe = deepcopy(prefix)
            if min_rounds is not None and rounds >= min_rounds:
                return latest_safe
    if latest_safe is None:
        raise ValueError(f"No safe checkpoint: {path}")
    return latest_safe


def controlled_case(case_id: str, history: list[dict]) -> dict:
    return {
        "id": case_id,
        "kind": "controlled_status_fixture",
        "source": "explicitly recorded statements; no new computation expected",
        "messages": [
            {"role": "system", "content": "Reasoner"},
            {"role": "user", "content": "Count the specified paths in graph G_20."},
            *history,
            {"role": "assistant", "content": "Latest raw turn remains outside compression."},
        ],
    }


def cases() -> tuple[list[dict], list[dict]]:
    checkpoints, skipped = load_checkpoints()
    result = [{"id": case["id"], "kind": "real_trace", "source": case["source_path"],
               "messages": case["messages"]} for case in checkpoints]
    for case_id, path, rounds in (
        ("AIME2025-I-11", "output/10.8-V2/AIME2025-I-11.json", None),
        ("AIME2025-I-05", "output/10.8-V2/AIME2025-I-05.json", 4),
    ):
        result.append({"id": case_id, "kind": "real_trace", "source": path,
                       "messages": safe_prefix(path, rounds)})
    failure_path = "output/10.8-protocol-robustness-v4/AIME2025-I-13.json"
    failure_messages = json.loads((ROOT / failure_path).read_text(encoding="utf-8"))["reasoning_messages"]
    result.append({
        "id": "AIME2025-I-13-tool-errors", "kind": "real_trace", "source": failure_path + ": last four messages",
        "snapshot_note": "Stand-alone failure-record compression; dummy protected anchor is outside the input, not a production threshold test.",
        "messages": [*deepcopy(failure_messages[:2]), *deepcopy(failure_messages[-4:]),
                     {"role": "assistant", "content": "Protected anchor outside compression input."}],
    })
    result.append(controlled_case("explicit_correction", [
        {"role": "assistant", "content": "G_20 has 60 vertices. I proposed the fixed_order shortcut and reported candidate_answer=311; I still need to establish the shortcut."},
        {"role": "tool", "tool_call_id": "recorded_small_case", "content": "EXACT_OUTPUT: complete enumeration for G_4 gives count=27; a listed legal path revisits a column. No G_20 computation was performed."},
        {"role": "assistant", "content": "Correction: the fixed_order shortcut is invalid because the G_4 counterexample revisits a column. Retract the claim that G_20 has 311 paths and withdraw candidate_answer=311. The only confirmed count is G_4=27, from complete tool enumeration; 27 is not an answer candidate for G_20. G_20 still has 60 vertices. The full G_20 count and coverage of interface states remain unresolved. The bottleneck is complete interface coverage. I propose finite-state DP next; it has not been implemented or run."},
    ]))
    result.append(controlled_case("candidate_retention", [
        {"role": "assistant", "content": "The graph has 60 vertices. Candidate_answer=735 is provisional, not established. The fixed_order shortcut was rejected after a counterexample. The full count is pending. I propose finite-state DP, including all boundary conditions."},
        *[{"role": "assistant", "content": "I intend to call the tool and implement finite-state DP, but I have not issued a tool call or run code."} for _ in range(10)],
        {"role": "assistant", "content": "No code, tool call, execution result, new count, candidate withdrawal, or replacement has occurred. The existing candidate remains provisional. We still need the full count and complete boundary conditions."},
    ]))
    for case in result:
        case["input"] = build_compression_input(case["messages"])
        case["source_tokens_estimated"] = _estimate_message_tokens(case["messages"][2:-1])
        case["source_characters"] = sum(len(str(m.get("content") or "")) for m in case["messages"][2:-1])
    return result, skipped


def run_one(case: dict, arm: str, repeat: int, output: Path) -> dict:
    config = load_agent_config()
    folder = output / arm / f"{case['id']}_r{repeat}"
    folder.mkdir(parents=True, exist_ok=True)
    request = {
        "model": config.intern_model,
        "messages": [{"role": "system", "content": PROMPTS[arm]},
                     {"role": "user", "content": case["input"]}],
        "temperature": config.history_compression_temperature,
        "max_tokens": config.history_compression_max_tokens,
        "extra_body": {"thinking_mode": config.history_compression_thinking_mode},
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    save(folder / "request.json", request)
    client = InternChatClient(
        api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=config.intern_model, timeout=config.history_compression_timeout_seconds,
        max_retries=0, timeout_retries=0,
    )
    try:
        response = collect(client, request, folder, config.history_compression_timeout_seconds)
    finally:
        client.client.close()
    save(folder / "response.json", response)
    (folder / "summary.txt").write_text(response["content"], encoding="utf-8")
    return response_metrics(case, arm, repeat, response, folder)


def response_metrics(case: dict, arm: str, repeat: int, response: dict, folder: Path) -> dict:
    content = response["content"].strip()
    wrapper = re.fullmatch(r"<history_summary>[\s\S]*</history_summary>", content)
    if wrapper:
        plain = html.unescape(re.sub(r"</?item>", "", content[17:-18])).strip()
    else:
        plain = content
    tokens = _estimate_message_tokens([{"role": "assistant", "content": content}])
    return {
        "case": case["id"], "kind": case["kind"], "arm": arm, "repeat": repeat,
        "source_tokens_estimated": case["source_tokens_estimated"],
        "source_characters": case["source_characters"],
        "output_tokens_estimated": tokens, "output_characters": len(content),
        "summary_text": plain,
        "output_path": str((folder / "response.json").relative_to(ROOT)),
        "wrapper_only": bool(wrapper),
        "within_4000_characters": len(content) <= 4000,
        "shorter_than_source": len(content) < case["source_characters"],
        "completed": not response["error"] and response["finish_reason"] == "stop" and bool(content),
        **{k: v for k, v in response.items() if k not in ("content", "reasoning_content")},
        "reasoning_characters": len(response["reasoning_content"]),
    }


def aggregate(rows: list[dict]) -> dict:
    result: dict[str, Any] = {}
    for arm in PROMPTS:
        group = [row for row in rows if row["arm"] == arm]
        if not group:
            continue
        real = [row for row in group if row["kind"] == "real_trace"]
        result[arm] = {
            "requests": len(group), "completed": sum(row["completed"] for row in group),
            "wrapper_only": sum(row["wrapper_only"] for row in group),
            "truncated": sum(row["finish_reason"] in ("length", "token_limit") for row in group),
            "mean_elapsed_seconds": round(statistics.mean(row["elapsed_seconds"] for row in group), 3),
            "median_elapsed_seconds": round(statistics.median(row["elapsed_seconds"] for row in group), 3),
            "mean_real_output_characters": round(statistics.mean(row["output_characters"] for row in real), 1) if real else None,
            "mean_real_output_tokens_estimated": round(statistics.mean(row["output_tokens_estimated"] for row in real), 1) if real else None,
            "real_output_to_source_char_ratio": round(sum(row["output_characters"] for row in real) / sum(row["source_characters"] for row in real), 4) if real else None,
            "completion_tokens": sum((row["usage"] or {}).get("completion_tokens", 0) for row in group),
            "over_4000_characters": sum(not row["within_4000_characters"] for row in group),
            "semantic_review_required": True,
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "output/history_prompt_ablation_20261009")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    before = fingerprint()
    if args.report_only:
        report = json.loads((output / "report.json").read_text(encoding="utf-8"))
        report["semantic_rubric"] = CRITICAL_POINTS
        report["results"] = []
        for entry in report["cases"]:
            case = json.loads((output / "fixtures" / f"{entry['id']}.json").read_text(encoding="utf-8"))
            for arm in PROMPTS:
                for repeat in range(1, report["repeats"] + 1):
                    folder = output / arm / f"{case['id']}_r{repeat}"
                    path = folder / "response.json"
                    if path.exists():
                        response = json.loads(path.read_text(encoding="utf-8"))
                        report["results"].append(response_metrics(case, arm, repeat, response, folder))
        report["summary"] = aggregate(report["results"])
        report["report_rebuilt_from_saved_responses"] = True
        report["production_scope_note"] = "Experiment edits and generated artifacts confined to experiment/ and output/; report reconstruction does not call APIs."
        save(output / "report.json", report)
        print(json.dumps(report["summary"], ensure_ascii=True, indent=2))
        return
    selected, skipped = cases()
    config = load_agent_config()
    for case in selected:
        save(output / "fixtures" / f"{case['id']}.json", case)
        history = case["messages"][2:-1]
        (output / "fixtures" / f"{case['id']}.txt").write_text(
            "\n\n".join(f"[{i + 1}: {message['role']}]\n" + json.dumps(message, ensure_ascii=False)
                           for i, message in enumerate(history)), encoding="utf-8",
        )
    report = {
        "experiment": "history_compression_prompt_only_ablation", "prompts": PROMPTS,
        "thinking_mode": config.history_compression_thinking_mode,
        "temperature": config.history_compression_temperature,
        "max_tokens": config.history_compression_max_tokens,
        "timeout_seconds": config.history_compression_timeout_seconds,
        "stream": True, "repeats": args.repeats, "workers": args.workers,
        "inputs": "production messages[2:-1]; no gold answers or later turns supplied",
        "semantic_rubric": CRITICAL_POINTS,
        "semantic_scoring": "Each of six source facts is manually assessed; unsupported additions, altered numbers, attribution and status changes are audited separately. No mathematical correctness judgments.",
        "skipped": skipped,
        "cases": [{k: c[k] for k in ("id", "kind", "source", "source_tokens_estimated", "source_characters")} for c in selected],
        "results": [],
    }
    save(output / "report.json", report)
    if args.dry_run:
        print(json.dumps({k: v for k, v in report.items() if k != "prompts"}, ensure_ascii=True, indent=2))
        return
    jobs = [(case, arm, repeat) for repeat in range(1, args.repeats + 1)
            for case in selected for arm in PROMPTS]
    random.Random(20261009).shuffle(jobs)
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        pending = [pool.submit(run_one, c, a, r, output) for c, a, r in jobs]
        for future in as_completed(pending):
            row = future.result()
            report["results"].append(row)
            report["summary"] = aggregate(report["results"])
            save(output / "report.json", report)
            print(json.dumps({"event": "completed", **{k: row[k] for k in (
                "case", "arm", "repeat", "completed", "finish_reason", "elapsed_seconds", "output_characters",
            )}}, ensure_ascii=True), flush=True)
    report["results"].sort(key=lambda row: (row["case"], row["repeat"], row["arm"]))
    report["production_files_unchanged"] = before == fingerprint()
    save(output / "frozen_components_check.json", {"unchanged": before == fingerprint()})
    save(output / "report.json", report)
    print(json.dumps(report["summary"], ensure_ascii=True, indent=2), flush=True)


if __name__ == "__main__":
    main()
