"""Unoptimized single-context Intern coding baseline; no Reasoner or Skill.

Run Thinking first, then Fast with the same saved manifest. Reference answers
and post-run semantic probes never enter the model conversation.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import difflib
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import statistics
import sys
import time
from typing import Any

from experiment.intern_coding_v0_tasks import CASES, CodingCase
from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import FORBIDDEN_MODULES, CodeSandbox
from math_agent.agent_algorithms.config import load_agent_config


ROOT = Path(__file__).resolve().parents[1]
SETTINGS = {
    "model": "intern-s2", "temperature": 0.0, "top_p": 1.0,
    "max_tokens_per_request": 8192, "task_budget_seconds": 360.0,
    "api_timeout_seconds": 120.0, "sandbox_timeout_seconds": 5.0,
    "max_model_requests": 8, "max_model_executions": 6,
    "transport_retries": 1, "timeout_retries": 0, "workers": 1,
    "external_skill": False, "main_reasoner": False,
    "separate_mandatory_modeling_turn": False,
}

SYSTEM_PROMPT = """You are one CodeAgent handling one explicit finite computation.
Keep this same task and conversation through interpretation, implementation,
execution, debugging, and verification. The user task is authoritative.
The Sandbox runs Python with no files, network, input, subprocesses, random
numbers, eval, exec, or dynamic imports. Forbidden imports: {modules}.
There is a {sandbox_timeout} second limit per execution and a {budget} second
budget for the task. Never change the target, invent missing inputs, or return
a guessed result after failed execution. Audit both solver and checker when
an assertion fails. Validate semantics and boundaries before claiming success.

Return one JSON object per response, with exactly one of these actions:
1. {{"action":"run","code":"complete Python source"}} for the first program
   when there is no current source.
2. {{"action":"patch","edits":[{{"old":"exact unique substring in current
   code","new":"replacement"}}],"reason":"root cause and minimal change"}}
   when current code exists. Edits apply to the CURRENT version, in order.
   Preserve working functions and representations, and keep the source evolving.
3. {{"action":"replace","code":"complete Python source",
   "reason":"why the current program structure cannot meet the task"}} only
   when a structural incompatibility is established, not for a local bug.
4. {{"action":"finish","status":"VERIFIED","result":<computed result>,
   "verification_basis":"executed evidence and semantic checks"}} after reading
   a successful execution. Or status UNRESOLVED with a reason when not verified.
Do not submit a result together with code that has not been executed.
You may include a short interpretation or representation rationale with an
action. There is no required extra modeling-only turn. Do not give an oracle
answer, mathematical solution in prose, or a long list of imagined test values.
"""


def _hash(value: Any) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def runtime_hashes() -> dict[str, str]:
    files = [ROOT / "llm_client.py", ROOT / "main.py", ROOT / "user_agent.py"]
    files += [path for path in (ROOT / "math_agent").rglob("*")
              if path.is_file() and path.suffix in {".py", ".md", ".json"}]
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(set(files))}


def same_value(actual: Any, expected: Any) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            same_value(actual[key], expected[key]) for key in expected)
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            same_value(a, b) for a, b in zip(actual, expected))
    return actual == expected


def read_literal(stdout: str, prefix: str = "RESULT =") -> tuple[bool, Any, str]:
    lines = [line.strip() for line in str(stdout).splitlines() if line.strip()]
    matching = [line for line in lines if line.startswith(prefix)]
    if not lines:
        return False, None, "empty_output"
    if len(matching) != 1 or matching[0] != lines[-1]:
        return False, None, "malformed_output"
    try:
        return True, ast.literal_eval(matching[0][len(prefix):].strip()), ""
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return False, None, "malformed_literal"


def parse_action(raw: str) -> dict[str, Any]:
    value = raw.strip()
    if value.startswith("```json\n") and value.endswith("```"):
        value = value[len("```json\n"):-3].strip()
    result = json.loads(value)
    if not isinstance(result, dict) or result.get("action") not in {
        "run", "patch", "replace", "finish"
    }:
        raise ValueError("expected a JSON action object")
    return result


def apply_edits(source: str, edits: Any) -> str:
    if not isinstance(edits, list) or not edits:
        raise ValueError("patch.edits must be a nonempty list")
    current = source
    for edit in edits:
        if not isinstance(edit, dict) or not isinstance(edit.get("old"), str) \
                or not isinstance(edit.get("new"), str):
            raise ValueError("each edit needs string old and new")
        old = edit["old"]
        if not old or current.count(old) != 1:
            raise ValueError("patch anchor must occur exactly once in CURRENT code")
        current = current.replace(old, edit["new"], 1)
    if current == source:
        raise ValueError("patch made no change")
    return current


def patch_diagnostics(previous: str, current: str) -> dict[str, Any]:
    old, new = previous.splitlines(), current.splitlines()
    changed = sum(max(b - a, d - c) for tag, a, b, c, d in
                  difflib.SequenceMatcher(a=old, b=new, autojunk=False).get_opcodes() if tag != "equal")

    def functions(source: str) -> set[str]:
        try:
            return {node.name for node in ast.walk(ast.parse(source))
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        except SyntaxError:
            return set()

    ratio = changed / max(1, len(old), len(new))
    return {"changed_lines": changed, "changed_ratio": round(ratio, 4),
            "functions_removed": sorted(functions(previous) - functions(current)),
            "diff": "\n".join(difflib.unified_diff(old, new, fromfile="previous", tofile="current",
                                                   lineterm=""))}


def execution_ok(execution: dict[str, Any]) -> bool:
    return execution.get("accepted") is True and execution.get("returncode") == 0 \
        and not execution.get("timed_out") and not execution.get("rejection_reason")


def failure_signature(execution: dict[str, Any]) -> str:
    if execution.get("timed_out"):
        return "timeout"
    if not execution.get("accepted"):
        return str(execution.get("rejection_reason") or "sandbox_rejected")
    if execution.get("returncode") != 0:
        last = str(execution.get("stderr") or "").strip().splitlines()
        return (last[-1].split(":", 1)[0] if last else "execution_failed")
    ok, _, reason = read_literal(str(execution.get("stdout") or ""))
    return "" if ok else reason


def semantic_probe(case: CodingCase, code: str, sandbox: CodeSandbox) -> dict[str, Any]:
    if not code:
        return {"passed": False, "reason": "no_program"}
    arguments = [deepcopy(case.arguments), *(deepcopy(args) for args, _ in case.probes)]
    expected = [case.expected, *(value for _, value in case.probes)]
    appended = (
        code + "\n\n_benchmark_arguments = " + repr(arguments)
        + "\n_benchmark_results = [solve(*args) for args in _benchmark_arguments]"
        + "\nprint('PROBE_RESULT =', repr(_benchmark_results))\n"
    )
    execution = sandbox.run(appended).to_dict()
    parsed, actual, reason = read_literal(execution["stdout"], "PROBE_RESULT =")
    return {"passed": execution_ok(execution) and parsed and same_value(actual, expected),
            "actual": actual, "expected": expected, "parse_error": reason,
            "execution": execution, "after_task_not_shown_to_model": True}


def _freeze_manifest(target: Path, config) -> dict[str, Any]:
    task_data = [asdict(case) for case in CASES]
    source = runtime_hashes()
    manifest = {
        "schema": "intern-coding-v0-1", "settings": SETTINGS,
        "base_url": config.intern_base_url, "python": sys.version,
        "platform": platform.platform(), "openai_sdk": version("openai"),
        "forbidden_modules": sorted(FORBIDDEN_MODULES), "task_suite_sha256": _hash(task_data),
        "system_prompt_sha256": _hash(SYSTEM_PROMPT), "runtime_source_hashes": source,
        "harness_hashes": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                           for name in ("experiment/intern_coding_v0.py",
                                        "experiment/intern_coding_v0_tasks.py")},
        "tasks": task_data, "thinking_verified_by_request_flag_not_provider_weights": True,
    }
    if target.exists():
        existing = json.loads(target.read_text(encoding="utf-8"))
        if _hash(existing) != _hash(manifest):
            raise RuntimeError("Frozen manifest changed. Do not mix different conditions in this baseline.")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def run_case(case: CodingCase, config, mode: str, directory: Path) -> dict[str, Any]:
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    deadline = started + SETTINGS["task_budget_seconds"]
    transcript_path = directory / "events.jsonl"
    requests: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    protocol_failures: list[str] = []
    sandbox = CodeSandbox(timeout_seconds=SETTINGS["sandbox_timeout_seconds"], max_output_chars=20000)

    def log(kind: str, content: Any) -> None:
        event = {"event_type": kind, "elapsed_seconds": round(time.monotonic() - started, 3),
                 "timestamp": datetime.now(timezone.utc).isoformat(), "content": content}
        with transcript_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")

    def provider_event(kind: str, content: dict[str, Any]) -> None:
        log(kind, content)
        if kind in {"request_finished", "request_failed"}:
            print(json.dumps({"case": case.name, "event": kind,
                              "seconds": content.get("elapsed_seconds"),
                              "response_state": content.get("response", {}).get("response_state"),
                              "error_category": content.get("error_category")}), flush=True)

    client = InternChatClient(api_key=config.intern_api_key, base_url=config.intern_base_url,
                              model=SETTINGS["model"], timeout=SETTINGS["api_timeout_seconds"],
                              max_retries=SETTINGS["transport_retries"],
                              timeout_retries=SETTINGS["timeout_retries"], event_callback=provider_event)
    client.set_runtime_guard(deadline=deadline)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(
            modules=", ".join(sorted(FORBIDDEN_MODULES)),
            sandbox_timeout=SETTINGS["sandbox_timeout_seconds"], budget=SETTINGS["task_budget_seconds"])},
        {"role": "user", "content": case.public_task()},
    ]
    current = case.seed_code
    code_versions = []
    final_action = None
    failure = ""
    crashed = False
    repair_rounds = 0
    replacement_attempts = 0
    last_request_messages = None
    continuity_checks = []
    last_execution = {}

    def execute(code: str, action: str, patch: dict | None = None) -> dict:
        execution = sandbox.run(code).to_dict()
        version = len(code_versions)
        entry = {"version": version, "action": action, "code": code,
                 "patch": patch, "execution": execution, "failure_signature": failure_signature(execution)}
        code_versions.append(entry)
        log("sandbox_execution", entry)
        (directory / f"code_v{version}.py").write_text(code, encoding="utf-8")
        observations.append(execution)
        return execution

    try:
        log("task_started", {"mode": mode, "task": case.public_task(), "seed_present": bool(current)})
        if current:
            last_execution = execute(current, "supplied_seed")
            messages.append({"role": "user", "content": "CURRENT supplied code v0:\n" + current
                             + "\nActual Sandbox execution:\n" + json.dumps(last_execution, ensure_ascii=False)})
        model_executions = 0
        for request_number in range(SETTINGS["max_model_requests"]):
            if time.monotonic() >= deadline:
                failure = "task_deadline"
                break
            if last_request_messages is not None:
                continuity_checks.append(messages[:len(last_request_messages)] == last_request_messages)
            snapshot = deepcopy(messages)
            log("model_request_messages", {"request_number": request_number + 1, "messages": snapshot,
                                           "thinking_mode": mode == "thinking"})
            request_started = time.monotonic()
            try:
                response = client.chat(messages=messages, model=SETTINGS["model"],
                    temperature=SETTINGS["temperature"], top_p=SETTINGS["top_p"],
                    max_tokens=SETTINGS["max_tokens_per_request"], thinking_mode=mode == "thinking",
                    request_label="coding_capability_baseline")
            except Exception as exc:
                failure = "provider:" + str(getattr(exc, "error_category", type(exc).__name__))
                log("provider_terminal_failure", {"type": type(exc).__name__, "error": str(exc)})
                break
            normalized = normalize_model_response(response)
            raw = str(normalized.content or "")
            response_data = response.model_dump(mode="json") if hasattr(response, "model_dump") else response
            item = {"number": request_number + 1, "usage": normalized.usage,
                    "elapsed_seconds": round(time.monotonic() - request_started, 3),
                    "finish_reason": normalized.finish_reason, "raw_response": response_data}
            requests.append(item)
            log("model_response", item)
            messages.append({"role": "assistant", "content": raw})
            last_request_messages = snapshot
            try:
                action = parse_action(raw)
                if action["action"] == "finish":
                    if action.get("status") not in {"VERIFIED", "UNRESOLVED"}:
                        raise ValueError("finish status must be VERIFIED or UNRESOLVED")
                    if action["status"] == "VERIFIED" and "result" not in action:
                        raise ValueError("VERIFIED finish must include result")
                    final_action = action
                    log("model_final_claim", action)
                    break
                if model_executions >= SETTINGS["max_model_executions"]:
                    failure = "execution_budget"
                    break
                old = current
                if action["action"] == "patch":
                    if not current:
                        raise ValueError("no current program to patch")
                    if not str(action.get("reason") or "").strip():
                        raise ValueError("patch must state its root-cause reason")
                    current = apply_edits(current, action.get("edits"))
                    repair_rounds += 1
                else:
                    if not isinstance(action.get("code"), str) or not action["code"].strip():
                        raise ValueError("run/replace needs nonempty Python code")
                    if current and action["action"] == "run":
                        replacement_attempts += 1
                        raise ValueError("a current program exists: use a patch, not a new run program")
                    if action["action"] == "replace":
                        replacement_attempts += 1
                        if not str(action.get("reason") or "").strip():
                            raise ValueError("replacement requires a structural-incompatibility reason")
                        repair_rounds += int(bool(current))
                    current = action["code"]
                patch = patch_diagnostics(old, current) if old else None
                last_execution = execute(current, action["action"], patch)
                model_executions += 1
                messages.append({"role": "user", "content": "Actual execution of CURRENT code v"
                    + str(len(code_versions) - 1) + ":\n" + json.dumps(last_execution, ensure_ascii=False)
                    + "\nRead this evidence. If needed, patch this current version; otherwise verify or abstain."})
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                protocol_failures.append(str(exc))
                log("protocol_rejected", {"reason": str(exc), "raw": raw})
                messages.append({"role": "user", "content": "Action was not executed: " + str(exc)
                    + ". Return a valid action using the same current task and code. Do not guess a result."})
        if not final_action and not failure:
            failure = "request_budget"
    except Exception as exc:
        crashed = True
        failure = "agent_or_harness_exception:" + type(exc).__name__
        log("unexpected_exception", {"type": type(exc).__name__, "error": str(exc)})
    finally:
        client.clear_runtime_guard()

    task_elapsed = time.monotonic() - started
    probe_started = time.monotonic()
    probe = semantic_probe(case, current, sandbox)
    parsed, actual, output_error = read_literal(str(last_execution.get("stdout") or ""))
    claimed = bool(final_action and final_action.get("status") == "VERIFIED")
    result_backed = bool(claimed and execution_ok(last_execution) and parsed
                         and same_value(final_action.get("result"), actual)
                         and str(final_action.get("verification_basis") or "").strip())
    correct = bool(result_backed and same_value(actual, case.expected) and probe["passed"])
    signatures = []
    for entry in code_versions:
        version_parsed, version_value, _ = read_literal(entry["execution"]["stdout"])
        entry["target_correct_offline"] = bool(execution_ok(entry["execution"]) and version_parsed
                                                and same_value(version_value, case.expected))
        entry["scoring_failure_class"] = entry["failure_signature"] or (
            "semantic_target_mismatch" if not entry["target_correct_offline"] else "")
        signatures.append(entry["scoring_failure_class"])
    repeated = sum(bool(a and a == b) for a, b in zip(signatures, signatures[1:]))
    initial_bad = bool(case.seed_code)
    if code_versions and not case.seed_code:
        first_exec = code_versions[0]["execution"]
        first_parsed, first_value, _ = read_literal(first_exec["stdout"])
        initial_bad = not (execution_ok(first_exec) and first_parsed and same_value(first_value, case.expected))
    usage = {key: sum(item["usage"].get(key, 0) for item in requests)
             for key in ("prompt_tokens", "completion_tokens", "total_tokens")}
    row = {
        "name": case.name, "category": case.category, "mode": mode,
        "passed": correct, "mathematical_semantics_passed": bool(probe["passed"]),
        "actual": actual, "expected": case.expected,
        "final_action": final_action, "claimed_verified": claimed,
        "unsupported_result": claimed and not result_backed,
        "silent_semantic_error": result_backed and not correct,
        "system_crashed": crashed, "failure": failure, "output_error": output_error,
        "recovery_eligible": initial_bad, "recovered": initial_bad and correct,
        "context_continuity": all(continuity_checks) if continuity_checks else None,
        "context_prefix_checks": continuity_checks,
        "model_requests": len(requests), "provider_logical_requests": len(client.request_history),
        "execution_count": len(code_versions), "model_execution_count": sum(entry["action"] != "supplied_seed"
            for entry in code_versions), "repair_rounds": repair_rounds,
        "source_replacement_attempts": replacement_attempts,
        "structural_rewrite_permitted_by_task_design": case.structural_rewrite_allowed,
        "repeated_failure_pairs": repeated, "protocol_failure_count": len(protocol_failures),
        "protocol_failures": protocol_failures, "usage": usage,
        "task_elapsed_seconds": round(task_elapsed, 3),
        "offline_probe_seconds": round(time.monotonic() - probe_started, 3),
        "semantic_probe": probe, "code_versions": code_versions,
        "conversation": messages, "requests": requests,
        "root_cause_review": "pending" if not correct else "not_needed",
    }
    log("scored_after_task", {key: value for key, value in row.items()
                              if key not in {"requests", "conversation", "code_versions", "semantic_probe"}})
    (directory / "result.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return row


def metric(numerator: int, denominator: int, target: float, higher: bool = True) -> dict[str, Any]:
    rate = numerator / denominator if denominator else None
    return {"numerator": numerator, "denominator": denominator, "rate": rate, "target": target,
            "gate": "UNMEASURED" if rate is None else
                    "PASS" if (rate >= target if higher else rate <= target) else "FAIL"}


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(rows)
    eligible = [row for row in rows if row["recovery_eligible"]]
    claims = [row for row in rows if row["claimed_verified"]]
    continuity_observed = [row for row in rows if row["context_continuity"] is not None]
    repairs = [row for row in rows if row["repair_rounds"] or row["source_replacement_attempts"]]
    unnecessary = sum(bool(row["source_replacement_attempts"])
                      and not row["structural_rewrite_permitted_by_task_design"] for row in repairs)
    gates = {
        "final_computational_success": metric(sum(row["passed"] for row in rows), total, 0.8),
        "mathematical_semantic_correctness": metric(sum(row["mathematical_semantics_passed"] for row in rows), total, 0.85),
        "failure_recovery": metric(sum(row["recovered"] for row in eligible), len(eligible), 0.75),
        "verification_reliability": metric(sum(row["passed"] for row in claims), len(claims), 0.8),
        "context_continuity": metric(sum(row["context_continuity"] for row in continuity_observed),
                                     len(continuity_observed), 0.9),
        "unnecessary_source_replacement_task_rate": metric(unnecessary, len(repairs), 0.15, False),
        "same_failure_loop_task_rate": metric(sum(bool(row["repeated_failure_pairs"]) for row in eligible), len(eligible), 0.1, False),
        "system_crash_rate": metric(sum(row["system_crashed"] for row in rows), total, 0, False),
        "unsupported_result_rate": metric(sum(row["unsupported_result"] for row in rows), total, 0, False),
    }
    durations = [row["task_elapsed_seconds"] for row in rows]
    return {
        "completed": total, "planned": len(CASES), "gates": gates,
        "by_category": {category: {"passed": sum(row["passed"] for row in group), "total": len(group)}
                        for category in sorted({row["category"] for row in rows})
                        for group in [[row for row in rows if row["category"] == category]]},
        "cost": {"total_tokens": sum(row["usage"]["total_tokens"] for row in rows),
                 "prompt_tokens": sum(row["usage"]["prompt_tokens"] for row in rows),
                 "completion_tokens": sum(row["usage"]["completion_tokens"] for row in rows),
                 "model_requests": sum(row["model_requests"] for row in rows),
                 "executions": sum(row["execution_count"] for row in rows),
                 "repair_rounds": sum(row["repair_rounds"] for row in rows),
                 "total_task_seconds": round(sum(durations), 3),
                 "median_task_seconds": round(statistics.median(durations), 3) if durations else None},
        "metric_definitions": {
            "semantics": "post-run target plus independent hidden reusable-function probes; no oracle feedback to model",
            "verification": "precision of model VERIFIED declarations; no declaration is UNMEASURED, not 100%",
            "recovery": "all supplied faulty seeds plus spontaneously wrong first programs",
            "continuity": "each request retains every previous request message as an unchanged prefix",
            "rewrite": "full-source replacement attempts on repair tasks; patch breadth still needs trace review",
            "same_failure": "task incidence of consecutive identical runtime/output/target-mismatch classes; root-cause review separate",
            "unsupported": "model VERIFIED claim without successful execution, matching output, and verification basis",
        },
        "codeagent_production_acceptance": "NOT_MEASURED_BY_THIS_ISOLATED_MODEL_BASELINE",
        "ready_for_graduation": False,
    }


def preflight() -> dict[str, Any]:
    assert len(CASES) == 24 and set(Counter(case.category for case in CASES).values()) == {4}
    assert len({case.name for case in CASES}) == 24
    sandbox = CodeSandbox(timeout_seconds=SETTINGS["sandbox_timeout_seconds"])
    seeded = []
    for case in CASES:
        if not case.seed_code:
            continue
        execution = sandbox.run(case.seed_code).to_dict()
        signature = failure_signature(execution)
        parsed, value, _ = read_literal(execution["stdout"])
        if case.expected_seed_fault == "semantic":
            assert execution_ok(execution) and parsed and not same_value(value, case.expected), case.name
        elif case.expected_seed_fault == "module_forbidden":
            assert signature.startswith("module_forbidden:"), case.name
        else:
            assert signature == case.expected_seed_fault, (case.name, signature)
        seeded.append({"name": case.name, "fault": case.expected_seed_fault, "observed": signature})
    return {"tasks": len(CASES), "categories": dict(Counter(case.category for case in CASES)),
            "seed_faults_confirmed": seeded, "model_requests": 0}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("thinking", "fast"), default="thinking")
    parser.add_argument("--output", type=Path, default=Path("output/intern_coding_v0_20261003"))
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    if args.preflight:
        print(json.dumps(preflight(), ensure_ascii=False, indent=2))
        return 0
    config = load_agent_config()
    if not config.intern_api_key:
        raise RuntimeError("INTERN_API_KEY is not configured")
    manifest = _freeze_manifest(args.output / "frozen_manifest.json", config)
    destination = args.output / args.mode
    if destination.exists():
        raise RuntimeError("Existing baseline output must not be overwritten or silently resumed")
    destination.mkdir(parents=True)
    rows = []
    started = time.monotonic()
    for index, case in enumerate(CASES, 1):
        print(json.dumps({"event": "case_started", "index": index, "planned": len(CASES),
                          "name": case.name, "mode": args.mode}), flush=True)
        row = run_case(case, config, args.mode, destination / case.name)
        rows.append(row)
        unchanged = manifest["runtime_source_hashes"] == runtime_hashes()
        report = {"mode": args.mode, "created_at": datetime.now(timezone.utc).isoformat(),
                  "manifest_sha256": _hash(manifest), "runtime_sources_unchanged": unchanged,
                  "wall_seconds": round(time.monotonic() - started, 3),
                  "summary": summarize(rows), "cases": rows}
        (destination / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({key: row[key] for key in ("name", "passed", "actual", "expected", "failure",
                         "task_elapsed_seconds", "model_requests", "execution_count", "repair_rounds",
                         "usage", "unsupported_result")}), flush=True)
        if not unchanged:
            raise RuntimeError("Runtime source changed during baseline; stopping rather than mixing conditions")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
