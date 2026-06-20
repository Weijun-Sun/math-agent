"""
Offline rule-layer benchmark: compare old regex rules vs new SymPy rules
on data/dev_extra.jsonl (30 problems).

Usage (no API key needed):
    .venv310/bin/python benchmark_rules.py
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import sympy_tools
from user_agent import ReasoningAgent, AgentConfig

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SUBJECT_TO_RULES = {
    "复分析": ["simple_residue"],
    "微积分": ["elementary_calculus"],
    "线性代数": ["linear_algebra_symbolic"],
    "数论": ["number_theory_arithmetic"],
    "组合概率": ["combinatorics_counting"],
    "抽象代数": ["finite_field_generator_count", "cyclic_group_generator_count", "zn_unit_count"],
}

# Mapping: rule_name -> (new_sympy_fn, old_regex_fn on ReasoningAgent)
RULE_FNS = {
    "simple_residue":               (sympy_tools.simple_residue, None),
    "elementary_calculus":        (sympy_tools.elementary_calculus, None),
    "linear_algebra_symbolic":    (sympy_tools.linear_algebra_symbolic, None),
    "number_theory_arithmetic":  (sympy_tools.number_theory_arithmetic, None),
    "inverse_integral_derivative": (sympy_tools.inverse_integral_derivative, None),
    "combinatorics_counting":     (sympy_tools.combinatorics_counting, None),
    "finite_field_generator_count": (None, None),   # pure-integer, unchanged
    "cyclic_group_generator_count": (None, None),
    "zn_unit_count":                (None, None),
}


def make_route(subject: str) -> object:
    """Build a minimal RouteDecision-like dict."""
    class FakeRoute:
        def __init__(self, subject):
            self.subject = subject
            self.rule_priority = []
            self.fallback = "llm"
    return FakeRoute(subject)


# ---------------------------------------------------------------------------
# Main benchmark
# ---------------------------------------------------------------------------

def main():
    problems = []
    with open(Path(__file__).parent / "data/dev_extra.jsonl") as f:
        for line in f:
            if line.strip():
                problems.append(json.loads(line))

    print(f"Loaded {len(problems)} problems\n")
    print("=" * 70)
    print(f"{'idx':4s} {'subject':10s} {'answer':8s} {'sympy':8s} {'regex':8s} {'match':6s}")
    print("-" * 70)

    stats = dict(sympy_hit=0, sympy_correct=0, regex_hit=0, regex_correct=0, total=0)

    for p in problems:
        idx = p["idx"]
        subject = p["subject"]
        answer = str(p["answer"])

        # --- Try SymPy rule ---
        sympy_result = None
        rule_name = None
        for r in SUBJECT_TO_RULES.get(subject, []):
            fn, _ = RULE_FNS[r]
            if fn is None:
                continue
            try:
                result = fn(p["problem"])
                if result is not None:
                    sympy_result = str(result)
                    rule_name = r
                    break
            except Exception:
                continue

        # --- Try regex rule (old, via ReasoningAgent._try_rule_solve fallback) ---
        # We call the full _try_rule_solve which does: SymPy first, then regex fallback
        # To isolate regex-only, we directly call the old methods
        regex_result = None
        agent = ReasoningAgent.__new__(ReasoningAgent)
        agent.config = AgentConfig()

        # Call the OLD regex methods directly (bypassing SymPy)
        old_fns = {
            "simple_residue": agent._simple_residue,
            "elementary_calculus": agent._elementary_calculus,
            "linear_algebra_symbolic": agent._linear_algebra_symbolic,
            "number_theory_arithmetic": agent._number_theory_arithmetic,
            "inverse_integral_derivative": agent._inverse_integral_derivative,
            "combinatorics_counting": agent._combinatorics_counting,
        }
        for r in SUBJECT_TO_RULES.get(subject, []):
            fn = old_fns.get(r)
            if fn is None:
                continue
            try:
                result = fn(p["problem"])
                if result is not None:
                    regex_result = str(result)
                    break
            except Exception:
                continue

        # --- Compare ---
        stats["total"] += 1
        sympy_ok = sympy_result is not None
        regex_ok  = regex_result is not None

        if sympy_ok:
            stats["sympy_hit"] += 1
            if sympy_result == answer:
                stats["sympy_correct"] += 1
                sympy_flag = "✅"
            else:
                sympy_flag = f"❌ got={sympy_result}"
        else:
            sympy_flag = "—"

        if regex_ok:
            stats["regex_hit"] += 1
            if regex_result == answer:
                stats["regex_correct"] += 1
                regex_flag = "✅"
            else:
                regex_flag = f"❌ got={regex_result}"
        else:
            regex_flag = "—"

        print(f"{idx:4d} {subject:10s} {answer:8s} {sympy_flag:8s} {regex_flag:8s}")

    # --- Summary ---
    print("=" * 70)
    total = stats["total"]
    sh = stats["sympy_hit"]
    sc = stats["sympy_correct"]
    rh = stats["regex_hit"]
    rc = stats["regex_correct"]
    print(f"SymPy rules:   {sh}/{total} hit ({sh/total*100:.0f}%), {sc}/{sh} correct ({sc/sh*100:.0f}%)")
    print(f"Regex rules:   {rh}/{total} hit ({rh/total*100:.0f}%), {rc}/{rh} correct ({rc/rh*100:.0f}%)")
    print()


if __name__ == "__main__":
    main()
