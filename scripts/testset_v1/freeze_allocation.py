"""Reproduce the frozen Testset 1.0 quota with exact arithmetic.

The source profile is evidence, not an editable tuning knob.  The generated
allocation is deterministic, including the final tie between equal remainders.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = ROOT / "data" / "eval_datasets" / "testset_v1" / "contest_distribution.json"
DEFAULT_OUTPUT = ROOT / "data" / "eval_datasets" / "testset_v1" / "allocation.json"


def _canonical_counts(categories: List[Dict[str, Any]]) -> bytes:
    payload = [[row["module_slug"], row["count"]] for row in categories]
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def build_allocation(profile: Dict[str, Any], target_total: int = 2000) -> Dict[str, Any]:
    categories = profile["categories"]
    source_total = profile["total"]
    if len(categories) != profile["category_count"]:
        raise ValueError("category_count does not match categories")
    if sum(row["count"] for row in categories) != source_total:
        raise ValueError("source category counts do not sum to profile total")

    counts_hash = hashlib.sha256(_canonical_counts(categories)).hexdigest()
    if counts_hash != profile["canonical_counts_sha256"]:
        raise ValueError("canonical source counts hash does not match frozen profile")

    working = []
    for row in categories:
        exact = Fraction(target_total * row["count"], source_total)
        floor = exact.numerator // exact.denominator
        working.append({**row, "exact": exact, "floor": floor, "remainder": exact - floor})

    seats_left = target_total - sum(row["floor"] for row in working)
    ranked = sorted(
        working,
        key=lambda row: (-row["remainder"], -row["count"], row["order"]),
    )
    winners = {row["module_slug"] for row in ranked[:seats_left]}

    allocations = []
    for row in sorted(working, key=lambda item: item["order"]):
        target = row["floor"] + int(row["module_slug"] in winners)
        allocations.append(
            {
                "order": row["order"],
                "module": row["module"],
                "module_slug": row["module_slug"],
                "contest_count": row["count"],
                "contest_share": str(Fraction(row["count"], source_total)),
                "target_count": target,
            }
        )

    if sum(row["target_count"] for row in allocations) != target_total:
        raise AssertionError("generated allocation does not sum to target total")

    return {
        "dataset": "Intern-S Math Agent Hard Testset 1.0",
        "status": "allocation_frozen",
        "target_total": target_total,
        "source_distribution": {
            "profile_id": profile["profile_id"],
            "profile_path": "data/eval_datasets/testset_v1/contest_distribution.json",
            "canonical_counts_sha256": counts_hash,
            "total": source_total,
            "evidence": "User-supplied contest distribution table; the official challenge PDF independently confirms 112 questions across 18 subfields.",
        },
        "allocation_method": {
            "name": "Hamilton largest remainder",
            "formula": f"exact_quota = {target_total} * contest_count / {source_total}",
            "remainder_seats": seats_left,
            "tie_break": [
                "larger fractional remainder first",
                "larger original contest_count first",
                "earlier fixed contest order first",
            ],
        },
        "allocations": allocations,
    }


def render_allocation(allocation: Dict[str, Any]) -> bytes:
    """Render stable LF-only bytes with compact allocation rows.

    The release contract hashes file bytes, so relying on the host platform's
    implicit newline translation would make an otherwise identical allocation
    hash differently on Windows and Linux.
    """

    lines: List[str] = ["{"]
    items = list(allocation.items())
    for key, value in items:
        if key == "allocations":
            lines.append('  "allocations": [')
            for index, row in enumerate(value):
                suffix = "," if index < len(value) - 1 else ""
                rendered_row = json.dumps(row, ensure_ascii=False, separators=(", ", ": "))
                lines.append(f"    {rendered_row}{suffix}")
            lines.append("  ]")
            continue

        rendered_value = json.dumps(value, ensure_ascii=False, indent=2).splitlines()
        if len(rendered_value) == 1:
            lines.append(f"  {json.dumps(key, ensure_ascii=False)}: {rendered_value[0]},")
            continue
        lines.append(f"  {json.dumps(key, ensure_ascii=False)}: {rendered_value[0]}")
        lines.extend(f"  {line}" for line in rendered_value[1:-1])
        lines.append(f"  {rendered_value[-1]},")

    lines.append("}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--target-total", type=int, default=2000)
    parser.add_argument("--check", action="store_true", help="Fail if output differs; do not write.")
    args = parser.parse_args()

    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    generated = build_allocation(profile, args.target_total)
    rendered = render_allocation(generated)

    if args.check:
        current = json.loads(args.output.read_text(encoding="utf-8"))
        if current != generated:
            raise SystemExit("frozen allocation differs from reproducible output")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
