"""Record a real pre/post runtime fault test; unmeasured gates remain unavailable."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "math_agent/agent_algorithms/agents/thinking"


def source_hashes() -> dict[str, str]:
    paths = [*CORE.rglob("*.py"), *CORE.rglob("*.md"),
             ROOT / "math_agent/agent_algorithms/state.py", ROOT / "main.py", ROOT / "user_agent.py"]
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    junit = args.output / f"{args.label}.xml"
    command = [sys.executable, "-m", "pytest", "-q", "tests/test_core_solver_v1_faults.py",
               f"--junitxml={junit.resolve()}"]
    before = source_hashes()
    started = time.monotonic()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=300)
    cases = []
    for case in ET.parse(junit).getroot().iter("testcase"):
        failure = case.find("failure")
        error = case.find("error")
        cases.append({"name": case.attrib["name"],
                      "passed": failure is None and error is None,
                      "failure": failure.attrib.get("message", "") if failure is not None else
                                 error.attrib.get("message", "") if error is not None else ""})
    report = {
        "label": args.label, "created_at": datetime.now(timezone.utc).isoformat(),
        "evidence_type": "offline_fault_regression_not_live_accuracy",
        "command": command, "returncode": result.returncode,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "passed": sum(case["passed"] for case in cases), "total": len(cases), "cases": cases,
        "source_hashes": before, "source_unchanged_during_run": before == source_hashes(),
        "acceptance": {"Gate_A": "UNMEASURED", "Gate_B": "UNMEASURED",
                       "Gate_C": "UNMEASURED", "Gate_D_live": "UNMEASURED",
                       "final_accuracy_non_degradation": "UNMEASURED",
                       "hidden_generalization": "UNMEASURED", "ready": False},
        "pytest_output": result.stdout + result.stderr,
    }
    target = args.output / f"{args.label}.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{args.label}: {report['passed']}/{report['total']} fault regressions passed; {target}")
    print(result.stdout[-3000:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
