"""Build an exact 2,000-slot private authoring queue from audited mother sources.

The queue contains no source problem text and is not a test set.  Each slot
reserves one audited mother unit and at least two substantive transformation
mechanisms.  Authored statements, gold solutions, review, and model screening
remain separate mandatory stages.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple


ROOT = Path(__file__).resolve().parents[2]
DATA_ROOT = ROOT / "data" / "eval_datasets" / "testset_v1"
DEFAULT_ALLOCATION = DATA_ROOT / "allocation.json"
DEFAULT_ADVANCED_SUMMARY = DATA_ROOT / "advanced_source_summary.json"
DEFAULT_FINGERPRINTS = ROOT / "tmp" / "testset_v1_inventory" / "record_fingerprints.jsonl"
DEFAULT_OUTPUT = ROOT / "tmp" / "testset_v1_authoring_queue"
ADVANCED_A = ROOT / "tmp" / "testset_v1_sources" / "Advanced-A" / "source_manifest.json"
ADVANCED_B = ROOT / "tmp" / "testset_v1_sources" / "Advanced-B" / "source_manifest.json"
ADVANCED_C = ROOT / "tmp" / "testset_v1_sources" / "Advanced-C" / "manifest.json"
INCUMBENT_MANIFEST = ROOT / "data" / "eval_datasets" / "hardest_180_manifest.jsonl"
INCUMBENT_QUESTIONS = ROOT / "data" / "eval_datasets" / "hardest_180_questions_labeled.jsonl"
INCUMBENT_GOLD = ROOT / "data" / "eval_datasets" / "hardest_180_gold.jsonl"
INCUMBENT_AUDIT = ROOT / "reports" / "hardest_180_testset_audit.json"
INCUMBENT_REVIEW_REPORTS = (
    ROOT / "reports" / "hardest_180_analysis_cross_review.md",
    ROOT / "reports" / "hardest_180_applied_cross_review.md",
    ROOT / "reports" / "hardest_180_applied_cross_review_v2.md",
    ROOT / "reports" / "hardest_180_probability_cross_review.md",
    ROOT / "reports" / "hardest_180_theory_cross_review.md",
    ROOT / "reports" / "hardest_180_cross_review_resolution.md",
)


MECHANISMS = {
    "discrete_mathematics": ["optimal_constant", "complete_classification", "certificate_required", "counterexample_and_repair"],
    "numerical_analysis": ["stability_or_error_analysis", "boundary_or_degenerate_case", "optimal_constant", "adversarial_condition_change"],
    "measure_integration": ["converse_or_necessity", "counterexample_and_repair", "boundary_or_degenerate_case", "parameter_phase_transition"],
    "differential_geometry": ["local_global_transition", "cross_theorem_coupling", "boundary_or_degenerate_case", "complete_classification"],
    "probability_theory": ["parameter_phase_transition", "optimal_constant", "cross_theorem_coupling", "certificate_required"],
    "abstract_algebra": ["complete_classification", "converse_or_necessity", "certificate_required", "boundary_or_degenerate_case"],
    "stochastic_processes": ["cross_theorem_coupling", "boundary_or_degenerate_case", "certificate_required", "adversarial_condition_change"],
    "complex_analysis": ["cross_theorem_coupling", "parameter_phase_transition", "boundary_or_degenerate_case", "local_global_transition"],
    "ordinary_differential_equations": ["parameter_phase_transition", "local_global_transition", "boundary_or_degenerate_case", "counterexample_and_repair"],
    "statistical_inference": ["adversarial_condition_change", "converse_or_necessity", "boundary_or_degenerate_case", "optimal_constant"],
    "functional_analysis": ["counterexample_and_repair", "boundary_or_degenerate_case", "converse_or_necessity", "cross_theorem_coupling"],
    "linear_regression": ["adversarial_condition_change", "certificate_required", "boundary_or_degenerate_case", "complete_classification"],
    "partial_differential_equations": ["cross_theorem_coupling", "boundary_or_degenerate_case", "counterexample_and_repair", "local_global_transition"],
    "advanced_mathematics_topics": ["cross_theorem_coupling", "complete_classification", "local_global_transition", "certificate_required"],
    "advanced_algebra": ["complete_classification", "parameter_phase_transition", "boundary_or_degenerate_case", "certificate_required"],
    "operations_research": ["certificate_required", "optimal_constant", "adversarial_condition_change", "counterexample_and_repair"],
    "mathematical_analysis": ["converse_or_necessity", "boundary_or_degenerate_case", "counterexample_and_repair", "optimal_constant"],
    "topology": ["local_global_transition", "counterexample_and_repair", "complete_classification", "certificate_required"],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_jsonl(rows: Iterable[Dict[str, Any]]) -> str:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    )


def canonical_row_sha256(row: Dict[str, Any]) -> str:
    return sha256_text(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def keyed_rows(rows: Sequence[Dict[str, Any]], label: str) -> Dict[str, Dict[str, Any]]:
    output: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        record_id = row.get("id")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError(f"{label} contains a missing or invalid id")
        if record_id in output:
            raise ValueError(f"{label} contains duplicate id {record_id}")
        output[record_id] = row
    return output


def load_incumbent_pools(expected_modules: Set[str]) -> Dict[str, List[Dict[str, Any]]]:
    """Validate and hash the incumbent 180 without emitting any problem or gold text."""

    manifests = keyed_rows(load_jsonl(INCUMBENT_MANIFEST), "hardest_180 manifest")
    questions = keyed_rows(load_jsonl(INCUMBENT_QUESTIONS), "hardest_180 questions")
    gold = keyed_rows(load_jsonl(INCUMBENT_GOLD), "hardest_180 gold")
    if len(manifests) != 180 or len(questions) != 180 or len(gold) != 180:
        raise ValueError("hardest_180 artifacts must each contain exactly 180 records")
    if set(manifests) != set(questions) or set(manifests) != set(gold):
        raise ValueError("hardest_180 manifest/questions/gold ids are not aligned")

    audit = load_json(INCUMBENT_AUDIT)
    if audit.get("status") != "PASS" or audit.get("integrity", {}).get("failures"):
        raise ValueError("hardest_180 audit is not PASS")
    review_hashes = {path.name: sha256_file(path) for path in INCUMBENT_REVIEW_REPORTS}
    review_text = "\n".join(path.read_text(encoding="utf-8") for path in INCUMBENT_REVIEW_REPORTS)
    missing_review_ids = sorted(record_id for record_id in manifests if record_id not in review_text)
    if missing_review_ids:
        raise ValueError(f"hardest_180 cross-review evidence misses ids: {missing_review_ids[:5]}")
    review_evidence_sha256 = sha256_text(render_json(review_hashes))
    artifact_hashes = {
        INCUMBENT_MANIFEST.name: sha256_file(INCUMBENT_MANIFEST),
        INCUMBENT_QUESTIONS.name: sha256_file(INCUMBENT_QUESTIONS),
        INCUMBENT_GOLD.name: sha256_file(INCUMBENT_GOLD),
        INCUMBENT_AUDIT.name: sha256_file(INCUMBENT_AUDIT),
    }
    artifact_bundle_sha256 = sha256_text(render_json(artifact_hashes))

    pools: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for ordinal, record_id in enumerate(sorted(manifests), start=1):
        manifest = manifests[record_id]
        question = questions[record_id]
        answer = gold[record_id]
        module_slug = manifest.get("module_slug")
        if module_slug not in expected_modules:
            raise ValueError(f"hardest_180 unknown module for {record_id}: {module_slug}")
        if question.get("module_slug") != module_slug or answer.get("module_slug") != module_slug:
            raise ValueError(f"hardest_180 module mismatch for {record_id}")
        if manifest.get("difficulty") != "hell" or question.get("difficulty") != "hell":
            raise ValueError(f"hardest_180 non-hell incumbent {record_id}")
        if not isinstance(question.get("problem"), str) or not question["problem"].strip():
            raise ValueError(f"hardest_180 empty problem for {record_id}")
        if not str(answer.get("final_answer", "")).strip():
            raise ValueError(f"hardest_180 empty gold for {record_id}")

        problem_sha256 = sha256_text(question["problem"].strip())
        pools[module_slug].append(
            {
                "mother_group": "hardest_180_incumbent",
                "source_id": "hardest_180",
                "module_slug": module_slug,
                "source_unit_ordinal": ordinal,
                "source_record_id": record_id,
                "source_locator_hash": sha256_text(
                    f"hardest_180|{record_id}|{artifact_bundle_sha256}|{problem_sha256}"
                ),
                "manifest_record_sha256": canonical_row_sha256(manifest),
                "question_record_sha256": canonical_row_sha256(question),
                "gold_record_sha256": canonical_row_sha256(answer),
                "problem_sha256": problem_sha256,
                "artifact_bundle_sha256": artifact_bundle_sha256,
                "review_evidence_sha256": review_evidence_sha256,
                "license_status": "internal_original_synthesis",
                "contamination_risk": "internal_repository_exposed",
                "usage": "incumbent_reference_only",
                "requires_statement_boundary_review": False,
                "incumbent_review_status": "double_checked_and_closed",
                "queue_status": "awaiting_model_screen",
            }
        )

    counts = Counter({module_slug: len(pools[module_slug]) for module_slug in expected_modules})
    if set(pools) != expected_modules or any(counts[module_slug] != 10 for module_slug in expected_modules):
        raise ValueError(f"hardest_180 must contain exactly 10 records per module: {dict(counts)}")
    return pools


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def advanced_unit(
    group: str,
    manifest_sha256: str,
    source_id: str,
    module_slug: str,
    ordinal: int,
    *,
    license_status: str,
    contamination_risk: str = "high",
    locator_suffix: str = "",
) -> Dict[str, Any]:
    locator = f"{group}|{source_id}|{locator_suffix}|{ordinal}"
    return {
        "mother_group": group,
        "source_id": source_id,
        "module_slug": module_slug,
        "source_unit_ordinal": ordinal,
        "source_locator_hash": sha256_text(locator),
        "manifest_sha256": manifest_sha256,
        "license_status": license_status,
        "contamination_risk": contamination_risk,
        "usage": "mother_problem_only",
        "requires_statement_boundary_review": True,
    }


def expand_source(
    group: str,
    manifest_sha256: str,
    source_id: str,
    module_slug: str,
    count: int,
    license_status: str,
    *,
    start: int = 1,
    locator_suffix: str = "",
) -> List[Dict[str, Any]]:
    return [
        advanced_unit(
            group,
            manifest_sha256,
            source_id,
            module_slug,
            ordinal,
            license_status=license_status,
            locator_suffix=locator_suffix,
        )
        for ordinal in range(start, start + count)
    ]


def license_status_from_a(source: Dict[str, Any]) -> str:
    license_record = source["license"]
    status = license_record["status"]
    name = str(license_record.get("name") or "")
    return (
        "declared_cc"
        if status in {"verified", "explicit_open_license"} and "CC BY-NC-SA" in name
        else "rights_unstated_internal_only"
    )


def build_advanced_a_pools(manifest: Dict[str, Any], manifest_sha: str) -> Dict[str, List[Dict[str, Any]]]:
    pools: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    excluded_overlap = {"mit_18_155_f2021"}
    priority = {
        "umd_numerical_qual_archive": 0,
        "umd_ode_qual_archive": 0,
        "umd_pde_qual_archive": 0,
        "utah_pde_prelim_aug2025": 1,
    }
    sources = sorted(manifest["sources"], key=lambda row: (priority.get(row["source_id"], 5), row["source_id"]))
    for source in sources:
        if source["source_id"] in excluded_overlap:
            continue
        audit = source.get("question_count_audit", {})
        count = audit.get("verified_question_count")
        if count is None:
            count = source["auto_top_level_question_count_before_ocr_or_manual_adjustment"]
        pools[source["module"]].extend(
            expand_source(
                "advanced_a",
                manifest_sha,
                source["source_id"],
                source["module"],
                count,
                license_status_from_a(source),
            )
        )
    return pools


def license_status_from_b(record: Dict[str, Any]) -> str:
    return "declared_cc" if "CC BY-NC-SA" in record["license"] else "rights_unstated_internal_only"


def build_advanced_b_pools(manifest: Dict[str, Any], manifest_sha: str) -> Dict[str, List[Dict[str, Any]]]:
    pools: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    records = sorted(
        manifest["records"],
        key=lambda row: (0 if "qualifying_exam" in row["source_type"] else 1, row["source_id"]),
    )
    for record in records:
        count = record.get("question_count_lower_bound") or record.get("question_count") or 0
        if count <= 0:
            continue
        pools[record["primary_module"]].extend(
            expand_source(
                "advanced_b",
                manifest_sha,
                record["source_id"],
                record["primary_module"],
                count,
                license_status_from_b(record),
                locator_suffix=record["sha256"],
            )
        )
    return pools


def source_c(manifest: Dict[str, Any], source_id: str) -> Dict[str, Any]:
    return next(source for source in manifest["sources"] if source["id"] == source_id)


def c_count(source: Dict[str, Any]) -> int:
    return int(source["problem_count"]["value"])


def c_license(source: Dict[str, Any]) -> str:
    return "declared_cc" if "CC BY-NC-SA" in source["license"] else "rights_unstated_internal_only"


def build_advanced_c_pools(manifest: Dict[str, Any], manifest_sha: str) -> Dict[str, List[Dict[str, Any]]]:
    pools: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for source_id in ("mit_6_262_s11", "mit_18_445_s15", "mit_15_070j_f13"):
        source = source_c(manifest, source_id)
        pools["stochastic_processes"].extend(
            expand_source("advanced_c", manifest_sha, source_id, "stochastic_processes", c_count(source), c_license(source))
        )
    source = source_c(manifest, "mit_6_436j_f18")
    pools["probability_theory"].extend(
        expand_source("advanced_c", manifest_sha, source["id"], "probability_theory", c_count(source), c_license(source))
    )

    # The Advanced-C manifest deliberately reports 18.443/18.650 as a mixed
    # statistics-regression pool that still needs atomic page/problem tagging.
    # Do not invent an ordinal split here: a synthetic sequence range is not
    # evidence that a source unit is really a regression or inference problem.
    # Until the atomic tag table exists, both frozen module queues use the
    # independently mapped VERIFIED_CORE internal pool below.

    for source_id in ("mit_6_7220_s25", "mit_15_053_s13", "mit_6_253_s12"):
        source = source_c(manifest, source_id)
        pools["operations_research"].extend(
            expand_source("advanced_c", manifest_sha, source_id, "operations_research", c_count(source), c_license(source))
        )

    abstract = source_c(manifest, "wisconsin_algebra_quals_1991_2012_partial")
    pools["abstract_algebra"].extend(
        expand_source("advanced_c", manifest_sha, abstract["id"], "abstract_algebra", 80, c_license(abstract), start=1, locator_suffix="abstract_slice")
    )
    higher = source_c(manifest, "mit_18_700_f13")
    pools["advanced_algebra"].extend(
        expand_source("advanced_c", manifest_sha, higher["id"], "advanced_algebra", c_count(higher), c_license(higher))
    )

    harvard = source_c(manifest, "harvard_quals_2019_2026")
    pools["advanced_mathematics_topics"].extend(
        expand_source("advanced_c", manifest_sha, harvard["id"], "advanced_mathematics_topics", 60, c_license(harvard), start=1, locator_suffix="AT_AG_slice")
    )
    pools["differential_geometry"].extend(
        expand_source("advanced_c", manifest_sha, harvard["id"], "differential_geometry", 30, c_license(harvard), start=61, locator_suffix="DG_slice")
    )
    return pools


def numeric_difficulty(value: Optional[str]) -> float:
    if not value or not value.startswith("source_"):
        return -1.0
    try:
        return float(value.removeprefix("source_"))
    except ValueError:
        return -1.0


def select_structured(
    fingerprints: Sequence[Dict[str, Any]],
    module_slug: str,
    source_id: str,
    count: int,
    selected_canonical: Set[str],
    selected_structural: Set[str],
    *,
    verified_core: bool = False,
    allow_underfill: bool = False,
) -> List[Dict[str, Any]]:
    candidates = []
    for row in fingerprints:
        if row["source_id"] != source_id or row["module_slug"] != module_slug:
            continue
        if row["mapping_status"] != "exact" or not row["has_answer"] or not row["has_solution"]:
            continue
        if verified_core:
            quality = row.get("source_quality", {})
            if quality.get("verification_tier") != "VERIFIED_CORE":
                continue
            if quality.get("evaluation_eligible") is not True or quality.get("is_independent") is not True:
                continue
        proof_rank = 0 if row.get("source_quality", {}).get("problem_type") in {"PROOF", "CONSTRUCTION", "COUNTEREXAMPLE"} else 1
        candidates.append((proof_rank, -numeric_difficulty(row.get("difficulty_bucket")), -row["character_count"], row))
    candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]["opaque_record_id"]))

    output = []
    selected_families: Set[str] = set()
    for _, _, _, row in candidates:
        if row["family_id"] in selected_families:
            continue
        if row["canonical_sha256"] in selected_canonical or row["structural_sha256"] in selected_structural:
            continue
        selected_families.add(row["family_id"])
        selected_canonical.add(row["canonical_sha256"])
        selected_structural.add(row["structural_sha256"])
        output.append(
            {
                "mother_group": "structured_seed",
                "source_id": source_id,
                "module_slug": module_slug,
                "source_unit_ordinal": row["record_ordinal"],
                "source_locator_hash": row["record_locator_hash"],
                "source_record_id": row["opaque_record_id"],
                "family_id": row["family_id"],
                "asset_file_sha256": row["asset_file_sha256"],
                "license_status": "mixed_internal_manifest" if source_id == "intern_s_qmatrix" else "declared_dataset_transform_only",
                "contamination_risk": "mixed" if source_id == "intern_s_qmatrix" else "high",
                "usage": "mother_problem_only",
                "requires_statement_boundary_review": False,
            }
        )
        if len(output) == count:
            return output
    if allow_underfill:
        return output
    raise ValueError(f"insufficient unique {source_id} seeds for {module_slug}: need {count}, found {len(output)}")


def select_structured_by_priority(
    fingerprints: Sequence[Dict[str, Any]],
    module_slug: str,
    target_count: int,
    preferences: Sequence[Tuple[str, Optional[int], bool]],
    selected_canonical: Set[str],
    selected_structural: Set[str],
) -> List[Dict[str, Any]]:
    """Fill a module quota without weakening uniqueness or verification gates.

    Each preference is ``(source_id, maximum_take, verified_core)``.  A source
    may underfill after family/canonical/structural deduplication; the next
    source receives the exact residual so that source mix can change without
    changing the frozen module quota.
    """

    output: List[Dict[str, Any]] = []
    attempted: List[Dict[str, Any]] = []
    for source_id, maximum_take, verified_core in preferences:
        remaining = target_count - len(output)
        if remaining <= 0:
            break
        requested = remaining if maximum_take is None else min(remaining, maximum_take)
        selected = select_structured(
            fingerprints,
            module_slug,
            source_id,
            requested,
            selected_canonical,
            selected_structural,
            verified_core=verified_core,
            allow_underfill=True,
        )
        output.extend(selected)
        attempted.append(
            {
                "source_id": source_id,
                "requested": requested,
                "selected": len(selected),
                "verified_core": verified_core,
            }
        )
    if len(output) != target_count:
        raise ValueError(
            f"structured source priorities underfilled {module_slug}: "
            f"need {target_count}, found {len(output)}, attempts={attempted}"
        )
    return output


def choose_mechanisms(module_slug: str, ordinal: int) -> List[str]:
    choices = MECHANISMS[module_slug]
    return [choices[ordinal % len(choices)], choices[(ordinal + 1) % len(choices)]]


def validate_manifest_hashes(summary: Dict[str, Any]) -> Dict[str, str]:
    actual_paths = {"advanced_a": ADVANCED_A, "advanced_b": ADVANCED_B, "advanced_c": ADVANCED_C}
    hashes = {}
    for row in summary["manifests"]:
        actual = sha256_file(actual_paths[row["group"]])
        if actual != row["sha256"]:
            raise ValueError(f"{row['group']} manifest hash mismatch")
        hashes[row["group"]] = actual
    return hashes


def build_queue(
    allocation: Dict[str, Any],
    advanced_summary: Dict[str, Any],
    fingerprints: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    expected = {row["module_slug"]: row["target_count"] for row in allocation["allocations"]}
    incumbents = load_incumbent_pools(set(expected))
    manifest_hashes = validate_manifest_hashes(advanced_summary)
    pool_a = build_advanced_a_pools(load_json(ADVANCED_A), manifest_hashes["advanced_a"])
    pool_b = build_advanced_b_pools(load_json(ADVANCED_B), manifest_hashes["advanced_b"])
    pool_c = build_advanced_c_pools(load_json(ADVANCED_C), manifest_hashes["advanced_c"])

    selected_by_module: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for module_slug, mothers in incumbents.items():
        selected_by_module[module_slug].extend(mothers)
    advanced_take = {
        "numerical_analysis": (pool_a, 205),
        "ordinary_differential_equations": (pool_a, 79),
        "partial_differential_equations": (pool_a, 43),
        "measure_integration": (pool_b, 182),
        "functional_analysis": (pool_b, 61),
        "complex_analysis": (pool_b, 115),
        "differential_geometry": (pool_b, 124),
        "mathematical_analysis": (pool_b, 8),
        "topology": (pool_b, 8),
        "stochastic_processes": (pool_c, 115),
        # The atomic PDF audit corrected MIT 6.436J to 87 homework plus
        # 12 exam problems (99 total), not the manifest's inflated 111.
        # The remaining probability quota is filled from VERIFIED_CORE below.
        "probability_theory": (pool_c, 99),
        "operations_research": (pool_c, 8),
        "abstract_algebra": (pool_c, 70),
        "advanced_algebra": (pool_c, 8),
        "advanced_mathematics_topics": (pool_c, 26),
    }
    for module_slug, (pool, count) in advanced_take.items():
        if len(pool[module_slug]) < count:
            raise ValueError(f"advanced pool underflow for {module_slug}")
        selected_by_module[module_slug].extend(pool[module_slug][:count])
    selected_by_module["differential_geometry"].extend(pool_c["differential_geometry"][:27])

    canonical: Set[str] = set()
    structural: Set[str] = set()
    structured_plan = {
        "discrete_mathematics": [
            ("intern_s_qmatrix", 177, True),
            ("omni_math", None, False),
        ],
        "numerical_analysis": [("intern_s_qmatrix", None, True)],
        "measure_integration": [("intern_s_qmatrix", None, True)],
        "probability_theory": [("intern_s_qmatrix", None, True)],
        "statistical_inference": [("intern_s_qmatrix", None, True)],
        "linear_regression": [("intern_s_qmatrix", None, True)],
        "abstract_algebra": [
            ("intern_s_qmatrix", 11, True),
            ("omni_math", None, False),
        ],
    }
    for module_slug, preferences in structured_plan.items():
        residual = expected[module_slug] - len(selected_by_module[module_slug])
        selected_by_module[module_slug].extend(
            select_structured_by_priority(
                fingerprints,
                module_slug,
                residual,
                preferences,
                canonical,
                structural,
            )
        )

    actual = {slug: len(selected_by_module[slug]) for slug in expected}
    if actual != expected:
        raise ValueError(f"authoring queue allocation mismatch: {actual}")

    rows = []
    global_index = 0
    for allocation_row in allocation["allocations"]:
        module_slug = allocation_row["module_slug"]
        mothers = selected_by_module[module_slug]
        for module_index, mother in enumerate(mothers, start=1):
            global_index += 1
            is_incumbent = mother["mother_group"] == "hardest_180_incumbent"
            rows.append(
                {
                    "slot_id": f"AQ-{global_index:04d}",
                    "module": allocation_row["module"],
                    "module_slug": module_slug,
                    "module_slot": module_index,
                    "status": mother.get("queue_status", "awaiting_substantive_authoring"),
                    "mother_source": mother,
                    "required_transformation_mechanisms": (
                        [] if is_incumbent else choose_mechanisms(module_slug, module_index - 1)
                    ),
                    "existing_independent_gold_derivations": 2 if is_incumbent else 0,
                    "minimum_independent_gold_derivations": 2,
                    "requires_blind_reviewers": 2,
                    "requires_model_screening": True,
                    "final_candidate_id": None,
                }
            )
    return rows


def validate_no_text(rows: Sequence[Dict[str, Any]]) -> None:
    """Enforce a metadata-only allowlist, not a fragile text-field denylist."""

    row_keys = {
        "slot_id", "module", "module_slug", "module_slot", "status",
        "mother_source", "required_transformation_mechanisms",
        "minimum_independent_gold_derivations", "requires_blind_reviewers",
        "requires_model_screening", "existing_independent_gold_derivations",
        "final_candidate_id",
    }
    mother_keys = {
        "mother_group", "source_id", "module_slug", "source_unit_ordinal",
        "source_locator_hash", "source_record_id", "family_id",
        "asset_file_sha256", "manifest_sha256", "license_status",
        "contamination_risk", "usage", "requires_statement_boundary_review",
        "manifest_record_sha256", "question_record_sha256", "gold_record_sha256",
        "problem_sha256", "artifact_bundle_sha256", "review_evidence_sha256",
        "incumbent_review_status", "queue_status",
    }
    for row in rows:
        unexpected = set(row) - row_keys
        if unexpected:
            raise ValueError(f"authoring queue has non-metadata row keys: {sorted(unexpected)}")
        mother = row.get("mother_source")
        if not isinstance(mother, dict):
            raise ValueError("authoring queue mother_source must be an object")
        unexpected = set(mother) - mother_keys
        if unexpected:
            raise ValueError(f"authoring queue has non-metadata mother keys: {sorted(unexpected)}")
        flat_metadata = [(key, value) for key, value in row.items() if key != "mother_source"]
        flat_metadata.extend(mother.items())
        for key, value in flat_metadata:
            if isinstance(value, (dict, tuple)):
                raise ValueError(f"authoring queue nested metadata is not allowed at {key}")
            if isinstance(value, list) and any(not isinstance(item, str) for item in value):
                raise ValueError(f"authoring queue list metadata must contain strings at {key}")
            if isinstance(value, str) and len(value) > 128:
                raise ValueError(f"authoring queue metadata string is unexpectedly long at {key}")


def run(args: argparse.Namespace) -> int:
    allocation = load_json(args.allocation)
    advanced_summary = load_json(args.advanced_summary)
    fingerprints = load_jsonl(args.fingerprints)
    rows = build_queue(allocation, advanced_summary, fingerprints)
    validate_no_text(rows)

    module_counts = Counter(row["module_slug"] for row in rows)
    source_counts = Counter(row["mother_source"]["mother_group"] for row in rows)
    source_id_counts = Counter(row["mother_source"]["source_id"] for row in rows)
    queue_status_counts = Counter(row["status"] for row in rows)
    summary = {
        "status": "authoring_queue_not_testset",
        "slot_count": len(rows),
        "module_counts": dict(sorted(module_counts.items())),
        "mother_group_counts": dict(sorted(source_counts.items())),
        "source_id_counts": dict(sorted(source_id_counts.items())),
        "queue_status_counts": dict(sorted(queue_status_counts.items())),
        "allocation_sha256": sha256_file(args.allocation),
        "advanced_source_summary_sha256": sha256_file(args.advanced_summary),
        "fingerprint_inventory_sha256": sha256_file(args.fingerprints),
        "contains_problem_text": False,
        "final_candidate_count": 0,
        "frontier_hard_verified_count": 0,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    queue_path = args.output_dir / "authoring_queue.jsonl"
    summary_path = args.output_dir / "summary.json"
    atomic_write(queue_path, render_jsonl(rows))
    atomic_write(summary_path, render_json(summary))
    manifest = {
        "status": "complete",
        "files": [
            {"relative_path": queue_path.name, "bytes": queue_path.stat().st_size, "sha256": sha256_file(queue_path)},
            {"relative_path": summary_path.name, "bytes": summary_path.stat().st_size, "sha256": sha256_file(summary_path)},
        ],
    }
    atomic_write(args.output_dir / "run_manifest.json", render_json(manifest))
    print(render_json(summary), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocation", type=Path, default=DEFAULT_ALLOCATION)
    parser.add_argument("--advanced-summary", type=Path, default=DEFAULT_ADVANCED_SUMMARY)
    parser.add_argument("--fingerprints", type=Path, default=DEFAULT_FINGERPRINTS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
