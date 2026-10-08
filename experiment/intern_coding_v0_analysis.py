"""Post-hoc analysis only. Never repairs, reruns, or changes a live model task."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics

from experiment.intern_coding_v0 import (
    SETTINGS, apply_edits, execution_ok, read_literal, same_value, semantic_probe,
)
from experiment.intern_coding_v0_tasks import CASES
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox


def candidate_action(raw: str):
    text = raw.strip()
    if text.startswith("```json\n"):
        text = text[len("```json\n"):]
    try:
        action, end = json.JSONDecoder(strict=False).raw_decode(text)
        return action if isinstance(action, dict) else None, text[end:]
    except (ValueError, TypeError):
        return None, ""


def analyze_mode(directory: Path, drafts: bool = True) -> dict:
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    cases = {case.name: case for case in CASES}
    sandbox = CodeSandbox(timeout_seconds=SETTINGS["sandbox_timeout_seconds"])
    analysis = []
    for row in report["cases"]:
        events = [json.loads(line) for line in (directory / row["name"] / "events.jsonl")
                  .read_text(encoding="utf-8").splitlines()]
        last_signature = ""
        consecutive_repetitions = 0
        physical_attempts = 0
        metadata_modes = []
        provider_fingerprints = set()
        draft = {"measured": False, "agent_task_success_unchanged": True}
        for event in events:
            kind, content = event["event_type"], event["content"]
            signature = None
            if kind == "request_attempt_started":
                physical_attempts += 1
            if kind == "protocol_rejected":
                signature = "protocol:" + content["reason"].split(":", 1)[0]
            elif kind == "sandbox_execution":
                signature = content.get("failure_signature") or ""
                parsed, actual, _ = read_literal(content["execution"]["stdout"])
                if not signature and (not parsed or not same_value(actual, cases[row["name"]].expected)):
                    signature = "semantic_target_mismatch"
            if signature is not None:
                consecutive_repetitions += int(bool(signature and signature == last_signature))
                last_signature = signature
            if kind != "model_response":
                continue
            raw_response = content["raw_response"]
            metadata = raw_response.get("metadata") or {}
            metadata_modes.append(metadata.get("reasoning_used"))
            if raw_response.get("system_fingerprint"):
                provider_fingerprints.add(raw_response["system_fingerprint"])
            if not drafts or draft["measured"]:
                continue
            message = (raw_response.get("choices") or [{}])[0].get("message") or {}
            action, trailing = candidate_action(str(message.get("content") or ""))
            if not action:
                continue
            code = ""
            try:
                if action.get("action") in {"run", "replace"}:
                    code = action.get("code") or ""
                elif action.get("action") == "patch" and cases[row["name"]].seed_code:
                    code = apply_edits(cases[row["name"]].seed_code, action.get("edits"))
            except (ValueError, TypeError):
                continue
            if not code:
                continue
            execution = sandbox.run(code).to_dict()
            parsed, actual, parse_error = read_literal(execution["stdout"])
            probe = semantic_probe(cases[row["name"]], code, sandbox)
            draft = {
                "measured": True, "request_number": content["number"],
                "source_sha256": hashlib.sha256(code.encode("utf-8")).hexdigest(),
                "trailing_non_json": trailing, "execution": execution,
                "target_correct": execution_ok(execution) and parsed
                                  and same_value(actual, cases[row["name"]].expected),
                "parse_error": parse_error, "hidden_semantics_correct": probe["passed"],
                "semantic_probe": probe, "agent_task_success_unchanged": True,
                "not_model_recovery_not_final_answer": True,
            }
        analysis.append({
            "name": row["name"], "category": row["category"], "passed": row["passed"],
            "protocol_failure_count": row["protocol_failure_count"],
            "same_failure_pairs_including_protocol": consecutive_repetitions,
            "physical_provider_attempts": physical_attempts,
            "returned_response_reasoning_used": metadata_modes,
            "provider_fingerprints": sorted(provider_fingerprints),
            "first_extractable_code_draft": draft,
            "model_context_observed": row["context_continuity"] is not None,
            "function_removals": [v["patch"]["functions_removed"] for v in row["code_versions"]
                                  if v.get("patch") and v["patch"]["functions_removed"]],
            "rewrite_like_patches_for_review": [v["version"] for v in row["code_versions"]
                                                if v.get("patch") and v["patch"]["changed_ratio"] >= 0.7],
        })
    draft_rows = [row for row in analysis if row["first_extractable_code_draft"]["measured"]]
    cost = report["summary"]["cost"]
    findings = {
        "mode": report["mode"], "completed": len(analysis), "planned": len(CASES),
        "runtime_sources_unchanged": report["runtime_sources_unchanged"],
        "actual_baseline_gates": report["summary"]["gates"],
        "observed_cost": cost,
        "physical_provider_attempts": sum(row["physical_provider_attempts"] for row in analysis),
        "tokens_are_lower_bound_if_provider_did_not_return_usage": any(
            row["failure"].startswith("provider:") for row in report["cases"]),
        "protocol_failure_tasks": sum(row["protocol_failure_count"] > 0 for row in analysis),
        "protocol_failures": sum(row["protocol_failure_count"] for row in analysis),
        "repeated_failure_tasks_including_protocol": sum(
            row["same_failure_pairs_including_protocol"] > 0 for row in analysis),
        "repeated_failure_pairs_including_protocol": sum(
            row["same_failure_pairs_including_protocol"] for row in analysis),
        "first_draft_analysis_not_task_pass_rate": {
            "measured": len(draft_rows),
            "target_correct": sum(row["first_extractable_code_draft"]["target_correct"] for row in draft_rows),
            "semantic_correct": sum(row["first_extractable_code_draft"]["hidden_semantics_correct"] for row in draft_rows),
            "unobserved": len(analysis) - len(draft_rows),
        },
        "provider_reasoning_metadata": dict(Counter(
            str(value) for row in analysis for value in row["returned_response_reasoning_used"])),
        "cannot_pin_provider_weight_version_without_system_fingerprint": not any(
            row["provider_fingerprints"] for row in analysis),
        "cases": analysis, "production_graduation": False,
    }
    (directory / "analysis.json").write_text(json.dumps(findings, ensure_ascii=False, indent=2), encoding="utf-8")
    return findings


def compare(parent: Path) -> dict:
    reports = {mode: json.loads((parent / mode / "report.json").read_text(encoding="utf-8"))
               for mode in ("thinking", "fast")}
    assert all(len(report["cases"]) == len(CASES) for report in reports.values()), "Incomplete paired run"
    assert reports["thinking"]["manifest_sha256"] == reports["fast"]["manifest_sha256"], "Conditions differ"
    assert all(report["runtime_sources_unchanged"] for report in reports.values()), "Runtime changed"
    rows = []
    for name in [case.name for case in CASES]:
        pair = {mode: next(row for row in report["cases"] if row["name"] == name)
                for mode, report in reports.items()}
        rows.append({"name": name, "category": pair["thinking"]["category"],
                     **{mode: {key: row[key] for key in (
                         "passed", "mathematical_semantics_passed", "failure", "task_elapsed_seconds",
                         "model_requests", "execution_count", "repair_rounds", "usage")}
                        for mode, row in pair.items()}})
    result = {
        "identical_frozen_manifest": True, "tasks": len(CASES),
        "thinking_only_pass": sum(row["thinking"]["passed"] and not row["fast"]["passed"] for row in rows),
        "fast_only_pass": sum(row["fast"]["passed"] and not row["thinking"]["passed"] for row in rows),
        "both_pass": sum(row["fast"]["passed"] and row["thinking"]["passed"] for row in rows),
        "both_fail": sum(not row["fast"]["passed"] and not row["thinking"]["passed"] for row in rows),
        "summary": {mode: report["summary"] for mode, report in reports.items()},
        "cases": rows,
        "interpretation_limit": "small single-run coding baseline; not a modeling ablation or production reliability certification",
    }
    (parent / "paired_comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("output/intern_coding_v0_20261003"))
    parser.add_argument("--mode", choices=("thinking", "fast", "both"), default="both")
    parser.add_argument("--skip-drafts", action="store_true")
    args = parser.parse_args()
    modes = ("thinking", "fast") if args.mode == "both" else (args.mode,)
    for mode in modes:
        result = analyze_mode(args.output / mode, drafts=not args.skip_drafts)
        print(json.dumps({key: value for key, value in result.items() if key != "cases"}, indent=2))
    if args.mode == "both":
        result = compare(args.output)
        print(json.dumps({key: value for key, value in result.items() if key not in {"cases", "summary"}}, indent=2))


if __name__ == "__main__":
    main()
