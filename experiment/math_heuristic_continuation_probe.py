"""Probe empty-stop continuation on real histories without solver execution."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llm_client import InternChatClient
from math_agent.agent_algorithms.config import load_agent_config
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.agents.thinking.compute_agent import COMPUTE_AGENT_TOOL


def probe(output_dir: Path, idx: str) -> dict:
    saved = json.loads((output_dir / f"{idx}.json").read_text(encoding="utf-8"))
    config = load_agent_config()
    client = InternChatClient(api_key=config.intern_api_key or None, base_url=config.intern_base_url,
                             model=config.intern_model, timeout=90, max_retries=0)
    records = []
    for mode in ("unchanged_assistant_tail", "temporary_continue_user"):
        messages = deepcopy(saved["reasoning_messages"])
        if mode == "temporary_continue_user":
            messages.append({"role": "user", "content": "继续求解原题。基于已有条件和已完成的工作，推进尚未解决的关键问题；若已经确定答案，直接给出原题要求的答案。"})
        started = time.monotonic()
        try:
            response = normalize_model_response(client.chat(messages=messages,
                temperature=config.reasoner_temperature, max_tokens=2048,
                thinking_mode=config.reasoner_thinking_mode, tools=[COMPUTE_AGENT_TOOL], tool_choice="auto"))
            records.append({"mode": mode, "finish_reason": response.finish_reason,
                            "usage": response.usage, "content": response.content,
                            "tool_calls": response.tool_calls, "nonempty": bool(response.content or response.tool_calls),
                            "elapsed_seconds": round(time.monotonic()-started, 3)})
        except Exception as exc:
            records.append({"mode": mode, "error": type(exc).__name__, "elapsed_seconds": round(time.monotonic()-started, 3)})
        print(json.dumps({key: value for key, value in records[-1].items() if key not in {"content", "tool_calls"}}, ensure_ascii=False), flush=True)
    report = {"idx": idx, "scope": "One real-history protocol comparison; no tools executed, no new score claimed.", "records": records}
    (output_dir / f"continuation_probe_{idx}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--idx", required=True)
    args = parser.parse_args()
    probe(args.output_dir, args.idx)
