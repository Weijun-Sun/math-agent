from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from math_agent.knowledge.taxonomy import router_taxonomy, rule_solvers

SEED_FILE = ROOT / "data" / "candidates" / "subfield_router_seed.jsonl"
BOARD_FILE = ROOT / "docs" / "issues" / "team_assignment_board.md"


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file):
            if not line.strip():
                continue
            item = json.loads(line)
            item.setdefault("idx", line_number)
            rows.append(item)
    return rows


def check_subfield_seed() -> tuple[bool, list[str]]:
    rows = load_jsonl(SEED_FILE)
    errors: list[str] = []
    expected = set(router_taxonomy.subfield_ids())
    got = {str(row.get("subfield", "")) for row in rows}

    missing = sorted(expected - got)
    extra = sorted(got - expected)
    if missing:
        errors.append(f"Missing seed rows for subfields: {', '.join(missing)}")
    if extra:
        errors.append(f"Unknown subfield ids in seed file: {', '.join(extra)}")

    for row in rows:
        problem = str(row.get("problem", ""))
        subject = str(row.get("subject", ""))
        gold_subfield = str(row.get("subfield", ""))
        predicted_subject = router_taxonomy.classify_subject(problem)
        predicted_subfield = router_taxonomy.classify_subfield(problem, predicted_subject)
        if predicted_subject != subject:
            errors.append(
                f"idx={row.get('idx')} subject mismatch: gold={subject}, predicted={predicted_subject}"
            )
        if predicted_subfield != gold_subfield:
            errors.append(
                f"idx={row.get('idx')} subfield mismatch: gold={gold_subfield}, predicted={predicted_subfield}"
            )
    return not errors, errors


def check_registry_alignment() -> tuple[bool, list[str]]:
    errors: list[str] = []
    subfields = set(router_taxonomy.subfield_ids())
    registered = {item.subfield for item in rule_solvers.RULE_SOLVER_REGISTRY}
    missing = sorted(subfields - registered)
    extra = sorted(registered - subfields)
    if missing:
        errors.append(f"Missing registry entries: {', '.join(missing)}")
    if extra:
        errors.append(f"Registry contains unknown subfields: {', '.join(extra)}")
    return not errors, errors


def check_board() -> tuple[bool, list[str]]:
    if not BOARD_FILE.exists():
        return False, [f"Missing board file: {BOARD_FILE}"]
    text = BOARD_FILE.read_text(encoding="utf-8")
    required = [
        "A 缁勶細Router / Extract",
        "B 缁勶細Rule / CAS",
        "C 缁勶細Generator / Verifier",
        "D 缁勶細Evaluation / Ledger",
    ]
    missing = [item for item in required if item not in text]
    if missing:
        return False, [f"Board missing sections: {', '.join(missing)}"]
    return True, []


def main() -> int:
    checks = [
        ("seed", check_subfield_seed),
        ("registry", check_registry_alignment),
        ("board", check_board),
    ]

    failed = False
    for name, func in checks:
        ok, errors = func()
        status = "OK" if ok else "FAIL"
        print(f"[{status}] {name}")
        for error in errors:
            print(f"  - {error}")
        failed = failed or (not ok)

    if failed:
        print("\nScaffold is not ready yet.")
        return 1

    print("\nScaffold is ready for team task pickup.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

