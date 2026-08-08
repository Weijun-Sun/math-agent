from __future__ import annotations

import argparse
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from scripts.testset_v1 import build_candidate_attempt_plan as plan


def _allocation() -> dict[str, object]:
    return {
        "target_total": 3,
        "allocations": [
            {"module_slug": "discrete_mathematics", "target_count": 2},
            {"module_slug": "numerical_analysis", "target_count": 1},
        ],
    }


def _mother(slot: int, module: str, *, incumbent: bool) -> dict[str, object]:
    return {
        "mother_group": "hardest_180_incumbent" if incumbent else "structured_seed",
        "source_id": "hardest_180" if incumbent else "unit_seed",
        "module_slug": module,
        "source_unit_ordinal": slot,
        "source_locator_hash": f"{slot:064x}",
        "license_status": "internal_original_synthesis",
        "contamination_risk": "internal_repository_exposed",
        "usage": "incumbent_reference_only" if incumbent else "mother_problem_only",
        "requires_statement_boundary_review": False,
    }


def _queue() -> list[dict[str, object]]:
    modules = ["discrete_mathematics", "discrete_mathematics", "numerical_analysis"]
    module_slots = [1, 2, 1]
    rows = []
    for slot, (module, module_slot) in enumerate(zip(modules, module_slots), start=1):
        incumbent = slot == 1
        mechanisms = plan.authoring.MECHANISMS[module]
        rows.append(
            {
                "slot_id": f"AQ-{slot:04d}",
                "module": module,
                "module_slug": module,
                "module_slot": module_slot,
                "status": "awaiting_model_screen" if incumbent else "awaiting_substantive_authoring",
                "mother_source": _mother(slot, module, incumbent=incumbent),
                "required_transformation_mechanisms": [] if incumbent else mechanisms[:2],
                "existing_independent_gold_derivations": 2 if incumbent else 0,
                "minimum_independent_gold_derivations": 2,
                "requires_blind_reviewers": 2,
                "requires_model_screening": True,
                "final_candidate_id": None,
            }
        )
    return rows


def _group(attempts: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    output: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in attempts:
        output[str(row["target_slot_id"])].append(row)
    return output


def test_three_attempts_per_target_with_exact_module_tripling_and_cap() -> None:
    queue_rows = _queue()
    attempts = plan.build_attempts(queue_rows, _allocation(), "a" * 64)
    assert len(attempts) == 9
    assert Counter(row["module_slug"] for row in attempts) == {
        "discrete_mathematics": 6,
        "numerical_analysis": 3,
    }
    groups = _group(attempts)
    assert set(groups) == {"AQ-0001", "AQ-0002", "AQ-0003"}
    for rows in groups.values():
        assert len(rows) == 3
        assert {row["attempt_index"] for row in rows} == {1, 2, 3}
        assert len({row["selection_group_id"] for row in rows}) == 1
        assert all(row["final_selection_cap"] == 1 for row in rows)
        assert len({frozenset(row["mechanism_plan"]) for row in rows}) == 3


def test_incumbent_gets_one_existing_rescreen_and_two_substantive_alternatives() -> None:
    attempts = plan.build_attempts(_queue(), _allocation(), "b" * 64)
    incumbent = _group(attempts)["AQ-0001"]
    existing = [row for row in incumbent if row["uses_existing_statement"]]
    transformed = [row for row in incumbent if not row["uses_existing_statement"]]
    assert len(existing) == 1
    assert existing[0]["attempt_index"] == 1
    assert existing[0]["mechanism_plan"] == [plan.EXISTING_SCREEN_MECHANISM]
    assert len(transformed) == 2
    assert all(len(row["mechanism_plan"]) == 2 for row in transformed)
    assert all(plan.EXISTING_SCREEN_MECHANISM not in row["mechanism_plan"] for row in transformed)


def test_output_allowlist_rejects_problem_or_gold_aliases() -> None:
    queue_rows = _queue()
    attempts = plan.build_attempts(queue_rows, _allocation(), "c" * 64)
    attempts[0]["problem"] = "hidden statement"
    with pytest.raises(ValueError, match="allowlist violation"):
        plan.validate_attempts(attempts, queue_rows, _allocation(), "c" * 64)


def test_run_is_reproducible_and_hashes_all_emitted_artifacts() -> None:
    local_tmp = plan.ROOT / "tmp"
    local_tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="candidate-attempt-test-", dir=local_tmp) as temporary:
        tmp_path = Path(temporary)
        queue_path = tmp_path / "queue.jsonl"
        allocation_path = tmp_path / "allocation.json"
        queue_text = "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
            for row in _queue()
        )
        queue_path.write_text(queue_text, encoding="utf-8")
        allocation_path.write_text(json.dumps(_allocation(), sort_keys=True), encoding="utf-8")
        first = tmp_path / "first"
        second = tmp_path / "second"
        for output in (first, second):
            assert plan.run(
                argparse.Namespace(
                    allocation=allocation_path,
                    authoring_queue=queue_path,
                    output_dir=output,
                )
            ) == 0

        assert (first / "candidate_attempt_plan.jsonl").read_bytes() == (
            second / "candidate_attempt_plan.jsonl"
        ).read_bytes()
        assert (first / "summary.json").read_bytes() == (second / "summary.json").read_bytes()
        summary = json.loads((first / "summary.json").read_text(encoding="utf-8"))
        manifest = json.loads((first / "run_manifest.json").read_text(encoding="utf-8"))
        assert summary["target_slot_count"] == 3
        assert summary["attempt_count"] == 9
        assert summary["maximum_final_selections"] == 3
        assert summary["contains_problem_text"] is False
        assert summary["contains_gold_text"] is False
        file_hashes = {row["relative_path"]: row["sha256"] for row in manifest["files"]}
        assert file_hashes["candidate_attempt_plan.jsonl"] == plan.sha256_file(
            first / "candidate_attempt_plan.jsonl"
        )
        assert file_hashes["summary.json"] == plan.sha256_file(first / "summary.json")


def test_current_2000_slot_queue_expands_to_exact_6000_without_text_leakage() -> None:
    if not plan.DEFAULT_AUTHORING_QUEUE.exists():
        pytest.skip("local authoring queue is an optional integration artifact")
    allocation = plan.load_json(plan.DEFAULT_ALLOCATION)
    queue_rows = plan.load_jsonl(plan.DEFAULT_AUTHORING_QUEUE)
    queue_sha = plan.sha256_file(plan.DEFAULT_AUTHORING_QUEUE)
    attempts = plan.build_attempts(queue_rows, allocation, queue_sha)
    expected = plan.allocation_counts(allocation)

    assert len(attempts) == 6000
    assert len({row["target_slot_id"] for row in attempts}) == 2000
    assert Counter(row["module_slug"] for row in attempts) == {
        module: count * 3 for module, count in expected.items()
    }
    assert all(set(row) == plan.ATTEMPT_ROW_KEYS for row in attempts)
    forbidden_text_fields = {"problem", "problem_text", "prompt", "answer", "solution", "gold", "gold_text"}
    assert all(not (set(row) & forbidden_text_fields) for row in attempts)
    rendered = plan.render_jsonl(attempts)
    assert '"problem":' not in rendered
    assert '"answer":' not in rendered
    assert '"solution":' not in rendered
    assert '"gold":' not in rendered

    groups = _group(attempts)
    assert all(len(rows) == 3 for rows in groups.values())
    assert all(len({frozenset(row["mechanism_plan"]) for row in rows}) == 3 for rows in groups.values())
    assert all(len({row["selection_group_id"] for row in rows}) == 1 for rows in groups.values())
    assert all(sum(bool(row["uses_existing_statement"]) for row in rows) in {0, 1} for rows in groups.values())
