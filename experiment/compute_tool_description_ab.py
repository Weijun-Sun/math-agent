"""A/B test ComputeAgent tool descriptions on a real continuation round."""

from __future__ import annotations

from copy import deepcopy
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
from math_agent.agent_algorithms.config import load_agent_config  # noqa: E402


SOURCE_EVENTS = (
    PROJECT_ROOT
    / "output"
    / "eval_112_repair_first_no_action_type"
    / "0.events.jsonl"
)
REQUEST_MAX_TOKENS = 7168
OUTPUT_DIR = (
    PROJECT_ROOT
    / "output"
    / f"compute_tool_description_ab_first_question_{REQUEST_MAX_TOKENS}"
)


GENERAL_USAGE_DESCRIPTION = """
Execute a bounded and verifiable Python-based mathematical computation for a local subproblem during mathematical reasoning.

IMPORTANT:
This tool does NOT replace mathematical reasoning or proof. Its output is computational evidence only. A successful computation does not automatically prove a general theorem. The caller must interpret the result and integrate it into the proof.

GENERAL USAGE PRINCIPLE

ComputeAgent is a general computational tool for mathematical reasoning.

It may be used at any stage of solving a mathematical problem - including exploration, conjecture formation, proof development, verification, exact computation, enumeration, dynamic programming, search, and final calculation - whenever there is a useful finite computational subproblem that can be executed and checked reliably.

Do NOT decide whether to use this tool based on whether the original problem is classified as a "proof problem", "calculation problem", "combinatorics problem", or any other problem type.

The relevant question is:

Is there a finite, executable computation that can materially reduce uncertainty, test a mathematical idea, verify a difficult step, discover useful structure, or advance the current solution?

If yes, ComputeAgent may be used.

Appropriate uses include, but are not limited to:

- exploring small cases to discover patterns or candidate formulas;
- searching for counterexamples to tentative claims;
- testing conjectures before investing further reasoning effort;
- identifying extremal configurations or structural regularities;
- comparing competing hypotheses, constructions, or bounds;
- checking difficult arithmetic or intermediate calculations inside a proof;
- verifying exceptional, boundary, or finite residual cases;
- performing exhaustive finite enumeration;
- solving finite dynamic programs;
- performing graph or state-space search;
- computing recurrences, exact sums, modular values, or rational quantities;
- validating a proposed construction;
- generating computational evidence that helps decide what the Reasoner should attempt next;
- assisting the exploration of a proof even when the final result itself requires a non-computational general argument.

ComputeAgent during proof problems

Proof problems are NOT excluded.

Computation may support a proof by discovering conjectures, rejecting false lemmas, examining extremal examples, checking finite cases, testing structural hypotheses, or verifying error-prone intermediate steps.

However, finite computational evidence must not be silently promoted into a general mathematical proof.

For example:

- verifying a statement for n <= 20 may support a conjecture but does not prove it for all n;
- finding no counterexample in a bounded search does not establish a universal theorem;
- numerical agreement with a formula does not replace the derivation of that formula.

The Reasoner remains responsible for interpreting computational evidence and supplying any general proof that the original problem requires.

Use during exploration

ComputeAgent may be invoked proactively, before a complete solution strategy is known.

If the Reasoner reaches uncertainty, repeated speculative reasoning, competing hypotheses, or an exploration bottleneck, a bounded computation may be used to obtain concrete evidence and guide the next reasoning step.

Do not wait until the final numerical step before using the tool.

Use during computational solution steps

When the problem or an intermediate argument naturally reduces to finite enumeration, dynamic programming, exhaustive search, recurrence evaluation, modular computation, graph search, or another algorithmic computation, ComputeAgent may directly carry out that subproblem.

When not to use it

Do not use ComputeAgent when there is no meaningful computational subproblem.

Avoid calling it only when:

- the proposed computation does not help resolve any current uncertainty or obligation;
- the requested task is not finitely or operationally specified;
- execution would merely reproduce trivial arithmetic with no reliability benefit;
- the caller is attempting to replace a required general proof with finite experimental evidence.

The restriction is therefore on misusing computational evidence, not on the mathematical category or stage of the problem.

The caller must provide one precise finite task. Include the original problem, the local computation, relevant current reasoning, and any exactness, boundary, verification, or output constraints. Do not send an open-ended request to solve the entire proof.
""".strip()


def load_real_round_messages(round_number: int = 2) -> list[dict[str, Any]]:
    with SOURCE_EVENTS.open(encoding="utf-8") as handle:
        for line in handle:
            event = json.loads(line)
            if event.get("event_type") != "reason_round_completed":
                continue
            content = event.get("content", {}).get("content", {})
            if int(content.get("round") or 0) != round_number:
                continue
            messages = content.get("request_messages")
            if isinstance(messages, list) and messages:
                return messages
    raise RuntimeError(f"Round {round_number} messages were not found in {SOURCE_EVENTS}")


def tool_for_variant(variant: str) -> dict[str, Any]:
    tool = deepcopy(COMPUTE_AGENT_TOOL)
    if variant == "new":
        tool["function"]["description"] = GENERAL_USAGE_DESCRIPTION
    return tool


def decode_calls(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decoded: list[dict[str, Any]] = []
    for call in calls:
        function = call.get("function") if isinstance(call, dict) else None
        function = function if isinstance(function, dict) else {}
        raw_arguments = function.get("arguments", "")
        try:
            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
        except (TypeError, ValueError, json.JSONDecodeError):
            arguments = {"_raw": str(raw_arguments)}
        decoded.append(
            {
                "id": str(call.get("id") or ""),
                "name": str(function.get("name") or ""),
                "arguments": arguments,
            }
        )
    return decoded


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    result_path = OUTPUT_DIR / "results.jsonl"
    event_path = OUTPUT_DIR / "api.events.jsonl"
    result_path.write_text("", encoding="utf-8")
    event_path.write_text("", encoding="utf-8")

    active = {"variant": "", "trial": 0}

    def on_event(event_type: str, content: dict[str, Any]) -> None:
        event = {
            "variant": active["variant"],
            "trial": active["trial"],
            "event_type": event_type,
            "observed_at": time.time(),
            "content": content,
        }
        with event_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

    config = load_agent_config()
    client = InternChatClient(
        api_key=config.intern_api_key,
        base_url=config.intern_base_url,
        model=config.intern_model,
        timeout=config.intern_timeout_seconds,
        max_retries=config.intern_max_retries,
        event_callback=on_event,
    )
    messages = load_real_round_messages()
    variants = [("old", 1), ("new", 1)]
    records: list[dict[str, Any]] = []

    for variant, trial in variants:
        active.update(variant=variant, trial=trial)
        print(f"START variant={variant} trial={trial}", flush=True)
        started = time.perf_counter()
        try:
            raw_response = client.chat(
                messages=messages,
                temperature=float(config.reasoner_temperature),
                max_tokens=REQUEST_MAX_TOKENS,
                thinking_mode=bool(config.reasoner_thinking_mode),
                tools=[tool_for_variant(variant)],
                tool_choice="auto",
                request_label=f"compute_description_ab_{variant}_{trial}",
            )
            response = normalize_model_response(raw_response)
            calls = decode_calls(list(response.tool_calls or []))
            record = {
                "variant": variant,
                "trial": trial,
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "finish_reason": response.finish_reason,
                "called_compute_agent": any(call["name"] == "compute_agent" for call in calls),
                "tool_calls": calls,
                "content": str(response.content or ""),
                "error": "",
            }
        except Exception as exc:  # noqa: BLE001
            record = {
                "variant": variant,
                "trial": trial,
                "elapsed_seconds": round(time.perf_counter() - started, 3),
                "finish_reason": "",
                "called_compute_agent": False,
                "tool_calls": [],
                "content": "",
                "error": f"{type(exc).__name__}: {exc}",
            }
        records.append(record)
        with result_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            f"DONE variant={variant} trial={trial} "
            f"elapsed={record['elapsed_seconds']} finish={record['finish_reason']} "
            f"called={record['called_compute_agent']} error={record['error']}",
            flush=True,
        )

    print("SUMMARY", flush=True)
    for variant in ("old", "new"):
        subset = [record for record in records if record["variant"] == variant]
        print(
            f"{variant}: calls={sum(record['called_compute_agent'] for record in subset)}/{len(subset)} "
            f"avg_seconds={sum(record['elapsed_seconds'] for record in subset) / len(subset):.3f}",
            flush=True,
        )
    print(f"RESULTS {result_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
