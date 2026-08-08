"""Expand the frozen 2,000-slot authoring queue into 6,000 private attempts.

This artifact is a metadata-only authoring and screening plan, not a question
set.  Every target slot receives exactly three genuinely distinct mechanism
sets and remains in one selection group whose final-selection cap is one.
Consequently downstream review may compare three alternatives without ever
allowing more than 2,000 final targets into the freeze stage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

try:  # Works both as ``python -m`` and as a directly invoked sibling script.
    from scripts.testset_v1 import build_authoring_queue as authoring
except ModuleNotFoundError:  # pragma: no cover - direct-script import path
    import build_authoring_queue as authoring  # type: ignore[no-redef]


ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = ROOT / "data" / "eval_datasets" / "testset_v1"
DEFAULT_ALLOCATION = DATA_ROOT / "allocation.json"
DEFAULT_AUTHORING_QUEUE = ROOT / "tmp" / "testset_v1_authoring_queue" / "authoring_queue.jsonl"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_candidate_attempts"

PLAN_VERSION = "candidate-attempt-plan-v1"
ATTEMPTS_PER_TARGET = 3
FINAL_SELECTION_CAP_PER_TARGET = 1
EXISTING_SCREEN_MECHANISM = "existing_statement_blind_rescreen"
SUBSTANTIVE_MECHANISMS = frozenset(
    mechanism
    for mechanisms in authoring.MECHANISMS.values()
    for mechanism in mechanisms
)
ATTEMPT_KIND_STATUS = {
    "incumbent_existing_blind_rescreen": "awaiting_fixed_model_blind_rescreen",
    "incumbent_substantive_alternative_1": "awaiting_substantive_authoring",
    "incumbent_substantive_alternative_2": "awaiting_substantive_authoring",
    "substantive_authoring_primary": "awaiting_substantive_authoring",
    "substantive_authoring_alternative_1": "awaiting_substantive_authoring",
    "substantive_authoring_alternative_2": "awaiting_substantive_authoring",
}

ATTEMPT_ROW_KEYS = {
    "attempt_id",
    "attempt_index",
    "attempt_kind",
    "attempt_status",
    "authoring_queue_sha256",
    "final_selection_cap",
    "final_selection_status",
    "mechanism_plan",
    "minimum_independent_gold_derivations",
    "module_slug",
    "mother_group",
    "plan_fingerprint",
    "plan_version",
    "queue_row_sha256",
    "requires_blind_reviewers",
    "requires_model_screening",
    "selection_group_id",
    "source_id",
    "source_locator_hash",
    "target_module_slot",
    "target_slot_id",
    "uses_existing_statement",
}

HEX64 = re.compile(r"^[0-9a-f]{64}$")
SAFE_TOKEN = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")
ATTEMPT_ID = re.compile(r"^CA-AQ-[0-9]{4}-0[1-3]$")
TARGET_ID = re.compile(r"^AQ-[0-9]{4}$")
SELECTION_ID = re.compile(r"^SG-[0-9a-f]{24}$")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_row_sha256(row: Mapping[str, Any]) -> str:
    return sha256_text(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def load_json(path: Path) -> Dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object in {path}")
    return value


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"expected JSON object at {path}:{line_number}")
            rows.append(value)
    return rows


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_jsonl(rows: Iterable[Mapping[str, Any]]) -> str:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    )


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def allocation_counts(allocation: Mapping[str, Any]) -> Dict[str, int]:
    rows = allocation.get("allocations")
    if not isinstance(rows, list) or not rows:
        raise ValueError("allocation must contain a non-empty allocations list")
    counts: Dict[str, int] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("allocation rows must be objects")
        module_slug = row.get("module_slug")
        target_count = row.get("target_count")
        if module_slug not in authoring.MECHANISMS or not isinstance(target_count, int) or target_count <= 0:
            raise ValueError(f"invalid allocation row: {row}")
        if module_slug in counts:
            raise ValueError(f"duplicate allocation module {module_slug}")
        counts[module_slug] = target_count
    declared_total = allocation.get("target_total")
    if declared_total is not None and declared_total != sum(counts.values()):
        raise ValueError("allocation target_total does not match module counts")
    return counts


def validate_authoring_queue(
    rows: Sequence[Dict[str, Any]], allocation: Mapping[str, Any]
) -> List[Dict[str, Any]]:
    """Validate the exact target layer and return it in frozen module order."""

    authoring.validate_no_text(rows)
    expected = allocation_counts(allocation)
    if len(rows) != sum(expected.values()):
        raise ValueError(f"authoring queue size mismatch: expected {sum(expected.values())}, found {len(rows)}")
    actual = Counter(row.get("module_slug") for row in rows)
    if actual != Counter(expected):
        raise ValueError(f"authoring queue module mismatch: {dict(actual)}")

    slot_ids = [row.get("slot_id") for row in rows]
    if any(not isinstance(slot_id, str) or not TARGET_ID.fullmatch(slot_id) for slot_id in slot_ids):
        raise ValueError("authoring queue contains an invalid slot_id")
    if len(set(slot_ids)) != len(slot_ids):
        raise ValueError("authoring queue contains duplicate slot_id values")

    module_order = {
        row["module_slug"]: index
        for index, row in enumerate(allocation["allocations"])
    }
    ordered = sorted(rows, key=lambda row: (module_order[row["module_slug"]], row["module_slot"]))
    expected_global = 1
    for module_slug, target_count in expected.items():
        module_rows = [row for row in ordered if row["module_slug"] == module_slug]
        module_slots = [row.get("module_slot") for row in module_rows]
        if module_slots != list(range(1, target_count + 1)):
            raise ValueError(f"authoring queue module_slot sequence is invalid for {module_slug}")
        for row in module_rows:
            if row["slot_id"] != f"AQ-{expected_global:04d}":
                raise ValueError("authoring queue slot_id order does not match frozen allocation order")
            expected_global += 1
            mother = row["mother_source"]
            locator = mother.get("source_locator_hash")
            if not isinstance(locator, str) or not HEX64.fullmatch(locator):
                raise ValueError(f"invalid source locator hash in {row['slot_id']}")

    locator_hashes = [row["mother_source"]["source_locator_hash"] for row in ordered]
    if len(set(locator_hashes)) != len(locator_hashes):
        raise ValueError("authoring queue reuses a mother source locator")
    return ordered


def _substantive_plans(row: Mapping[str, Any]) -> List[List[str]]:
    """Return three set-distinct two-mechanism plans for a new target."""

    module_slug = str(row["module_slug"])
    allowed = list(authoring.MECHANISMS[module_slug])
    required = row.get("required_transformation_mechanisms")
    if not isinstance(required, list) or len(required) != 2 or len(set(required)) != 2:
        raise ValueError(f"{row['slot_id']} must prescribe exactly two distinct mechanisms")
    if any(mechanism not in allowed for mechanism in required):
        raise ValueError(f"{row['slot_id']} prescribes a mechanism outside its module allowlist")
    remaining = [mechanism for mechanism in allowed if mechanism not in required]
    if len(remaining) != 2:
        raise ValueError(f"{row['slot_id']} module must expose four unique mechanisms")
    plans = [list(required), [required[0], remaining[0]], [required[1], remaining[1]]]
    if len({frozenset(plan) for plan in plans}) != ATTEMPTS_PER_TARGET:
        raise ValueError(f"{row['slot_id']} did not produce three set-distinct plans")
    return plans


def _incumbent_plans(row: Mapping[str, Any]) -> List[List[str]]:
    """Return one existing-statement screen and two substantive alternatives."""

    if row.get("required_transformation_mechanisms") != []:
        raise ValueError(f"incumbent {row['slot_id']} must not claim a prior transformation")
    choices = list(authoring.MECHANISMS[str(row["module_slug"])])
    if len(choices) != 4 or len(set(choices)) != 4:
        raise ValueError(f"{row['module_slug']} must expose four unique mechanisms")
    offset = (int(row["module_slot"]) - 1) % len(choices)
    rotated = choices[offset:] + choices[:offset]
    return [[EXISTING_SCREEN_MECHANISM], rotated[:2], rotated[2:]]


def _attempt_specs(row: Mapping[str, Any]) -> List[Tuple[str, str, bool, List[str]]]:
    incumbent = row["mother_source"]["mother_group"] == "hardest_180_incumbent"
    if incumbent:
        plans = _incumbent_plans(row)
        return [
            ("incumbent_existing_blind_rescreen", "awaiting_fixed_model_blind_rescreen", True, plans[0]),
            ("incumbent_substantive_alternative_1", "awaiting_substantive_authoring", False, plans[1]),
            ("incumbent_substantive_alternative_2", "awaiting_substantive_authoring", False, plans[2]),
        ]
    plans = _substantive_plans(row)
    return [
        ("substantive_authoring_primary", "awaiting_substantive_authoring", False, plans[0]),
        ("substantive_authoring_alternative_1", "awaiting_substantive_authoring", False, plans[1]),
        ("substantive_authoring_alternative_2", "awaiting_substantive_authoring", False, plans[2]),
    ]


def build_attempts(
    queue_rows: Sequence[Dict[str, Any]],
    allocation: Mapping[str, Any],
    authoring_queue_sha256: str,
) -> List[Dict[str, Any]]:
    if not HEX64.fullmatch(authoring_queue_sha256):
        raise ValueError("authoring_queue_sha256 must be a lowercase SHA-256 digest")
    ordered = validate_authoring_queue(queue_rows, allocation)
    attempts: List[Dict[str, Any]] = []
    for row in ordered:
        slot_id = row["slot_id"]
        mother = row["mother_source"]
        queue_row_sha = canonical_row_sha256(row)
        selection_group = f"SG-{sha256_text(f'{authoring_queue_sha256}|{slot_id}')[:24]}"
        for attempt_index, (kind, status, existing, mechanisms) in enumerate(_attempt_specs(row), start=1):
            fingerprint_material = {
                "plan_version": PLAN_VERSION,
                "queue_row_sha256": queue_row_sha,
                "attempt_index": attempt_index,
                "attempt_kind": kind,
                "mechanism_plan": mechanisms,
            }
            attempts.append(
                {
                    "attempt_id": f"CA-{slot_id}-{attempt_index:02d}",
                    "attempt_index": attempt_index,
                    "attempt_kind": kind,
                    "attempt_status": status,
                    "authoring_queue_sha256": authoring_queue_sha256,
                    "final_selection_cap": FINAL_SELECTION_CAP_PER_TARGET,
                    "final_selection_status": "unselected",
                    "mechanism_plan": mechanisms,
                    "minimum_independent_gold_derivations": row["minimum_independent_gold_derivations"],
                    "module_slug": row["module_slug"],
                    "mother_group": mother["mother_group"],
                    "plan_fingerprint": canonical_row_sha256(fingerprint_material),
                    "plan_version": PLAN_VERSION,
                    "queue_row_sha256": queue_row_sha,
                    "requires_blind_reviewers": row["requires_blind_reviewers"],
                    "requires_model_screening": row["requires_model_screening"],
                    "selection_group_id": selection_group,
                    "source_id": mother["source_id"],
                    "source_locator_hash": mother["source_locator_hash"],
                    "target_module_slot": row["module_slot"],
                    "target_slot_id": slot_id,
                    "uses_existing_statement": existing,
                }
            )
    validate_attempts(attempts, ordered, allocation, authoring_queue_sha256)
    return attempts


def validate_attempts(
    attempts: Sequence[Dict[str, Any]],
    queue_rows: Sequence[Dict[str, Any]],
    allocation: Mapping[str, Any],
    authoring_queue_sha256: str,
) -> None:
    """Enforce the 3x plan, group cap, mechanism diversity, and safe allowlist."""

    expected = allocation_counts(allocation)
    expected_attempts = sum(expected.values()) * ATTEMPTS_PER_TARGET
    if len(attempts) != expected_attempts:
        raise ValueError(f"attempt count mismatch: expected {expected_attempts}, found {len(attempts)}")
    if Counter(row.get("module_slug") for row in attempts) != Counter(
        {module: count * ATTEMPTS_PER_TARGET for module, count in expected.items()}
    ):
        raise ValueError("attempt module counts are not exactly three times the target counts")

    queue_by_id = {row["slot_id"]: row for row in queue_rows}
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    attempt_ids = set()
    fingerprints = set()
    for row in attempts:
        unexpected = set(row) - ATTEMPT_ROW_KEYS
        missing = ATTEMPT_ROW_KEYS - set(row)
        if unexpected or missing:
            raise ValueError(f"attempt metadata allowlist violation: unexpected={sorted(unexpected)}, missing={sorted(missing)}")
        attempt_id = row["attempt_id"]
        if not isinstance(attempt_id, str) or not ATTEMPT_ID.fullmatch(attempt_id) or attempt_id in attempt_ids:
            raise ValueError(f"invalid or duplicate attempt_id {attempt_id}")
        attempt_ids.add(attempt_id)
        target_id = row["target_slot_id"]
        if target_id not in queue_by_id:
            raise ValueError(f"attempt references unknown target {target_id}")
        if row["module_slug"] != queue_by_id[target_id]["module_slug"]:
            raise ValueError(f"attempt module mismatch for {attempt_id}")
        if row["target_module_slot"] != queue_by_id[target_id]["module_slot"]:
            raise ValueError(f"attempt module slot mismatch for {attempt_id}")
        if row["authoring_queue_sha256"] != authoring_queue_sha256:
            raise ValueError(f"attempt queue hash mismatch for {attempt_id}")
        if row["queue_row_sha256"] != canonical_row_sha256(queue_by_id[target_id]):
            raise ValueError(f"attempt row hash mismatch for {attempt_id}")
        if row["source_locator_hash"] != queue_by_id[target_id]["mother_source"]["source_locator_hash"]:
            raise ValueError(f"attempt source locator mismatch for {attempt_id}")
        if row["mother_group"] != queue_by_id[target_id]["mother_source"]["mother_group"]:
            raise ValueError(f"attempt mother group mismatch for {attempt_id}")
        if row["source_id"] != queue_by_id[target_id]["mother_source"]["source_id"]:
            raise ValueError(f"attempt source id mismatch for {attempt_id}")
        if row["attempt_index"] not in {1, 2, 3} or attempt_id != f"CA-{target_id}-{row['attempt_index']:02d}":
            raise ValueError(f"attempt id/index mismatch for {attempt_id}")
        attempt_kind = row["attempt_kind"]
        if attempt_kind not in ATTEMPT_KIND_STATUS or row["attempt_status"] != ATTEMPT_KIND_STATUS[attempt_kind]:
            raise ValueError(f"attempt kind/status mismatch for {attempt_id}")
        if not SAFE_TOKEN.fullmatch(row["module_slug"]):
            raise ValueError(f"unsafe module token in {attempt_id}")
        if not SAFE_TOKEN.fullmatch(row["mother_group"]) or not SAFE_TOKEN.fullmatch(row["source_id"]):
            raise ValueError(f"unsafe source token in {attempt_id}")
        for hash_key in ("authoring_queue_sha256", "plan_fingerprint", "queue_row_sha256", "source_locator_hash"):
            if not isinstance(row[hash_key], str) or not HEX64.fullmatch(row[hash_key]):
                raise ValueError(f"invalid {hash_key} in {attempt_id}")
        if row["plan_fingerprint"] in fingerprints:
            raise ValueError("duplicate attempt plan fingerprint")
        fingerprints.add(row["plan_fingerprint"])
        expected_fingerprint = canonical_row_sha256(
            {
                "plan_version": PLAN_VERSION,
                "queue_row_sha256": row["queue_row_sha256"],
                "attempt_index": row["attempt_index"],
                "attempt_kind": attempt_kind,
                "mechanism_plan": row["mechanism_plan"],
            }
        )
        if row["plan_fingerprint"] != expected_fingerprint:
            raise ValueError(f"attempt plan fingerprint mismatch for {attempt_id}")
        if row["plan_version"] != PLAN_VERSION:
            raise ValueError(f"unknown plan version in {attempt_id}")
        if row["final_selection_cap"] != 1 or row["final_selection_status"] != "unselected":
            raise ValueError(f"selection cap violation in {attempt_id}")
        if not isinstance(row["selection_group_id"], str) or not SELECTION_ID.fullmatch(row["selection_group_id"]):
            raise ValueError(f"invalid selection group in {attempt_id}")
        expected_group = f"SG-{sha256_text(f'{authoring_queue_sha256}|{target_id}')[:24]}"
        if row["selection_group_id"] != expected_group:
            raise ValueError(f"selection group is not bound to target {attempt_id}")
        if row["minimum_independent_gold_derivations"] != queue_by_id[target_id]["minimum_independent_gold_derivations"]:
            raise ValueError(f"gold derivation requirement mismatch for {attempt_id}")
        if row["requires_blind_reviewers"] != queue_by_id[target_id]["requires_blind_reviewers"]:
            raise ValueError(f"reviewer requirement mismatch for {attempt_id}")
        if row["requires_model_screening"] is not True or queue_by_id[target_id]["requires_model_screening"] is not True:
            raise ValueError(f"model-screen requirement mismatch for {attempt_id}")
        if not isinstance(row["uses_existing_statement"], bool):
            raise ValueError(f"existing-statement flag is not boolean in {attempt_id}")
        mechanism_plan = row["mechanism_plan"]
        if not isinstance(mechanism_plan, list) or not mechanism_plan or len(mechanism_plan) != len(set(mechanism_plan)):
            raise ValueError(f"invalid mechanism plan in {attempt_id}")
        if any(mechanism not in SUBSTANTIVE_MECHANISMS | {EXISTING_SCREEN_MECHANISM} for mechanism in mechanism_plan):
            raise ValueError(f"unknown mechanism in {attempt_id}")
        module_mechanisms = set(authoring.MECHANISMS[row["module_slug"]])
        if row["uses_existing_statement"]:
            if mechanism_plan != [EXISTING_SCREEN_MECHANISM]:
                raise ValueError(f"existing-screen mechanism mismatch in {attempt_id}")
        elif any(mechanism not in module_mechanisms for mechanism in mechanism_plan):
            raise ValueError(f"cross-module mechanism in {attempt_id}")
        groups[target_id].append(row)

    if set(groups) != set(queue_by_id):
        raise ValueError("attempt plan does not cover every target slot")
    for target_id, target_attempts in groups.items():
        target_attempts.sort(key=lambda row: row["attempt_index"])
        if [row["attempt_index"] for row in target_attempts] != [1, 2, 3]:
            raise ValueError(f"target {target_id} does not have attempt indices 1, 2, 3")
        expected_specs = _attempt_specs(queue_by_id[target_id])
        actual_specs = [
            (
                row["attempt_kind"],
                row["attempt_status"],
                row["uses_existing_statement"],
                row["mechanism_plan"],
            )
            for row in target_attempts
        ]
        if actual_specs != expected_specs:
            raise ValueError(f"target {target_id} attempts differ from the reproducible plan")
        if len({row["selection_group_id"] for row in target_attempts}) != 1:
            raise ValueError(f"target {target_id} spans multiple selection groups")
        if len({frozenset(row["mechanism_plan"]) for row in target_attempts}) != 3:
            raise ValueError(f"target {target_id} lacks three set-distinct mechanism plans")
        incumbent = queue_by_id[target_id]["mother_source"]["mother_group"] == "hardest_180_incumbent"
        existing_attempts = [row for row in target_attempts if row["uses_existing_statement"]]
        if incumbent:
            if len(existing_attempts) != 1:
                raise ValueError(f"incumbent {target_id} must have one existing-statement attempt")
            existing = existing_attempts[0]
            if existing["mechanism_plan"] != [EXISTING_SCREEN_MECHANISM] or existing["attempt_index"] != 1:
                raise ValueError(f"incumbent {target_id} existing-screen attempt is malformed")
            substantive = [row for row in target_attempts if not row["uses_existing_statement"]]
            if len(substantive) != 2 or any(len(row["mechanism_plan"]) != 2 for row in substantive):
                raise ValueError(f"incumbent {target_id} must have two substantive alternatives")
        elif existing_attempts or any(len(row["mechanism_plan"]) != 2 for row in target_attempts):
            raise ValueError(f"new target {target_id} must have three substantive two-mechanism attempts")


def build_summary(
    attempts: Sequence[Dict[str, Any]],
    allocation: Mapping[str, Any],
    authoring_queue_path: Path,
    allocation_path: Path,
    attempt_plan_sha256: str,
) -> Dict[str, Any]:
    expected = allocation_counts(allocation)
    target_ids = {row["target_slot_id"] for row in attempts}
    incumbent_targets = {
        row["target_slot_id"]
        for row in attempts
        if row["mother_group"] == "hardest_180_incumbent"
    }
    existing_count = sum(row["uses_existing_statement"] for row in attempts)
    return {
        "status": "candidate_attempt_plan_not_testset",
        "plan_version": PLAN_VERSION,
        "target_slot_count": len(target_ids),
        "attempt_count": len(attempts),
        "attempts_per_target_slot": ATTEMPTS_PER_TARGET,
        "final_selection_cap_per_target_slot": FINAL_SELECTION_CAP_PER_TARGET,
        "maximum_final_selections": len(target_ids),
        "module_target_counts": dict(sorted(expected.items())),
        "module_attempt_counts": dict(sorted(Counter(row["module_slug"] for row in attempts).items())),
        "attempt_kind_counts": dict(sorted(Counter(row["attempt_kind"] for row in attempts).items())),
        "incumbent_target_slot_count": len(incumbent_targets),
        "incumbent_attempt_count": sum(row["target_slot_id"] in incumbent_targets for row in attempts),
        "existing_statement_attempt_count": existing_count,
        "substantive_transformation_attempt_count": len(attempts) - existing_count,
        "authoring_queue_sha256": sha256_file(authoring_queue_path),
        "allocation_sha256": sha256_file(allocation_path),
        "attempt_plan_sha256": attempt_plan_sha256,
        "contains_problem_text": False,
        "contains_gold_text": False,
        "final_candidate_count": 0,
    }


def run(args: argparse.Namespace) -> int:
    allocation = load_json(args.allocation)
    queue_rows = load_jsonl(args.authoring_queue)
    queue_sha = sha256_file(args.authoring_queue)
    attempts = build_attempts(queue_rows, allocation, queue_sha)
    attempt_text = render_jsonl(attempts)
    attempt_sha = sha256_text(attempt_text)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    attempts_path = args.output_dir / "candidate_attempt_plan.jsonl"
    summary_path = args.output_dir / "summary.json"
    atomic_write(attempts_path, attempt_text)
    summary = build_summary(attempts, allocation, args.authoring_queue, args.allocation, attempt_sha)
    atomic_write(summary_path, render_json(summary))
    manifest = {
        "status": "complete_metadata_plan",
        "files": [
            {
                "relative_path": attempts_path.name,
                "bytes": attempts_path.stat().st_size,
                "sha256": sha256_file(attempts_path),
            },
            {
                "relative_path": summary_path.name,
                "bytes": summary_path.stat().st_size,
                "sha256": sha256_file(summary_path),
            },
        ],
    }
    atomic_write(args.output_dir / "run_manifest.json", render_json(manifest))
    print(render_json(summary), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocation", type=Path, default=DEFAULT_ALLOCATION)
    parser.add_argument("--authoring-queue", type=Path, default=DEFAULT_AUTHORING_QUEUE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
