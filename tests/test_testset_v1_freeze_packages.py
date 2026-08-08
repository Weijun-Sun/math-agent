import copy
import json
from pathlib import Path

import pytest

from scripts.testset_v1 import freeze_packages as freeze


PROBLEM = "Let the stated finite structure satisfy all listed hypotheses; determine and prove its exact extremal value."


def _runs(problem=PROBLEM, outcome="mathematical_failure"):
    rows = []
    ordinal = 0
    for mode in freeze.RUN_MODES:
        for repetition in range(3):
            ordinal += 1
            run = {
                "mode": mode,
                "model_id": "fixture-gpt" if mode == "strong_gpt_control" else "fixture-intern-s",
                "attempt_id": f"{ordinal:032x}",
                "candidate_problem_sha256": freeze.problem_sha256(problem),
                "run_config_hash": f"{ordinal + 100:064x}",
                "request_hash": f"{ordinal + 200:064x}",
                "response_hash": f"{ordinal + 300:064x}",
                "outcome": outcome,
            }
            run["run_evidence_hash"] = freeze.run_evidence_hash(run)
            rows.append(run)
    return rows


def _final_candidate():
    return {
        "candidate_id": "C-1234567890",
        "family_id": "family-123456",
        "authoring_slot": {
            "slot_id": "AQ-0001",
            "queue_record_sha256": "e" * 64,
            "source_locator_hash": "a" * 64,
        },
        "candidate_status": "final",
        "problem": PROBLEM,
        "module": "离散数学",
        "module_slug": "discrete_mathematics",
        "subfield": "极值组合",
        "problem_type": "proof",
        "answer_kind": "proof",
        "language": "en",
        "answer": "A uniquely specified extremal value.",
        "solution": "This fixture contains a sufficiently long independent solution placeholder for package validation only; it is not a dataset item.",
        "rubric": [
            {"criterion": "Derive the upper bound", "points": 5, "required": True},
            {"criterion": "Verify the extremal construction", "points": 5, "required": True},
        ],
        "sources": [
            {
                "source_id": "fixture",
                "record_locator_hash": "a" * 64,
                "license_status": "internal",
                "contamination_risk": "low",
                "usage": "mother_problem_only",
            }
        ],
        "transformation": {
            "mechanisms": ["optimal_constant", "certificate_required"],
            "description": "The fixture changes both the optimization target and the proof obligation, including a separately verifiable certificate.",
            "is_substantive": True,
            "number_only_change": False,
        },
        "verification": {
            "status": "double_checked",
            "independent_derivations": 2,
            "artifact_hashes": ["b" * 64, "f" * 64],
        },
        "contamination": {
            "status": "clear",
            "scanned_corpora": ["fixture"],
            "artifact_hashes": ["8" * 64],
            "reviewed_clusters": [],
        },
        "reviews": [
            {"reviewer_id": "reviewer-a", "blind": True, "verdict": "pass", "review_hash": "c" * 64},
            {"reviewer_id": "reviewer-b", "blind": True, "verdict": "pass", "review_hash": "d" * 64},
        ],
        "model_screen": {"status": "ultra_hard", "runs": _runs()},
    }


def _allocation(count=1):
    return {
        "target_total": count,
        "allocations": [{"module_slug": "discrete_mathematics", "target_count": count}],
    }


def _schema():
    return json.loads(freeze.DEFAULT_CANDIDATE_SCHEMA.read_text(encoding="utf-8"))


def _set_mode_outcomes(row, mode, outcomes):
    selected = [run for run in row["model_screen"]["runs"] if run["mode"] == mode]
    assert len(selected) == len(outcomes)
    for run, outcome in zip(selected, outcomes):
        run["outcome"] = outcome
        run["run_evidence_hash"] = freeze.run_evidence_hash(run)


def _rebind_problem_runs(row):
    digest = freeze.problem_sha256(row["problem"])
    for run in row["model_screen"]["runs"]:
        run["candidate_problem_sha256"] = digest
        run["run_evidence_hash"] = freeze.run_evidence_hash(run)


def _artifact_index(row):
    indexed = {}
    for digest in row["verification"]["artifact_hashes"]:
        indexed[digest] = {"artifact_type": "verification_derivation"}
    for review in row["reviews"]:
        indexed[review["review_hash"]] = {"artifact_type": "blind_review"}
    for digest in row["contamination"]["artifact_hashes"]:
        indexed[digest] = {"artifact_type": "contamination_scan"}
    for run in row["model_screen"]["runs"]:
        indexed[run["request_hash"]] = {"artifact_type": "model_request"}
        indexed[run["response_hash"]] = {"artifact_type": "model_response"}
        indexed[run["run_evidence_hash"]] = {"artifact_type": "model_run_evidence"}
    return indexed


def test_opaque_id_is_deterministic_secret_and_subject_free():
    key = b"k" * 32
    first = freeze.opaque_id(key, "C-1234567890")
    assert first == freeze.opaque_id(key, "C-1234567890")
    assert first != freeze.opaque_id(key, "C-1234567891")
    assert first.startswith("T1-")
    assert "DM" not in first and "PDE" not in first


def test_blind_rows_have_only_the_allowlisted_fields():
    row = _final_candidate()
    blind, judge = freeze.build_rows([row], b"s" * 32)
    assert set(blind[0]) == {"id", "problem"}
    assert "module" not in blind[0]
    assert "answer_kind" not in blind[0]
    assert judge[0]["module_slug"] == "discrete_mathematics"
    assert judge[0]["answer"] == row["answer"]


def test_final_candidate_validation_checks_schema_runs_and_quota():
    schema = json.loads(freeze.DEFAULT_CANDIDATE_SCHEMA.read_text(encoding="utf-8"))
    allocation = {
        "target_total": 1,
        "allocations": [{"module_slug": "discrete_mathematics", "target_count": 1}],
    }
    assert freeze.validate_candidates([_final_candidate()], allocation, schema) == {
        "discrete_mathematics": 1
    }


def test_final_candidate_validation_rejects_missing_screen_runs():
    schema = json.loads(freeze.DEFAULT_CANDIDATE_SCHEMA.read_text(encoding="utf-8"))
    allocation = {
        "target_total": 1,
        "allocations": [{"module_slug": "discrete_mathematics", "target_count": 1}],
    }
    row = _final_candidate()
    row["model_screen"]["runs"] = row["model_screen"]["runs"][:-1]
    with pytest.raises(ValueError):
        freeze.validate_candidates([row], allocation, schema)


def test_repository_paths_are_rejected():
    with pytest.raises(ValueError, match="outside"):
        freeze.ensure_outside_repository(freeze.ROOT / "data" / "private.jsonl")


@pytest.mark.parametrize("empty_answer", [None, "", "   ", [], {}])
def test_final_candidate_rejects_null_or_empty_answers(empty_answer):
    row = _final_candidate()
    row["answer"] = empty_answer
    with pytest.raises(ValueError):
        freeze.validate_candidates([row], _allocation(), _schema())


def test_final_candidate_rejects_empty_or_replayed_evidence():
    row = _final_candidate()
    row["verification"]["artifact_hashes"] = []
    with pytest.raises(ValueError):
        freeze.validate_candidates([row], _allocation(), _schema())

    row = _final_candidate()
    row["model_screen"]["runs"][1] = copy.deepcopy(row["model_screen"]["runs"][0])
    with pytest.raises(ValueError, match="attempt_id|run_evidence_hash|request_hash"):
        freeze.validate_candidates([row], _allocation(), _schema())


@pytest.mark.parametrize("bad_outcome", ["infra_failure", "invalid_item", "protocol_failure"])
def test_non_mathematical_screen_failures_are_not_hardness_evidence(bad_outcome):
    row = _final_candidate()
    _set_mode_outcomes(row, "raw_no_skill", [bad_outcome, "mathematical_failure", "mathematical_failure"])
    with pytest.raises(ValueError, match="not valid hardness evidence"):
        freeze.validate_candidates([row], _allocation(), _schema())


def test_frontier_thresholds_reject_all_pass_and_require_oracle_math_failure():
    row = _final_candidate()
    row["model_screen"]["status"] = "frontier_hard"
    _set_mode_outcomes(row, "end_to_end", ["pass", "pass", "pass"])
    with pytest.raises(ValueError, match="pass ceiling"):
        freeze.validate_candidates([row], _allocation(), _schema())

    row = _final_candidate()
    row["model_screen"]["status"] = "frontier_hard"
    _set_mode_outcomes(row, "oracle_route", ["pass", "pass", "pass"])
    with pytest.raises(ValueError, match="oracle_route needs"):
        freeze.validate_candidates([row], _allocation(), _schema())


def test_frontier_threshold_accepts_one_pass_but_ultra_does_not():
    row = _final_candidate()
    row["model_screen"]["status"] = "frontier_hard"
    for mode in ("raw_no_skill", "end_to_end", "strong_gpt_control"):
        _set_mode_outcomes(row, mode, ["pass", "mathematical_failure", "mathematical_failure"])
    _set_mode_outcomes(row, "oracle_route", ["pass", "pass", "mathematical_failure"])
    assert freeze.validate_candidates([row], _allocation(), _schema()) == {
        "discrete_mathematics": 1
    }

    row["model_screen"]["status"] = "ultra_hard"
    with pytest.raises(ValueError, match="ultra_hard"):
        freeze.validate_candidates([row], _allocation(), _schema())


def test_model_run_is_bound_to_problem_and_payload_hash():
    row = _final_candidate()
    row["model_screen"]["runs"][0]["candidate_problem_sha256"] = "0" * 64
    row["model_screen"]["runs"][0]["run_evidence_hash"] = freeze.run_evidence_hash(
        row["model_screen"]["runs"][0]
    )
    with pytest.raises(ValueError, match="different problem"):
        freeze.validate_candidates([row], _allocation(), _schema())

    row = _final_candidate()
    row["model_screen"]["runs"][0]["response_hash"] = "9" * 64
    with pytest.raises(ValueError, match="evidence hash"):
        freeze.validate_candidates([row], _allocation(), _schema())


def test_authoring_queue_binds_slot_module_and_mother_source():
    queue_row = {
        "slot_id": "AQ-0001",
        "module_slug": "discrete_mathematics",
        "mother_source": {"source_locator_hash": "a" * 64},
    }
    row = _final_candidate()
    row["authoring_slot"]["queue_record_sha256"] = freeze.canonical_json_sha256(queue_row)
    assert freeze.validate_candidates([row], _allocation(), _schema(), [queue_row]) == {
        "discrete_mathematics": 1
    }
    row["authoring_slot"]["source_locator_hash"] = "9" * 64
    with pytest.raises(ValueError, match="declared source|source locator"):
        freeze.validate_candidates([row], _allocation(), _schema(), [queue_row])


def test_every_release_evidence_hash_resolves_to_the_right_artifact_type():
    row = _final_candidate()
    index = _artifact_index(row)
    assert freeze.validate_candidates(
        [row], _allocation(), _schema(), artifact_index=index
    ) == {"discrete_mathematics": 1}

    missing = dict(index)
    missing.pop(row["reviews"][0]["review_hash"])
    with pytest.raises(ValueError, match="absent from the index"):
        freeze.validate_candidates([row], _allocation(), _schema(), artifact_index=missing)

    wrong_type = copy.deepcopy(index)
    wrong_type[row["model_screen"]["runs"][0]["response_hash"]]["artifact_type"] = "model_request"
    with pytest.raises(ValueError, match="expected model_response"):
        freeze.validate_candidates([row], _allocation(), _schema(), artifact_index=wrong_type)


def test_contamination_clear_requires_file_backed_scan_evidence():
    row = _final_candidate()
    row["contamination"]["artifact_hashes"] = []
    with pytest.raises(ValueError):
        freeze.validate_candidates([row], _allocation(), _schema())

    row = _final_candidate()
    index = _artifact_index(row)
    index.pop(row["contamination"]["artifact_hashes"][0])
    with pytest.raises(ValueError, match="contamination_scan artifact .* absent from the index"):
        freeze.validate_candidates([row], _allocation(), _schema(), artifact_index=index)


def test_artifact_index_rehashes_external_files_and_rejects_tampered_metadata():
    artifact = Path(__file__).resolve()
    raw = {
        "schema_version": freeze.ARTIFACT_INDEX_VERSION,
        "entries": [
            {
                "sha256": freeze.sha256_file(artifact),
                "artifact_type": "blind_review",
                "relative_path": artifact.relative_to(freeze.ROOT).as_posix(),
                "bytes": artifact.stat().st_size,
            }
        ],
    }
    index = freeze.validate_artifact_index(raw, freeze.ROOT / "private-artifact-index.json")
    assert index[raw["entries"][0]["sha256"]]["artifact_type"] == "blind_review"

    tampered = copy.deepcopy(raw)
    tampered["entries"][0]["bytes"] += 1
    with pytest.raises(ValueError, match="byte count mismatch"):
        freeze.validate_artifact_index(tampered, freeze.ROOT / "private-artifact-index.json")


def test_artifact_index_hmac_is_deterministic_and_domain_separated():
    artifact = Path(__file__).resolve()
    signature = freeze.hmac_file(b"k" * 32, artifact, b"testset-v1-artifact-index")
    assert signature == freeze.hmac_file(
        b"k" * 32, artifact, b"testset-v1-artifact-index"
    )
    assert signature != freeze.hmac_file(b"x" * 32, artifact, b"testset-v1-artifact-index")
    assert signature != freeze.hmac_file(b"k" * 32, artifact, b"other-domain")


def test_module_display_name_must_match_allocation_when_present():
    row = _final_candidate()
    allocation = _allocation()
    allocation["allocations"][0]["module"] = "official module name"
    with pytest.raises(ValueError, match="module name does not match"):
        freeze.validate_candidates([row], allocation, _schema())


def test_release_contract_rejects_unreviewed_policy_files(monkeypatch):
    allocation = Path("unreviewed-allocation.json")
    monkeypatch.setattr(freeze, "sha256_file", lambda path: "0" * 64)
    with pytest.raises(ValueError, match="allocation hash mismatch"):
        freeze.validate_release_contract(allocation, freeze.DEFAULT_CANDIDATE_SCHEMA, unsafe_dev=False)
    freeze.validate_release_contract(allocation, freeze.DEFAULT_CANDIDATE_SCHEMA, unsafe_dev=True)


def test_release_contract_hashes_match_reviewed_files():
    assert freeze.sha256_file(freeze.DEFAULT_ALLOCATION) == freeze.RELEASE_ALLOCATION_SHA256
    assert freeze.sha256_file(freeze.DEFAULT_CANDIDATE_SCHEMA) == freeze.RELEASE_CANDIDATE_SCHEMA_SHA256
    freeze.validate_release_contract(
        freeze.DEFAULT_ALLOCATION,
        freeze.DEFAULT_CANDIDATE_SCHEMA,
        unsafe_dev=False,
    )


def test_two_thousand_parameter_only_semantic_clones_are_rejected():
    base = _final_candidate()
    rows = []
    for index in range(1, 2001):
        row = copy.deepcopy(base)
        row["candidate_id"] = f"C-{index:010d}"
        row["family_id"] = f"family-clone-{index:04d}"
        row["authoring_slot"]["slot_id"] = f"AQ-{index:04d}"
        row["authoring_slot"]["source_locator_hash"] = f"{index:064x}"
        row["sources"][0]["record_locator_hash"] = f"{index:064x}"
        row["problem"] = f"{PROBLEM} Variant {index}."
        if index == 1:
            _rebind_problem_runs(row)
        rows.append(row)
    with pytest.raises(ValueError, match="structural problem family"):
        freeze.validate_candidates(rows, _allocation(2000), _schema())
