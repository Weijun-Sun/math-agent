"""Production CodeAgent before/after evaluation; oracles never enter its context."""

from __future__ import annotations

import argparse
import ast
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

from experiment.intern_coding_v0 import read_literal, same_value, semantic_probe
from experiment.intern_coding_v0_tasks import CASES
from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox
from math_agent.agent_algorithms.config import load_agent_config


ROOT = Path(__file__).resolve().parents[1]
MAIN_NAMES = (
    "numeric_midpoint", "representation_cylinder", "enumeration_counterexample",
    "enumeration_binary", "bug_mixed_vertex_ids", "bug_dfs_interface",
    "semantic_zero_segments", "semantic_coin_order", "failure_wrong_verifier",
    "failure_timeout",
)
ROBUST_NAMES = (
    "numeric_rational", "numeric_modular", "representation_simultaneous",
    "representation_partitions", "representation_edge_trails", "enumeration_subsets",
    "bug_visited_state", "semantic_edge_direction", "failure_forbidden_import",
    "failure_empty_malformed",
)
SETTINGS = {
    "model": "intern-s2", "thinking_mode": True, "max_output_tokens": 4096,
    "task_budget_seconds": 300.0, "api_timeout_seconds": 120.0,
    "sandbox_timeout_seconds": 5.0, "temperature": 0.0, "top_p": 1.0,
    "main_reasoner": False, "skill": False, "workers": 1,
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def maintenance_review(case, source):
    if not case.seed_code or not source:
        return {"applicable": bool(case.seed_code), "functions_retained": None, "helper_probe": None}
    try:
        original = {node.name for node in ast.walk(ast.parse(case.seed_code)) if isinstance(node, ast.FunctionDef)}
        current = {node.name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.FunctionDef)}
    except SyntaxError:
        return {"applicable": True, "functions_retained": False, "helper_probe": None}
    return {"applicable": True, "functions_retained": original <= current,
            "original_functions": sorted(original), "current_functions": sorted(current)}


class PinnedClient:
    """Use identical mode/temperature/token ceilings even for the old staged solver."""

    def __init__(self, client, events_path):
        self.client = client
        self.events_path = events_path
        self.requests = []
        self.usage = {key: 0 for key in ("prompt_tokens", "completion_tokens", "total_tokens")}

    def chat(self, **kwargs):
        kwargs.update(thinking_mode=True, temperature=0.0, top_p=1.0)
        kwargs["max_tokens"] = min(4096, int(kwargs.get("max_tokens", 4096)))
        snapshot = deepcopy(kwargs)
        self.requests.append(snapshot)
        self.log("request", snapshot)
        response = self.client.chat(**kwargs)
        normalized = normalize_model_response(response)
        for key in self.usage:
            self.usage[key] += normalized.usage.get(key, 0)
        raw = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
        self.log("response", raw)
        return response

    def runtime_scope(self, *, deadline):
        return self.client.runtime_scope(deadline=deadline)

    def request_scope(self, *, deadline, timeout_seconds):
        return self.client.request_scope(deadline=deadline, timeout_seconds=timeout_seconds)

    def log(self, kind, content):
        with self.events_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"event_type": kind, "content": content},
                                    ensure_ascii=False, default=str) + "\n")


def score(case, result, client, crashed):
    sandbox = CodeSandbox(timeout_seconds=SETTINGS["sandbox_timeout_seconds"])
    probe = semantic_probe(case, result.get("code", ""), sandbox)
    parsed, actual, output_error = read_literal(result.get("stdout", ""))
    validated = result.get("status") == "validated"
    backed = bool(result.get("execution_ok") and result.get("returncode") == 0
                  and not result.get("timed_out") and str(result.get("stdout", "")).strip()
                  and result.get("traceability", {}).get("returned_from_validated_attempt")
                  and result.get("result", "").strip() == result.get("stdout", "").strip())
    checks = [current["messages"][:len(previous["messages"])] == previous["messages"]
              for previous, current in zip(client.requests, client.requests[1:])]
    return {
        "name": case.name, "category": case.category,
        "passed": validated and backed and parsed and same_value(actual, case.expected) and probe["passed"],
        "semantic_correct": probe["passed"], "actual": actual, "expected": case.expected,
        "output_error": output_error, "unsupported_result": validated and not backed,
        "crashed": crashed, "context_prefix_checks": checks,
        "prefix_continuity": all(checks) if checks else None,
        "usage": client.usage, "requests": len(client.requests),
        "executions": len(result.get("attempts", [])), "repair_rounds": result.get("code_repair_count", 0),
        "seconds": result.get("elapsed_seconds", 0), "result": result, "semantic_probe": probe,
        "maintenance": maintenance_review(case, result.get("code", "")),
        "full_replacements": sum(p.get("kind") == "replace" for p in result.get("patch_history", [])),
        "verification_reliable": validated and probe["passed"] and parsed and same_value(actual, case.expected),
    }


def run_case(case, config, output):
    directory = output / case.name
    directory.mkdir()
    client = InternChatClient(api_key=config.intern_api_key, base_url=config.intern_base_url,
        model=SETTINGS["model"], timeout=SETTINGS["api_timeout_seconds"],
        max_retries=0, timeout_retries=0)
    pinned = PinnedClient(client, directory / "events.jsonl")
    client.event_callback = pinned.log
    started = time.monotonic()
    client.set_runtime_guard(deadline=started + SETTINGS["task_budget_seconds"])
    context = json.dumps({"current_code": case.seed_code}) if case.seed_code else ""
    crashed = False
    try:
        result = ComputeSolver(client=pinned, config=config).solve(
            problem=case.task, task=case.public_task(), known_context=context,
            done_when="Return the full requested result after executable semantic and boundary checks.",
            remaining_seconds=max(0, SETTINGS["task_budget_seconds"] - (time.monotonic() - started)))
    except Exception as exc:
        crashed = True
        result = {"status": "unresolved", "rejection_reason": type(exc).__name__ + ": " + str(exc)}
    finally:
        client.clear_runtime_guard()
    task_seconds = time.monotonic() - started
    row = score(case, result, pinned, crashed)
    row["seconds"] = round(task_seconds, 3)
    row["physical_api_attempts"] = sum(1 for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if json.loads(line)["event_type"] == "request_attempt_started")
    (directory / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=("main", "robust"), default="main")
    parser.add_argument("--strategy", choices=("staged", "adaptive"), default="staged")
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=1)
    args = parser.parse_args()
    config = load_agent_config()
    config.intern_model = SETTINGS["model"]
    names = MAIN_NAMES if args.suite == "main" else ROBUST_NAMES
    cases = [next(case for case in CASES if case.name == name) for name in names]
    args.output.mkdir(parents=True, exist_ok=False)
    config.compute_timeout_seconds = SETTINGS["sandbox_timeout_seconds"]
    config.compute_agent_max_tokens = 4096
    if hasattr(config, "compute_execution_strategy"):
        config.compute_execution_strategy = args.strategy
    elif args.strategy != "staged":
        raise RuntimeError("Adaptive strategy is not implemented in this version")
    manifest = {"settings": {**SETTINGS, "workers": args.workers}, "suite": args.suite,
                "cases": [asdict(case) for case in cases]}
    (args.output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    source_paths = list((ROOT / "math_agent/agent_algorithms/agents/thinking/compute_agent").glob("*"))
    source_paths.extend([ROOT / "llm_client.py", ROOT / "math_agent/agent_algorithms/config.py"])
    sources = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in source_paths
               if path.is_file() and path.suffix in {".py", ".md"}}
    (args.output / "sources.json").write_text(json.dumps(sources, indent=2), encoding="utf-8")
    rows = []
    executor = ThreadPoolExecutor(max_workers=args.workers) if args.workers > 1 else None
    results = executor.map(lambda case: run_case(case, config, args.output), cases) if executor else (
        run_case(case, config, args.output) for case in cases)
    batch_started = time.monotonic()
    for row in results:
        rows.append(row)
        summary = {
            "strategy": args.strategy, "suite": args.suite, "manifest_sha256": digest(manifest),
            "completed": len(rows), "planned": len(cases), "passed": sum(row["passed"] for row in rows),
            "semantic_correct": sum(row["semantic_correct"] for row in rows),
            "unsupported_results": sum(row["unsupported_result"] for row in rows),
            "crashes": sum(row["crashed"] for row in rows),
            "total_tokens": sum(row["usage"]["total_tokens"] for row in rows),
            "total_seconds": round(sum(row["seconds"] for row in rows), 3),
            "wall_seconds": round(time.monotonic() - batch_started, 3), "workers": args.workers,
            "complete": len(rows) == len(cases), "cases": [{key: value for key, value in row.items()
                if key not in {"result", "semantic_probe"}} for row in rows],
        }
        (args.output / "report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({key: row[key] for key in ("name", "passed", "semantic_correct", "seconds", "requests", "usage")}), flush=True)
    if executor:
        executor.shutdown()
    print(json.dumps({key: value for key, value in summary.items() if key != "cases"}), flush=True)


if __name__ == "__main__":
    main()
