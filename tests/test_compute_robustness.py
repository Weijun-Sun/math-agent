"""Reproducible orchestration benchmark with actual Sandbox executions.

The model responses here are scripted. This measures debugging-loop and
tool-result stability, not live model accuracy on unseen math problems.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver


MODEL = "<modeling_result>Compute the requested full finite target. Use one representation and test the boundary.</modeling_result>"
VERIFY = "<verify_result><reason>All required constraints and executable checks agree with the printed full target.</reason><status>PASS</status></verify_result>"


def code(source: str) -> str:
    return f"<python_code>\n{source}\n</python_code>"


@dataclass(frozen=True)
class Case:
    name: str
    task: str
    expected: str
    program: str
    broken: str = ""


CASES = [
    Case("arithmetic", "Compute 2 + 3 exactly.", "answer = 5",
         "print('answer =', 2 + 3)"),
    Case("large_integer", "Compute Fibonacci index 100 exactly.",
         "answer = 354224848179261915075",
         "a,b=0,1\nfor _ in range(100): a,b=b,a+b\nprint('answer =',a)"),
    Case("enumeration", "Enumerate x in [0,100) divisible by 7.", "answer = 15",
         "def count(n): return sum(x%7==0 for x in range(n))\n"
         "assert count(8)==2\nprint('answer =',count(100))"),
    Case("directed_graph", "Find shortest path 0 to 3 using edges 0->1, 1->3, 0->2, 2->3.",
         "answer = 2", "adj={0:(1,2),1:(3,),2:(3,),3:()}\n"
         "assert 0 not in adj[1]\nfront=[(0,0)];seen={0}\n"
         "for v,d in front:\n    if v==3: break\n"
         "    for w in adj[v]:\n        if w not in seen: seen.add(w);front.append((w,d+1))\n"
         "print('answer =',d)"),
    Case("dp", "Use DP to count unordered coin multisets of 1,3,4 totaling 6.",
         "answer = 4", "def ways(n):\n    dp=[0]*(n+1);dp[0]=1\n"
         "    for c in (1,3,4):\n        for s in range(c,n+1): dp[s]+=dp[s-c]\n"
         "    return dp[n]\nassert ways(3)==2\nprint('answer =',ways(6))"),
    Case("syntax_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "for x in range(3) print(x)"),
    Case("import_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "import os\nprint(os.getcwd())"),
    Case("dunder_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "print('__class__')"),
    Case("runtime_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "print(1/0)"),
    Case("empty_output_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "answer=2+3"),
    Case("representation_repair", "Search a directed graph path from 0 to 2 with integer vertex IDs.",
         "answer = [0, 1, 2]", "adj={0:[1],1:[2],2:[]}\n"
         "path=[0,1,2]\nassert all(v in adj for v in path)\n"
         "assert all(b in adj[a] for a,b in zip(path,path[1:]))\nprint('answer =',path)",
         "adj={0:[1],1:[2],2:[]}\npath=[0,1,2]\nprint(adj[(path[0],0)])"),
    Case("timeout_repair", "Compute the exact sum of 2+3.", "answer = 5",
         "print('answer =', 2 + 3)", "while True:\n    pass"),
    Case("assertion_repair", "Use a recurrence a0=0,a1=1 to find a10.", "answer = 55",
         "a=[0,1]\nfor i in range(2,11): a.append(a[-1]+a[-2])\n"
         "assert a[2]==1\nprint('answer =',a[10])",
         "a=[0,1]\nfor i in range(2,11): a.append(a[-1]+a[-2])\n"
         "assert a[2]==2\nprint('answer =',a[10])"),
]


class ScriptedClient:
    def __init__(self, responses: list[str]) -> None:
        self.responses = responses
        self.labels: list[str] = []
        self.history: list[list[dict[str, Any]]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(kwargs["request_label"])
        self.history.append([dict(message) for message in kwargs["messages"]])
        if not self.responses:
            raise AssertionError("scripted model ran out of responses")
        return {"choices": [{"message": {"content": self.responses.pop(0)},
                             "finish_reason": "stop"}], "usage": {}}


def run_case(case: Case) -> tuple[dict[str, Any], ScriptedClient]:
    responses = [MODEL, code(case.broken or case.program)]
    if case.broken:
        responses.append(code(case.program))
    responses.append(VERIFY)
    client = ScriptedClient(responses)
    result = ComputeSolver(client=client, config=SimpleNamespace(
        intern_model="scripted", compute_max_code_repairs=3,
        compute_max_model_revisions=1, compute_max_total_requests=11,
        compute_timeout_seconds=0.4, compute_session_max_chars=30000,
    )).solve(problem=case.task, task=case.task)
    return result, client


def test_sandbox_stability_benchmark() -> None:
    passed = 0
    first_run = 0
    repaired = 0
    for case in CASES:
        result, client = run_case(case)
        successful = (result["status"] == "validated" and result["result"] == case.expected
                      and result["returncode"] == 0 and result["execution_ok"]
                      and len(result["attempts"]) == 1 + bool(case.broken)
                      and result["attempts"][-1]["execution"]["accepted"]
                      and client.labels.count("compute_verify") == 1
                      and not client.responses)
        print(f"{case.name}: {'PASS' if successful else 'FAIL'}; "
              f"sandbox_runs={len(result['attempts'])}; "
              f"repairs={result['code_repair_count']}; reason={result['rejection_reason']}")
        passed += successful
        first_run += successful and not case.broken
        repaired += successful and bool(case.broken)
    print(f"overall_sandbox_success_rate={passed}/{len(CASES)}={passed/len(CASES):.1%}")
    print(f"first_run_success_rate={first_run}/{len(CASES)}={first_run/len(CASES):.1%}")
    print(f"success_after_repair_rate={repaired}/{sum(bool(c.broken) for c in CASES)}")
    assert passed / len(CASES) >= 0.8
    assert passed == len(CASES)
