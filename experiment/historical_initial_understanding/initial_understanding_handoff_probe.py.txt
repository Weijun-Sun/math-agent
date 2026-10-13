"""Replay logged understanding history with and without a solving handoff."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.agents.thinking.compute_agent import COMPUTE_AGENT_TOOL
from math_agent.agent_algorithms.config import load_agent_config
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_reason, after_length_postprocess, length_postprocess_node, reason_node,
)
from math_agent.agent_algorithms.state import initial_solve_state
from request_budget import BudgetedChatClient, ProblemRequestBudget, request_budget_scope

HANDOFF = "题意理解阶段已结束。现在开始正式求解原题，给出推理过程和最终答案。"


def run_case(case, variant, config):
    data = json.loads((ROOT / "output/10.10V1" / f"{case}.json").read_text(encoding="utf-8"))
    messages = data["reasoning_messages"][:4]
    if variant == "handoff":
        messages = [*messages, {"role": "user", "content": HANDOFF}]
    client = InternChatClient(
        api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=config.intern_model, timeout=90, max_retries=0, timeout_retries=0,
    )
    started = time.monotonic()
    row = {"case": case, "variant": variant, "roles": [m["role"] for m in messages]}
    try:
        with client.request_scope(deadline=started + 90, timeout_seconds=90):
            response = normalize_model_response(client.chat(
                messages=messages, temperature=config.reasoner_temperature,
                max_tokens=512, thinking_mode=True, state={},
                tools=[COMPUTE_AGENT_TOOL], tool_choice="auto",
                request_label=f"understanding_handoff_probe_{case}_{variant}",
            ))
        row.update(finish_reason=response.finish_reason, content=response.content,
                   usage=response.usage, tool_calls=response.tool_calls)
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    row["elapsed_seconds"] = round(time.monotonic() - started, 3)
    return row


def main():
    config = load_agent_config()
    output = ROOT / "output/initial_understanding_handoff_probe_20261010"
    output.mkdir(exist_ok=True)
    if "--production-smoke" in sys.argv:
        data = json.loads((ROOT / "output/10.10V1/AIME2025-I-14.json").read_text(encoding="utf-8"))
        original_user = data["reasoning_messages"][1]["content"]
        problem = original_user.split("<problem_input>", 1)[1].split("</problem_input>", 1)[0].strip()
        client = InternChatClient(
            api_key=config.intern_api_key, base_url=config.intern_base_url,
            model=config.intern_model, timeout=90, max_retries=0, timeout_retries=0,
        )
        budget = ProblemRequestBudget()
        agent = SimpleNamespace(client=BudgetedChatClient(client),
                                config=replace(config, reasoner_max_tokens=512))
        with request_budget_scope(budget):
            initial = reason_node(agent, {"problem": problem, "solve_state": initial_solve_state({})})
            route = after_reason(agent, initial)
            if route == "length_postprocess":
                initial = length_postprocess_node(agent, initial)
                route = after_length_postprocess(agent, initial)
            print(json.dumps({"stage": "understanding", "next": route,
                              "finish_reason": initial["solve_state"]["finish_reason"],
                              "requests": budget.snapshot()["used"]}), flush=True)
            assert route == "reason", route
            solved = reason_node(agent, {"problem": problem, "solve_state": initial["solve_state"]})
        row = {
            "case": data["idx"], "variant": "production_smoke",
            "understanding": initial["solve_state"], "solving": solved["solve_state"],
            "budget": budget.snapshot(),
        }
        (output / "production_smoke_second_only.json").write_text(
            json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
        state = solved["solve_state"]
        print(json.dumps({"stage": "solving", "finish_reason": state["finish_reason"],
                          "output_chars": len(state.get("last_clean_prefix", "")),
                          "empty": state.get("reasoner_last_response_empty"),
                          "requests": budget.snapshot()["used"],
                          "content": state.get("last_clean_prefix", "")}, ensure_ascii=True), flush=True)
        return
    rows = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_case, case, variant, config)
                   for case in ("AIME2025-I-13", "AIME2025-I-14", "AIME2025-II-15")
                   for variant in ("baseline", "handoff")]
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            (output / "responses.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
            print(json.dumps(row, ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()
