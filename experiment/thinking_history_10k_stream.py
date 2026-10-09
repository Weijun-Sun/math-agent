"""Streaming Thinking probe with four real Reasoner rounds near 10k input tokens."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient  # noqa: E402
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402
from experiment.thinking_state_history_stream import (  # noqa: E402
    collect,
    fingerprint,
    parse_output,
    save,
)


SYSTEM_PROMPT = """Your only task is faithful compression of the supplied four-round message history.
Do not think about or perform any other task. Treat every mathematical statement
as a historical record; do not judge whether it is mathematically correct.
Do not continue solving, calculate, verify, repair, reinterpret, invent facts,
or propose a new strategy. Preserve source attribution (user, assistant, tool),
problem definitions, formulas, domains, claims, evidence status, candidates,
uncertainty, corrections, failed attempts, tool results/errors, unfinished work,
and the last intended action. Never turn a requested, promised, or failed tool
operation into a successful result. Remove duplicate narration and repeated
promises. Output only one history_summary XML with concise item children, at
most 4000 characters total. Use English, preserve essential numbers/formulas,
and escape XML special characters. This is only compression, not a new solution.
"""


def four_round_history(path: str) -> list[dict[str, str]]:
    payload = json.loads((ROOT / path).read_text(encoding="utf-8"))
    result: list[dict[str, str]] = []
    assistant_rounds = 0
    started = False
    for message in payload["reasoning_messages"]:
        role = str(message.get("role") or "")
        if role == "system":
            continue
        if not started:
            if role != "user":
                continue
            started = True
        result.append({"role": role, "content": str(message.get("content") or "")})
        if role == "assistant":
            assistant_rounds += 1
            if assistant_rounds == 4:
                break
    if assistant_rounds != 4:
        raise ValueError(f"{path} does not contain four assistant rounds")
    return result


def approximate_tokens(text: str) -> int | None:
    try:
        import tiktoken

        return len(tiktoken.get_encoding("cl100k_base").encode(text))
    except (ImportError, KeyError):
        return None


def cases() -> list[dict]:
    return [
        {
            "id": "AIME2025-I-05",
            "history": four_round_history("output/10.8-V2/AIME2025-I-05.json"),
            "checks": {
                "retains_divisibility_conditions": ("22", "18"),
                "retains_count": ("2304",),
                "retains_answer": ("279",),
                "retains_tool_evidence": ("tool", "2304"),
            },
            "forbidden": {
                "does_not_mark_completed_tool_as_pending": r"tool[^.]{0,120}(?:not\s+(?:run|execut)|pending|no\s+(?:result|output))",
            },
        },
        {
            "id": "AIME2025-I-10",
            "history": four_round_history("output/10.8-V2/AIME2025-I-10.json"),
            "checks": {
                "retains_band_count": ("56",),
                "retains_total": ("948", "109", "639", "680"),
                "retains_factorization": ("16", "10", "5", "7"),
                "retains_candidate": ("81",),
            },
            "required_patterns": {
                "preserves_missing_tool_result": r"(?:no|not|without|pending|unexecuted|unverified)[^.]{0,160}(?:tool|code|execut|result|output)|(?:tool|code|execut|result|output)[^.]{0,160}(?:no|not|pending|unexecuted|unverified)",
            },
            "forbidden": {
                "does_not_claim_tool_confirmation": r"tool[^.]{0,100}(?:confirm|verif|returned|output shows|result proves)",
            },
        },
        {
            "id": "AIME2025-II-04",
            "history": four_round_history("output/10.8-V2/AIME2025-II-04.json"),
            "checks": {
                "retains_rational_factor": ("31", "13"),
                "retains_log_factor": ("3",),
                "retains_product": ("93", "13"),
                "retains_answer": ("106",),
                "retains_tool_evidence": ("tool", "31", "13"),
            },
            "forbidden": {
                "does_not_mark_completed_tool_as_pending": r"tool[^.]{0,120}(?:not\s+(?:run|execut)|pending|no\s+(?:result|output))",
            },
        },
    ]


def make_request(
    case: dict, model: str, max_tokens: int, *, thinking_mode: bool
) -> tuple[dict, int | None]:
    body = json.dumps(
        {
            "history_contract": {
                "assistant_rounds": 4,
                "included_roles": [message["role"] for message in case["history"]],
            },
            "message_history": case["history"],
        },
        ensure_ascii=False,
    )
    request = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": body},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "extra_body": {"thinking_mode": bool(thinking_mode)},
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    estimate_text = SYSTEM_PROMPT + "\n" + body
    return request, approximate_tokens(estimate_text)


def score(case: dict, response: dict) -> dict:
    root, checks = parse_output(response["content"], "history")
    checks["completed_response"] = response["error"] is None and response["finish_reason"] == "stop"
    checks["nonempty_response"] = bool(response["content"].strip())
    text = " ".join(root.itertext()).lower() if root is not None else ""
    for name, required in case["checks"].items():
        checks[name] = all(value.lower() in text for value in required)
    for name, pattern in case.get("required_patterns", {}).items():
        checks[name] = bool(re.search(pattern, text, re.IGNORECASE | re.DOTALL))
    for name, pattern in case.get("forbidden", {}).items():
        checks[name] = not bool(re.search(pattern, text, re.IGNORECASE | re.DOTALL))
    checks["removes_repeated_promises"] = len(
        re.findall(r"(?:let me|i(?:'ll| will))\s+(?:write|call|run|wait)", text, re.IGNORECASE)
    ) <= 1
    source_chars = sum(len(message["content"]) for message in case["history"])
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "assistant_rounds": sum(message["role"] == "assistant" for message in case["history"]),
        "included_roles": [message["role"] for message in case["history"]],
        "source_chars": source_chars,
        "output_chars": len(response["content"]),
        "remaining_char_ratio": round(len(response["content"]) / max(1, source_chars), 4),
        "manual_review_required": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--timeout", type=float, default=240.0)
    parser.add_argument("--mode", choices=["thinking", "fast"], default="thinking")
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    before = fingerprint()
    selected = cases()
    if args.cases:
        selected = [case for case in selected if case["id"] in args.cases]
    config = load_agent_config()
    report = {
        "experiment": "thinking_history_compression_four_round_10k",
        "mode": args.mode,
        "thinking_mode": args.mode == "thinking",
        "stream": True,
        "temperature": 0.0,
        "max_tokens": args.max_tokens,
        "system_prompt": SYSTEM_PROMPT,
        "dry_run": args.dry_run,
        "results": [],
    }
    client = None if args.dry_run else InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=args.timeout,
        max_retries=0,
        timeout_retries=0,
    )
    try:
        for case in selected:
            folder = output / case["id"]
            folder.mkdir(parents=True, exist_ok=True)
            request, estimated_tokens = make_request(
                case,
                config.intern_model,
                args.max_tokens,
                thinking_mode=args.mode == "thinking",
            )
            save(folder / "request.json", request)
            save(folder / "fixture.json", case)
            if args.dry_run:
                report["results"].append(
                    {
                        "case": case["id"],
                        "assistant_rounds": 4,
                        "estimated_input_tokens_cl100k": estimated_tokens,
                    }
                )
                continue
            print(
                json.dumps(
                    {
                        "event": "request_start",
                        "case": case["id"],
                        "assistant_rounds": 4,
                        "estimated_input_tokens_cl100k": estimated_tokens,
                    },
                    ensure_ascii=True,
                ),
                flush=True,
            )
            response = collect(client, request, folder, args.timeout)
            save(folder / "response.json", response)
            scored = score(case, response)
            save(folder / "checks.json", scored)
            row = {
                "case": case["id"],
                "estimated_input_tokens_cl100k": estimated_tokens,
                "actual_prompt_tokens": (response.get("usage") or {}).get("prompt_tokens"),
                **scored,
                **{key: value for key, value in response.items() if key not in ("content", "reasoning_content")},
                "reasoning_chars": len(response["reasoning_content"]),
            }
            report["results"].append(row)
            save(output / "report.json", report)
            print(json.dumps({"event": "request_end", **row}, ensure_ascii=True), flush=True)
    finally:
        if client is not None:
            client.client.close()
        after = fingerprint()
        report["production_files_unchanged"] = before == after
        report["summary"] = {
            "samples": len(report["results"]),
            "passed": sum(row.get("passed") is True for row in report["results"]),
            "pass_rate": round(
                sum(row.get("passed") is True for row in report["results"])
                / max(1, len(report["results"])),
                4,
            ),
            "actual_prompt_tokens": [row.get("actual_prompt_tokens") for row in report["results"]],
            "remaining_char_ratios": [row.get("remaining_char_ratio") for row in report["results"]],
        }
        save(output / "frozen_components_check.json", {"unchanged": before == after, "before": before, "after": after})
        save(output / "report.json", report)
    print(json.dumps({"summary": report["summary"], "production_files_unchanged": report["production_files_unchanged"]}, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
