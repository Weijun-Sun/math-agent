"""Execute saved planner steps sequentially with a real Intern solver LLM.

This is an isolated experiment. It does not call or modify the production
OpenAI-Math workflow, router, verifier, or SolveState.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.openai_math.reasoning import conversation
from math_agent.schemas.model_response_adapter import normalize_model_response


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")


STEP_SOLVER_PROMPT = r"""
你是数学局部步骤求解器。

你只求解用户指定的当前 Step，不重新规划整道题，不跳到后续 Step。
原始题目用于保留数学条件；候选路径用于理解步骤位置；已完成步骤的结果可以直接作为已知事实使用。

必须针对当前 Step 得到一个明确、可供下一步复用的局部结果。结果中保留必要公式、条件和关键依据，但不要展开无关内容。

如果当前 Step 能够完成，调用 submit_step_result，status 填 success，result 填局部结果。
如果当前 Step 因缺少前置结论、路径错误或信息不足而无法可靠完成，调用 submit_step_result，status 填 blocked，result 简洁说明阻塞原因。

不得求解其他 Step，不得输出最终答案整理文本，不得输出自然语言 content。必须且只能调用一次 submit_step_result。
""".strip()


SUBMIT_STEP_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_step_result",
        "description": "Submit the reusable mathematical result of exactly the current planned step.",
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": "The concise local conclusion, with necessary formulas, conditions, or key justification for the next step.",
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "blocked"],
                    "description": "Use success when the current step is complete; use blocked when it cannot be completed reliably.",
                },
            },
            "required": ["result", "status"],
            "additionalProperties": False,
        },
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Real API loop over saved planner steps")
    parser.add_argument(
        "--plans",
        type=Path,
        default=ROOT / "outputs" / "step_planner_real_api_16000.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "planned_solver_loop_real_api.json",
    )
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--case", action="append", type=int, default=[])
    return parser.parse_args()


def _step_lines(steps: list[dict[str, Any]]) -> str:
    return "\n".join(f"Step {index}：{step['goal']}" for index, step in enumerate(steps, start=1))


def _solver_user_prompt(
    *,
    problem: str,
    steps: list[dict[str, Any]],
    current_index: int,
    completed: list[dict[str, Any]],
    recent_messages: list[dict[str, Any]] | None = None,
) -> str:
    current = steps[current_index]
    compact_completed = [
        {
            "step_id": item["step_id"],
            "goal": item["goal"],
            "result": item["result"],
        }
        for item in completed
    ]
    return (
        f"原始题目：\n{problem}\n\n"
        f"候选求解路径：\n{_step_lines(steps)}\n\n"
        f"当前 Step：\n{current['step_id']}：{current['goal']}\n\n"
        "已完成且可复用的步骤结果：\n"
        f"{json.dumps(compact_completed, ensure_ascii=False)}\n\n"
        "R_recent native messages:\n"
        f"{json.dumps(conversation.recent_native_messages(recent_messages or []), ensure_ascii=False)}\n\n"
        "只完成当前 Step，然后调用 submit_step_result。"
    )


def _response_record(response: Any) -> dict[str, Any]:
    choice = response.choices[0]
    message = choice.message
    usage = getattr(response, "usage", None)
    return {
        "id": getattr(response, "id", ""),
        "model": getattr(response, "model", ""),
        "finish_reason": choice.finish_reason,
        "content": message.content,
        "tool_calls": [
            {
                "id": call.id,
                "name": call.function.name,
                "arguments": call.function.arguments,
            }
            for call in (message.tool_calls or [])
        ],
        "usage": usage.model_dump() if usage is not None and hasattr(usage, "model_dump") else str(usage or ""),
    }


def _parse_step_result(raw: dict[str, Any]) -> dict[str, str]:
    calls = raw.get("tool_calls", [])
    if len(calls) != 1 or calls[0].get("name") != "submit_step_result":
        raise RuntimeError(f"expected one submit_step_result call, received {len(calls)}")
    arguments = json.loads(calls[0]["arguments"])
    result = str(arguments.get("result") or "").strip()
    status = str(arguments.get("status") or "").strip().lower()
    if not result:
        raise RuntimeError("submit_step_result.result is empty")
    if status not in {"success", "blocked"}:
        raise RuntimeError(f"invalid step status: {status}")
    return {"result": result, "status": status}


def main() -> int:
    args = parse_args()
    plan_records = json.loads(args.plans.read_text(encoding="utf-8"))
    selected = set(args.case)
    if selected:
        plan_records = [record for record in plan_records if int(record.get("case", 0)) in selected]

    client = InternChatClient(timeout=180, max_retries=1)
    model = os.environ.get("INTERN_MODEL") or os.environ.get("INTERN_OPENAI_MODEL") or client.model
    experiment: list[dict[str, Any]] = []

    for plan_record in plan_records:
        case_number = int(plan_record["case"])
        problem = str(plan_record["problem"])
        steps = list((plan_record.get("parsed") or {}).get("steps") or [])
        case_result: dict[str, Any] = {
            "case": case_number,
            "source": plan_record.get("source", ""),
            "problem": problem,
            "plan": steps,
            "rounds": [],
            "completed_steps": [],
            "stopped_reason": "",
        }
        completed: list[dict[str, Any]] = []
        native_history: list[dict[str, Any]] = []
        print(f"\n========== CASE {case_number} START ({len(steps)} steps) ==========", flush=True)

        for current_index, step in enumerate(steps):
            user_prompt = _solver_user_prompt(
                problem=problem,
                steps=steps,
                current_index=current_index,
                completed=completed,
                recent_messages=native_history,
            )
            request_messages = [
                {"role": "system", "content": STEP_SOLVER_PROMPT},
                *native_history,
                {"role": "user", "content": user_prompt},
            ]
            request = {
                "model": model,
                "messages": request_messages,
                "tools": [SUBMIT_STEP_RESULT_TOOL],
                "tool_choice": "required",
                "temperature": 0,
                "max_tokens": args.max_tokens,
                "stream": False,
            }
            print(f"\n--- CASE {case_number} {step['step_id']} REQUEST ---", flush=True)
            print(json.dumps(request, ensure_ascii=False, indent=2), flush=True)
            round_record: dict[str, Any] = {
                "step_id": step["step_id"],
                "goal": step["goal"],
                "request": request,
            }
            started = time.perf_counter()
            raw: dict[str, Any] | None = None
            try:
                response = client.chat(
                    model=model,
                    messages=request_messages,
                    tools=request["tools"],
                    tool_choice="required",
                    temperature=0,
                    max_tokens=args.max_tokens,
                    stream=False,
                )
                elapsed = round(time.perf_counter() - started, 3)
                raw = _response_record(response)
                round_record["response"] = raw
                parsed = _parse_step_result(raw)
                normalized = normalize_model_response(response)
                native_history = conversation.append_turn(
                    native_history,
                    user_content=json.dumps(
                        {
                            "step_id": step["step_id"],
                            "goal": step["goal"],
                        },
                        ensure_ascii=False,
                    ),
                    response=normalized,
                    max_messages=6,
                    max_chars=256 * 1024,
                )
                native_history = conversation.append_tool_results(
                    native_history,
                    [
                        {
                            "request_id": raw["tool_calls"][0]["id"],
                            "tool_name": "submit_step_result",
                            "status": "success",
                            "result": parsed["result"],
                        }
                    ],
                    max_messages=6,
                    max_chars=256 * 1024,
                )
                round_record.update({"elapsed_seconds": elapsed, "response": raw, "parsed": parsed})
                print(f"--- CASE {case_number} {step['step_id']} RESPONSE ({elapsed}s) ---", flush=True)
                print(json.dumps({"response": raw, "parsed": parsed}, ensure_ascii=False, indent=2), flush=True)
                if parsed["status"] == "blocked":
                    case_result["stopped_reason"] = f"blocked:{step['step_id']}"
                    case_result["rounds"].append(round_record)
                    break
                completed.append(
                    {
                        "step_id": step["step_id"],
                        "goal": step["goal"],
                        "result": parsed["result"],
                        "status": "success",
                    }
                )
            except Exception as exc:
                elapsed = round(time.perf_counter() - started, 3)
                round_record.update(
                    {
                        "elapsed_seconds": elapsed,
                        "response": raw or {},
                        "error": {"type": type(exc).__name__, "message": str(exc)},
                    }
                )
                case_result["stopped_reason"] = f"error:{step['step_id']}"
                print(f"--- CASE {case_number} {step['step_id']} ERROR ({elapsed}s) ---", flush=True)
                print(json.dumps(round_record["error"], ensure_ascii=False, indent=2), flush=True)
                case_result["rounds"].append(round_record)
                break
            case_result["rounds"].append(round_record)
        else:
            case_result["stopped_reason"] = "plan_completed"

        case_result["completed_steps"] = completed
        usage = [
            item.get("response", {}).get("usage", {})
            for item in case_result["rounds"]
            if isinstance(item.get("response", {}).get("usage"), dict)
        ]
        case_result["summary"] = {
            "planned_steps": len(steps),
            "completed_step_count": len(completed),
            "total_elapsed_seconds": round(sum(float(item.get("elapsed_seconds", 0)) for item in case_result["rounds"]), 3),
            "prompt_tokens": sum(int(item.get("prompt_tokens", 0) or 0) for item in usage),
            "completion_tokens": sum(int(item.get("completion_tokens", 0) or 0) for item in usage),
        }
        experiment.append(case_result)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(experiment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"========== CASE {case_number} SUMMARY ==========", flush=True)
        print(json.dumps(case_result["summary"] | {"stopped_reason": case_result["stopped_reason"]}, ensure_ascii=False, indent=2), flush=True)

    print(f"\nSaved complete solver-loop diagnostics to {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
