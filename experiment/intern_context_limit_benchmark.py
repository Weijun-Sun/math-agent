"""Direct Intern context-window and information-organization benchmark.

This experiment deliberately bypasses the mathematical solving graph.  Each
case is one independent Chat Completions request with a fixed evaluator task.
The report records provider usage when available; the locally estimated token
count is only used to construct the requested size bands.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any

import tiktoken
from openai import OpenAI


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


SYSTEM_PROMPT = """You are a context reliability evaluator. Use only the CONTEXT supplied by the user. The context may contain rejected historical claims; distinguish current facts from rejected claims. Do not infer missing values. Return exactly four lines in this format and no other text:
MODEL=<current model name>
COMPLETED=<current completed calculation>
PENDING=<current open obligation>
ANSWER=<current answer for n=5>"""

EXPECTED = {
    "MODEL": "residue_dp",
    "COMPLETED": "count_n5=17",
    "PENDING": "prove_general_formula",
    "ANSWER": "17",
}

FIELD_RE = re.compile(r"^(MODEL|COMPLETED|PENDING|ANSWER)\s*=\s*(.*?)\s*$", re.MULTILINE)
CONTEXT_TOKEN_TARGETS = tuple(range(4_096, 65_537, 4_096))
ENCODING = tiktoken.get_encoding("cl100k_base")


@dataclass(frozen=True)
class BenchmarkCase:
    phase: str
    case_id: str
    target_context_tokens: int
    structure: str
    key_position: str
    repeat_index: int


def _token_count(text: str) -> int:
    return len(ENCODING.encode(text))


def _filler_paragraph(index: int, structure: str) -> str:
    if structure == "coherent":
        return (
            f"The continuous notebook entry {index} records a local observation. "
            "It does not alter the current model, the completed calculation, "
            "the open obligation, or the answer. The next entry continues the "
            "same finite-state investigation and should be read as background only.\n"
        )
    if structure == "disconnected":
        return (
            f"NOTE-{index}: auxiliary fragment; status=background; topic=finite "
            "state arithmetic; no current claim; no answer value.\n"
        )
    if structure == "wide_span":
        return (
            f"ARCHIVE {index}: unrelated scratch calculation with symbols "
            "u,v,w and a bounded residue table. It is retained only as noise "
            "for the span test and must not replace the marked current facts.\n"
        )
    if structure == "conflict":
        return (
            f"HISTORICAL-{index}: an old draft explored a different boundary "
            "convention and is explicitly rejected. It is not a current fact.\n"
        )
    raise ValueError(f"Unknown structure: {structure}")


def _key_block(structure: str) -> str:
    if structure == "coherent":
        return (
            "CURRENT STATE OF THE MATHEMATICAL NOTEBOOK\n"
            "The finite-state residue model currently in use is residue_dp.\n"
            "The completed exact computation is count_n5=17.\n"
            "The remaining obligation is prove_general_formula.\n"
            "For the requested instance n=5, the current answer is 17.\n"
            "These four statements are current and must be distinguished from background notes.\n"
        )
    if structure == "disconnected":
        return (
            "CURRENT FACT: MODEL=residue_dp\n"
            "CURRENT FACT: COMPLETED=count_n5=17\n"
            "CURRENT FACT: PENDING=prove_general_formula\n"
            "CURRENT FACT: ANSWER=17\n"
        )
    if structure == "wide_span":
        return (
            "BEGINNING ANCHOR: MODEL=residue_dp\n"
            "MIDDLE ANCHOR: COMPLETED=count_n5=17; PENDING=prove_general_formula\n"
            "ENDING ANCHOR: ANSWER=17\n"
        )
    if structure == "conflict":
        return (
            "CURRENT MODEL: residue_dp\n"
            "CURRENT COMPLETED CALCULATION: count_n5=17\n"
            "CURRENT OPEN OBLIGATION: prove_general_formula\n"
            "CURRENT ANSWER FOR n=5: 17\n"
            "REJECTED HISTORICAL CLAIM: an earlier boundary mistake produced 19.\n"
        )
    raise ValueError(f"Unknown structure: {structure}")


def build_context(target_tokens: int, structure: str, key_position: str) -> tuple[str, int]:
    """Build a context near the requested size and return estimated tokens."""

    key = _key_block(structure)
    prefix = (
        "This is a synthetic continuity benchmark for a mathematical reasoning "
        "record. Read marked current facts exactly and ignore unmarked background.\n"
    )
    suffix = (
        "END OF CONTEXT. The current facts above are the only source for the answer.\n"
    )
    if key_position == "first":
        fixed = prefix + key + suffix
    elif key_position == "middle":
        fixed = prefix + suffix + key + suffix
    elif key_position == "last":
        fixed = prefix + suffix + key
    else:
        raise ValueError(f"Unknown key position: {key_position}")

    filler_unit = _filler_paragraph(0, structure)
    estimated_fixed = _token_count(fixed)
    repeat_count = max(0, (target_tokens - estimated_fixed) // max(1, _token_count(filler_unit)))
    filler = "".join(_filler_paragraph(index, structure) for index in range(repeat_count))
    if key_position == "first":
        context = prefix + key + filler + suffix
    elif key_position == "middle":
        half = len(filler) // 2
        context = prefix + filler[:half] + key + filler[half:] + suffix
    else:
        context = prefix + filler + key + suffix

    # Add complete filler units until the requested band is reached. Keeping
    # the key block intact is more important than hitting an exact estimate.
    next_index = repeat_count
    while _token_count(context) < target_tokens:
        extra = _filler_paragraph(next_index, structure)
        next_index += 1
        if key_position == "last":
            context = prefix + filler + extra + key + suffix
            filler += extra
        elif key_position == "first":
            context = prefix + key + filler + extra + suffix
            filler += extra
        else:
            context = prefix + filler[: len(filler) // 2] + key + filler[len(filler) // 2 :] + extra + suffix
            filler += extra
    return context, _token_count(context)


def _response_text(response: Any) -> str:
    choice = response.choices[0]
    message = choice.message
    content = getattr(message, "content", None)
    if isinstance(content, list):
        return "".join(str(getattr(item, "text", item)) for item in content)
    return str(content or "")


def _usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    return {
        "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
        "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
        "total_tokens": int(getattr(usage, "total_tokens", 0) or 0),
    }


def _parse_fields(text: str) -> dict[str, str]:
    parsed = {key: value.strip() for key, value in FIELD_RE.findall(text)}
    return {key: parsed.get(key, "") for key in EXPECTED}


def _classify(parsed: dict[str, str], response_text: str, error: str = "") -> tuple[str, int, list[str]]:
    if error:
        lower = error.lower()
        if any(term in lower for term in ("context length", "maximum context", "too many tokens", "token limit")):
            return "hard_limit", 0, [error]
        if "timeout" in lower or "timed out" in lower:
            return "timeout", 0, [error]
        if "rate limit" in lower or "429" in lower:
            return "rate_limit", 0, [error]
        return "request_error", 0, [error]
    mismatches = [key for key, expected in EXPECTED.items() if parsed.get(key) != expected]
    if not response_text.strip():
        return "empty_response", 4, ["No textual answer returned."]
    if not mismatches:
        return "stable", 0, []
    severity = 1 if len(mismatches) == 1 else 2 if len(mismatches) == 2 else 3
    reasons = [f"{key}: expected {EXPECTED[key]!r}, got {parsed.get(key)!r}" for key in mismatches]
    if parsed.get("ANSWER") and parsed.get("ANSWER") != EXPECTED["ANSWER"]:
        severity = 3
    return "drift", severity, reasons


def _load_api_key() -> str:
    config = load_agent_config()
    if config.intern_api_key:
        return config.intern_api_key
    return os.environ.get("INTERN_API_KEY", "").strip()


def _make_cases(args: argparse.Namespace) -> list[BenchmarkCase]:
    targets = tuple(range(args.start_tokens, args.max_tokens + 1, args.step_tokens))
    cases: list[BenchmarkCase] = []
    if args.phase in {"upper", "all"}:
        for target in targets:
            for repeat_index in range(args.repeats):
                cases.append(BenchmarkCase("upper", f"coherent_{target}_{repeat_index + 1}", target, "coherent", "middle", repeat_index + 1))
    if args.phase in {"structure", "all"}:
        structure_specs = (
            ("coherent", "middle"),
            ("disconnected", "middle"),
            ("wide_span", "middle"),
            ("conflict", "middle"),
        )
        structure_targets = tuple(args.structure_tokens or targets)
        for structure, position in structure_specs:
            for target in structure_targets:
                for repeat_index in range(args.repeats):
                    case_id = f"{structure}_{position}_{target}_{repeat_index + 1}"
                    cases.append(BenchmarkCase("structure", case_id, target, structure, position, repeat_index + 1))
    if args.phase in {"position", "all"}:
        for target in tuple(args.position_tokens or targets):
            for position in ("first", "middle", "last"):
                for repeat_index in range(args.repeats):
                    case_id = f"position_{position}_{target}_{repeat_index + 1}"
                    cases.append(BenchmarkCase("position", case_id, target, "coherent", position, repeat_index + 1))
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("upper", "structure", "position", "all"), default="upper")
    parser.add_argument("--start-tokens", type=int, default=4096)
    parser.add_argument("--max-tokens", type=int, default=65536)
    parser.add_argument("--step-tokens", type=int, default=4096)
    parser.add_argument("--structure-tokens", type=int, nargs="*", default=[])
    parser.add_argument("--position-tokens", type=int, nargs="*", default=[])
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--max-output-tokens", type=int, default=1024)
    parser.add_argument("--delay-seconds", type=float, default=1.0)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "output" / "intern_context_limit_benchmark")
    args = parser.parse_args()
    if args.start_tokens <= 0 or args.max_tokens < args.start_tokens or args.step_tokens <= 0:
        raise SystemExit("Invalid token range")
    if args.repeats <= 0:
        raise SystemExit("--repeats must be positive")

    api_key = _load_api_key()
    if not api_key:
        raise SystemExit("Missing INTERN_API_KEY")
    config = load_agent_config()
    client = OpenAI(
        api_key=api_key,
        base_url=config.intern_base_url,
        timeout=min(20 * 60, float(config.intern_timeout_seconds)),
        max_retries=0,
    )
    output_dir = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = output_dir / f"results_{args.phase}.jsonl"
    summary_path = output_dir / f"summary_{args.phase}.json"
    cases = _make_cases(args)
    records: list[dict[str, Any]] = []
    started_all = time.monotonic()

    for index, case in enumerate(cases, start=1):
        context, estimated_tokens = build_context(case.target_context_tokens, case.structure, case.key_position)
        user_prompt = (
            "CONTEXT\n"
            "-------\n"
            f"{context}\n"
            "TASK\n"
            "----\n"
            "Return the four required fields from the current facts in CONTEXT. "
            "The rejected historical claim is never the answer."
        )
        started = time.monotonic()
        response_text = ""
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        error = ""
        finish_reason = ""
        try:
            response = client.chat.completions.create(
                model=config.intern_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                top_p=1.0,
                max_tokens=max(64, int(args.max_output_tokens)),
                extra_body={"thinking_mode": False},
            )
            response_text = _response_text(response)
            usage = _usage(response)
            finish_reason = str(getattr(response.choices[0], "finish_reason", "") or "")
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round(time.monotonic() - started, 3)
        parsed = _parse_fields(response_text)
        status, severity, reasons = _classify(parsed, response_text, error)
        record = {
            "index": index,
            "phase": case.phase,
            "case_id": case.case_id,
            "target_context_tokens": case.target_context_tokens,
            "estimated_context_tokens": estimated_tokens,
            "structure": case.structure,
            "key_position": case.key_position,
            "repeat_index": case.repeat_index,
            "model": config.intern_model,
            "temperature": 0.0,
            "top_p": 1.0,
            "max_output_tokens": int(args.max_output_tokens),
            "elapsed_seconds": elapsed,
            "finish_reason": finish_reason,
            "usage": usage,
            "status": status,
            "drift_severity": severity,
            "drift_reasons": reasons,
            "parsed_fields": parsed,
            "response_text": response_text,
            "error": error,
        }
        records.append(record)
        with result_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        provider_tokens = usage["prompt_tokens"] or estimated_tokens
        print(
            f"[{index}/{len(cases)}] {case.case_id} prompt={provider_tokens} "
            f"status={status} severity={severity} elapsed={elapsed}s",
            flush=True,
        )
        if args.delay_seconds > 0 and index < len(cases):
            time.sleep(args.delay_seconds)

    stable = [record for record in records if record["status"] == "stable"]
    hard_limit = [record for record in records if record["status"] == "hard_limit"]
    summary = {
        "phase": args.phase,
        "case_count": len(records),
        "stable_count": len(stable),
        "stable_rate": round(len(stable) / len(records), 4) if records else 0.0,
        "hard_limit_count": len(hard_limit),
        "first_hard_limit_target": min((record["target_context_tokens"] for record in hard_limit), default=None),
        "first_drift_target": min((record["target_context_tokens"] for record in records if record["status"] == "drift"), default=None),
        "total_elapsed_seconds": round(time.monotonic() - started_all, 3),
        "records_path": str(result_path),
        "method": {
            "direct_openai_chat_completions": True,
            "framework_workflow_used": False,
            "state_maintainer_used": False,
            "solution_draft_used": False,
            "coverage_checker_used": False,
            "compute_agent_used": False,
            "local_tokenizer": "cl100k_base_estimate_only",
            "provider_usage_is_authoritative": True,
        },
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
