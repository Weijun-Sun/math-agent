"""Independent gates for the persistent CodeAgent, with frozen before/after data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiment.codeagent_thinking_diagnostics import diagnose


def read(directory):
    return json.loads((directory / "report.json").read_text(encoding="utf-8"))


def gate(successes, total, threshold, complete, *, maximum=False):
    rate = successes / total if total else None
    passed = complete and rate is not None and (rate <= threshold if maximum else rate >= threshold)
    return {"count": successes, "total": total, "rate": rate, "threshold": threshold,
            "status": "UNMEASURED" if not complete or not total else "PASS" if passed else "FAIL"}


def summary(report):
    return {key: report[key] for key in ("completed", "planned", "passed", "semantic_correct",
        "unsupported_results", "crashes", "total_tokens", "total_seconds", "complete")}


def evaluate(before, after, repeat, robust, engineering, *, same_main_manifest, same_runtime,
             diagnostics=None):
    gates = {"same_main_conditions": {"status": "PASS" if same_main_manifest else "FAIL"},
             "same_runtime_for_repeats": {"status": "PASS" if same_runtime else "FAIL"}}
    for name, report, target in (("main", after, .85), ("repeat", repeat, .80), ("robust", robust, .80)):
        total = report["completed"]
        complete = report["complete"] and report["planned"] == 10
        gates[name + "_full_computational_success"] = gate(report["passed"], total, target, complete)
        gates[name + "_semantic_correctness"] = gate(report["semantic_correct"], total, target, complete)
        gates[name + "_unsupported_results"] = gate(report["unsupported_results"], total, 0, complete, maximum=True)
        gates[name + "_crashes"] = gate(report["crashes"], total, 0, complete, maximum=True)
        over = sum(row["seconds"] > 301 for row in report["cases"])
        gates[name + "_300s_task_budget"] = gate(over, total, 0, complete, maximum=True)
        continuity = [row for row in report["cases"] if row.get("prefix_continuity") is not None]
        gates[name + "_context_continuity"] = gate(sum(row["prefix_continuity"] for row in continuity),
                                                  len(continuity), .90, complete)
        audit = (diagnostics or {}).get(name, {})
        maintenance = audit.get("maintenance_integrity", {})
        recovery = audit.get("seeded_failure_recovery", {})
        gates[name + "_maintenance_integrity"] = gate(maintenance.get("count", 0),
            maintenance.get("total", 0), target, complete and bool(audit))
        gates[name + "_seeded_failure_recovery"] = gate(recovery.get("count", 0),
            recovery.get("total", 0), target, complete and bool(audit))
    gates["engineering_fault_stress"] = gate(engineering["passed"], engineering["completed"], .80,
                                             engineering["completed"] >= 100)
    return {"status": "PASS" if all(g["status"] == "PASS" for g in gates.values()) else "NOT_ACCEPTED",
            "gates": gates, "before": summary(before), "after": summary(after),
            "repeat": summary(repeat), "robust": summary(robust), "capability_diagnostics": diagnostics,
            "before_after": {"full_success_delta": after["passed"] - before["passed"],
                             "semantic_success_delta": after["semantic_correct"] - before["semantic_correct"],
                             "tokens_delta": after["total_tokens"] - before["total_tokens"],
                             "seconds_delta": after["total_seconds"] - before["total_seconds"]},
            "limitations": ["Ten-task proportions are not statistical proof of production reliability.",
                "Executed assertions are evidence of checking, not an oracle of mathematical truth.",
                "Oracle probes are external and run after the task; they never enter model context.",
                "Engineering stress uses scripted clients and is not LLM accuracy.",
                "Sandbox still needs OS/container isolation for adversarial untrusted code.",
                "This acceptance does not cover main Reasoner, Skill, or finalizer."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "repeat", "robust", "engineering", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    reports = [read(directory) for directory in (args.before, args.after, args.repeat, args.robust)]
    engineering = json.loads(args.engineering.read_text(encoding="utf-8"))
    same_main = reports[0]["manifest_sha256"] == reports[1]["manifest_sha256"]
    runtime = [(directory / "sources.json").read_bytes() for directory in (args.after, args.repeat, args.robust)]
    report = evaluate(*reports, engineering, same_main_manifest=same_main,
                      same_runtime=all(source == runtime[0] for source in runtime[1:]),
                      diagnostics={name: diagnose(directory) for name, directory in
                                   (("main", args.after), ("repeat", args.repeat), ("robust", args.robust))})
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
