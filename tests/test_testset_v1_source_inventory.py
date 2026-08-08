import json
from pathlib import Path

import pytest

from scripts.testset_v1 import inventory_sources as inv


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "data" / "eval_datasets" / "testset_v1" / "source_registry.json"
ALLOCATION_PATH = ROOT / "data" / "eval_datasets" / "testset_v1" / "allocation.json"
SCHEMA_PATH = ROOT / "data" / "eval_datasets" / "testset_v1" / "source_registry.schema.json"
CANDIDATE_SCHEMA_PATH = ROOT / "data" / "eval_datasets" / "testset_v1" / "candidate.schema.json"
ADVANCED_SUMMARY_PATH = ROOT / "data" / "eval_datasets" / "testset_v1" / "advanced_source_summary.json"


def load_registry():
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def load_allocation():
    return json.loads(ALLOCATION_PATH.read_text(encoding="utf-8"))


def test_registry_schema_and_semantic_validation():
    inv.validate_registry(load_registry(), load_allocation(), SCHEMA_PATH)


def test_candidate_schema_is_valid_and_final_status_is_gated():
    import jsonschema

    schema = json.loads(CANDIDATE_SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    candidate = {
        "candidate_id": "C-1234567890",
        "family_id": "family-123456",
        "candidate_status": "draft",
        "problem": "Let the stated finite structure satisfy all listed hypotheses; determine and prove its exact extremal value.",
        "module": "离散数学",
        "module_slug": "discrete_mathematics",
        "subfield": "极值组合",
        "problem_type": "proof",
        "answer_kind": "proof",
        "language": "en",
        "answer": "A uniquely specified extremal value.",
        "solution": "This fixture contains a sufficiently long independent solution placeholder for schema validation only; it is not a dataset item.",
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
        "verification": {"status": "pending", "independent_derivations": 0, "artifact_hashes": []},
        "contamination": {"status": "pending", "scanned_corpora": [], "reviewed_clusters": []},
        "reviews": [],
        "model_screen": {"status": "not_run", "runs": []},
    }
    validator = jsonschema.Draft202012Validator(schema)
    assert not list(validator.iter_errors(candidate))
    candidate["candidate_status"] = "final"
    assert list(validator.iter_errors(candidate)), "final candidates must not bypass review/screening gates"


def test_registry_source_ids_and_licenses_are_separate():
    sources = load_registry()["sources"]
    assert len({source["source_id"] for source in sources}) == len(sources)
    assert all(set(source["licenses"]) == {"code", "data"} for source in sources)
    assert all(source["usage_policy"]["allow_direct_redistribution"] is False for source in sources)
    assert all(source["usage_policy"]["requires_substantive_transformation"] is True for source in sources)


def test_advanced_source_summary_closes_only_source_volume_gap():
    summary = json.loads(ADVANCED_SUMMARY_PATH.read_text(encoding="utf-8"))
    assert summary["contains_problem_text"] is False
    assert summary["coverage_conclusion"]["source_volume_gap_closed"] is True
    assert summary["coverage_conclusion"]["final_item_count"] == 0
    assert summary["coverage_conclusion"]["frontier_hard_verified_count"] == 0
    assert summary["independent_document_inventory"]["parse_errors"] == 0
    assert all(len(row["sha256"]) == 64 for row in summary["manifests"])


def test_all_mapping_targets_exist_in_frozen_allocation():
    valid = {row["module_slug"] for row in load_allocation()["allocations"]}
    targets = {
        rule["target"]
        for source in load_registry()["sources"]
        for rule in source["module_mapping"]["rules"]
        if rule.get("target") is not None
    }
    assert targets <= valid


def test_unknown_label_stays_unmapped():
    result = inv.map_module(
        ["Unseen research topic"],
        {"strategy": "rules_then_unmapped", "rules": []},
        {"离散数学": "discrete_mathematics"},
    )
    assert result == (None, "unmapped", [])


def test_plane_geometry_is_not_mapped_to_differential_geometry():
    source = next(item for item in load_registry()["sources"] if item["source_id"] == "omni_math")
    module_names = {row["module"]: row["module_slug"] for row in load_allocation()["allocations"]}
    module, status, _ = inv.map_module(
        ["Mathematics -> Geometry -> Plane Geometry"], source["module_mapping"], module_names
    )
    assert module is None
    assert status == "manual_review"


def test_canonical_hash_preserves_mathematical_case():
    assert inv.normalize_canonical("A + 1") != inv.normalize_canonical("a + 1")
    assert inv.sha256_text(inv.normalize_canonical("A + 1")) != inv.sha256_text(
        inv.normalize_canonical("a + 1")
    )


def test_canonical_hash_normalizes_only_line_and_whitespace_noise():
    left = "Let  x=1.\r\nProve  x+x=2."
    right = "Let x=1.\nProve x+x=2."
    assert inv.normalize_canonical(left) == inv.normalize_canonical(right)


def test_structural_signature_flags_number_only_variants():
    left = inv.normalize_structural("For n=17, determine x_1+x_2.")
    right = inv.normalize_structural("For n=29, determine x_1+x_2.")
    assert left == right


def test_invalid_jsonl_reports_location_without_source_text():
    path = ROOT / "tests" / "fixtures" / "testset_v1_sources" / "malformed.jsonl"
    rows = list(inv.iter_records(path, "jsonl"))
    assert rows[0][1] == {"safe": 1}
    assert rows[1] == (2, None, "invalid_json")


def _fake_source_and_asset():
    source = {
        "source_id": "fixture",
        "module_mapping": {
            "strategy": "rules_then_unmapped",
            "rules": [
                {
                    "match": "equals",
                    "value": "Discrete",
                    "status": "exact",
                    "target": "discrete_mathematics",
                }
            ],
        },
    }
    asset = {
        "asset_id": "main",
        "fields": {
            "problem": ["p"],
            "answer": ["a"],
            "solution": ["s"],
            "labels": ["label"],
            "difficulty": ["level"],
        },
    }
    return source, asset


def _fingerprint(problem, ordinal=1):
    source, asset = _fake_source_and_asset()
    record = {"p": problem, "a": "7", "s": "Verified derivation", "label": "Discrete", "level": 9}
    return inv.make_fingerprint(
        source=source,
        asset=asset,
        relative_file="fixture.jsonl",
        file_sha256="f" * 64,
        ordinal=ordinal,
        variant_name="base",
        record=record,
        problem=problem,
        answer=record["a"],
        solution=record["s"],
        module_names={"离散数学": "discrete_mathematics"},
    )


def test_fingerprint_output_does_not_leak_canary_text():
    canary = "CANARY_DO_NOT_LEAK_841572"
    item = _fingerprint(f"Determine the invariant {canary} under the stated operation.")
    assert item is not None
    rendered = json.dumps(item.public, ensure_ascii=False)
    assert canary not in rendered
    inv.audit_output_payload(item.public)


def test_exact_duplicates_form_a_review_cluster_not_an_auto_delete():
    first = _fingerprint("Count all paths in the finite graph.", ordinal=1)
    second = _fingerprint("Count  all paths in the finite graph.\n", ordinal=2)
    clusters = inv.build_duplicate_clusters([first, second])
    exact = [row for row in clusters if row["kind"] == "canonical_exact"]
    assert len(exact) == 1
    assert exact[0]["review_status"] == "pending"
    assert exact[0]["member_count"] == 2


def test_putnam_none_period_sentinel_is_missing():
    assert not inv.has_content("None.", ["None."])
    assert inv.has_content("No such object exists.", ["None."])


def test_absolute_paths_and_source_text_fields_are_rejected():
    with pytest.raises(ValueError, match="absolute"):
        inv.audit_output_payload({"relative_file": r"C:\private\raw.jsonl"})
    with pytest.raises(ValueError, match="forbidden"):
        inv.audit_output_payload({"problem": "secret"})


def test_current_generated_inventory_is_self_consistent_when_present():
    output = ROOT / "tmp" / "testset_v1_inventory"
    summary_path = output / "inventory_summary.json"
    manifest_path = output / "run_manifest.json"
    if not summary_path.exists() or not manifest_path.exists():
        pytest.skip("real source inventory is an optional local integration artifact")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert summary["seed_fingerprint_count"] >= 10000
    assert summary["parse_error_count"] == 0
    for row in manifest["generated_files"]:
        path = output / row["relative_path"]
        assert path.stat().st_size == row["bytes"]
        assert inv.sha256_file(path) == row["sha256"]
