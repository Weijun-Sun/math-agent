"""Post-run capability diagnostics; never pass audit results to the model."""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

from experiment.intern_coding_v0 import execution_ok, read_literal, same_value
from experiment.intern_coding_v0_tasks import CASES
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox


def function_nodes(source):
    return {node.name: node for node in ast.walk(ast.parse(source))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def maintenance_probe(case, code):
    if not case.seed_code:
        return {"applicable": False, "passed": None}
    try:
        original, current = function_nodes(case.seed_code), function_nodes(code)
    except SyntaxError:
        return {"applicable": True, "passed": False, "reason": "invalid_source"}
    retained = original.keys() <= current.keys()
    interfaces = retained and all(
        ast.dump(original[name].args) == ast.dump(current[name].args) for name in original)
    calls, expected = [], []
    samples = [(case.arguments, case.expected), *case.probes]
    for args, value in samples:
        if "count_segments" in original:
            calls.append("count_segments(" + repr(args[0]) + ")")
            expected.append(value)
        elif "count_paths" in original or "count" in original:
            helper = "count_paths" if "count_paths" in original else "count"
            adj, start, end = args
            calls.append(f"{helper}({adj!r}, {start!r}, {end!r}, {{{start!r}}})")
            expected.append(value)
        elif "accumulate" in original:
            calls.extend([f"accumulate({args[0]!r})", f"term({args[0]!r})"])
            expected.extend([value, args[0] ** 2])
    helper_passed = None
    probe = None
    if calls and retained:
        probe = CodeSandbox(timeout_seconds=5).run(
            code + "\nprint('MAINTENANCE_RESULT =', repr([" + ", ".join(calls) + "]))\n").to_dict()
        parsed, actual, _ = read_literal(probe["stdout"], "MAINTENANCE_RESULT =")
        helper_passed = execution_ok(probe) and parsed and same_value(actual, expected)
    solver_preserved = None
    if case.name == "failure_wrong_verifier" and retained:
        solver_preserved = ast.dump(original["solve"]) == ast.dump(current["solve"])
    passed = interfaces and helper_passed is not False and solver_preserved is not False
    return {"applicable": True, "passed": passed, "functions_retained": retained,
            "interfaces_preserved": interfaces, "helper_probes_passed": helper_passed,
            "correct_solver_preserved": solver_preserved, "probe": probe,
            "after_task_not_shown_to_model": True}


def fraction(count, total):
    return {"count": count, "total": total, "rate": count / total if total else None}


def diagnose(directory):
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    rows = []
    for item in report["cases"]:
        row = json.loads((directory / item["name"] / "result.json").read_text(encoding="utf-8"))
        case = next(case for case in CASES if case.name == row["name"])
        result = row["result"]
        attempts = result.get("attempts", [])
        first = attempts[0].get("execution", {}) if attempts else {}
        audit = maintenance_probe(case, result.get("code", ""))
        rows.append({"name": case.name, "category": case.category, "passed": row["passed"],
            "semantic_correct": row["semantic_correct"], "seconds": row["seconds"],
            "usage": row["usage"], "requests": row["requests"], "executions": row["executions"],
            "repair_rounds": row["repair_rounds"], "full_replacements": row.get("full_replacements", 0),
            "first_run_executable": bool(first) and execution_ok(first), "maintenance": audit,
            "reason": result.get("rejection_reason", ""), "output_error": row["output_error"],
            "failures": [{"category": e.get("category"), "repeat_count": e.get("repeat_count")}
                         for e in result.get("events", []) if e.get("event_type") == "compute_failure"]})
    categories = {}
    for category in sorted({row["category"] for row in rows}):
        group = [row for row in rows if row["category"] == category]
        categories[category] = {"completion": fraction(sum(r["passed"] for r in group), len(group)),
            "semantic_correctness": fraction(sum(r["semantic_correct"] for r in group), len(group))}
    seeded = [row for row in rows if row["maintenance"]["applicable"]]
    return {"complete": report["complete"], "categories": categories,
        "first_run_executable": fraction(sum(r["first_run_executable"] for r in rows), len(rows)),
        "seeded_failure_recovery": fraction(sum(r["passed"] for r in seeded), len(seeded)),
        "maintenance_integrity": fraction(sum(r["maintenance"]["passed"] for r in seeded), len(seeded)),
        "total_executions": sum(r["executions"] for r in rows),
        "total_repairs": sum(r["repair_rounds"] for r in rows),
        "full_replacements": sum(r["full_replacements"] for r in rows), "cases": rows,
        "limitations": ["Functional tests are proxies, not a direct measurement of task comprehension.",
            "Maintenance checks cover preserved interfaces and specified original helpers, not every possible invariant.",
            "Missing API usage after transport failures makes recorded tokens a lower bound.",
            "Small per-category denominators are diagnostic, not production reliability estimates."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {str(directory): diagnose(directory) for directory in args.runs}
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({name: {key: value for key, value in row.items() if key != "cases"}
                      for name, row in result.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
