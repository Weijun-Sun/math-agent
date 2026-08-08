"""Freeze physically separated blind and private-judge Testset 1.0 packages.

The command refuses to package non-final candidates, quota drift, repeated
families, predictable identifiers, or outputs located inside the repository.
It never stores the HMAC key in either package.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import math
import re
import shutil
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import jsonschema


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALLOCATION = ROOT / "data" / "eval_datasets" / "testset_v1" / "allocation.json"
DEFAULT_CANDIDATE_SCHEMA = ROOT / "data" / "eval_datasets" / "testset_v1" / "candidate.schema.json"
BLIND_KEYS = {"id", "problem", "assets"}
RELEASE_ALLOCATION_SHA256 = "30dd2c44256a1b0a2f70a7c39cef6c2d0a05f49351a46fec499d6f8f6a56c33d"
# Updated together with candidate.schema.json.  Release mode is deliberately
# fail-closed when either policy artifact changes without an explicit review.
RELEASE_CANDIDATE_SCHEMA_SHA256 = "84f2c2baaa890a7f3fb790e87f01a044ca97cde54197ea8330e9cc05e5974790"
RUN_MODES = ("raw_no_skill", "end_to_end", "oracle_route", "strong_gpt_control")
RUNS_PER_MODE = 3
MATHEMATICAL_FAILURE = "mathematical_failure"
ARTIFACT_INDEX_VERSION = "testset-v1-artifact-index-1"
ARTIFACT_TYPES = {
    "verification_derivation",
    "blind_review",
    "model_request",
    "model_response",
    "model_run_evidence",
    "contamination_scan",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hmac_file(key: bytes, path: Path, domain: bytes) -> str:
    digest = hmac.new(key, domain + b"\0", hashlib.sha256)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_problem(text: str) -> str:
    return " ".join(text.replace("\r\n", "\n").replace("\r", "\n").split())


def structural_problem(text: str) -> str:
    """Collapse superficial numeric/punctuation edits used to clone items.

    This is intentionally conservative: it catches parameter-only variants,
    which must share a family and cannot occupy two final slots, without using
    a fuzzy threshold that could merge genuinely different advanced problems.
    """

    value = unicodedata.normalize("NFKC", canonical_problem(text)).casefold()
    value = re.sub(r"(?<![\w])[-+]?\d+(?:[.,]\d+)?(?:e[-+]?\d+)?", " <number> ", value)
    value = re.sub(r"[^\w<>\\]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def canonical_json_sha256(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def problem_sha256(problem: str) -> str:
    return hashlib.sha256(problem.encode("utf-8")).hexdigest()


def run_evidence_hash(run: Dict[str, Any]) -> str:
    """Hash every immutable field of one screening attempt.

    The digest is not a signature, but together with a unique attempt id and
    request hash it makes accidental replay and cross-candidate reuse
    detectable at freeze time.
    """

    return canonical_json_sha256({key: value for key, value in run.items() if key != "run_evidence_hash"})


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON at line {line_number}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"line {line_number} is not a JSON object")
            rows.append(value)
    return rows


def load_artifact_index(path: Path) -> Dict[str, Dict[str, Any]]:
    """Load a typed artifact index and rehash every external evidence file."""

    raw = json.loads(path.read_text(encoding="utf-8"))
    return validate_artifact_index(raw, path)


def validate_artifact_index(raw: Any, index_path: Path) -> Dict[str, Dict[str, Any]]:
    """Validate parsed index metadata against files below the index directory."""

    if not isinstance(raw, dict) or raw.get("schema_version") != ARTIFACT_INDEX_VERSION:
        raise ValueError(f"artifact index schema_version must be {ARTIFACT_INDEX_VERSION}")
    entries = raw.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ValueError("artifact index must contain a non-empty entries array")

    root = index_path.resolve().parent
    indexed: Dict[str, Dict[str, Any]] = {}
    relative_paths: SetLike = SetLike()
    for ordinal, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            raise ValueError(f"artifact index entry {ordinal} is not an object")
        digest = entry.get("sha256")
        artifact_type = entry.get("artifact_type")
        relative_path = entry.get("relative_path")
        expected_bytes = entry.get("bytes")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"artifact index entry {ordinal} has an invalid sha256")
        if artifact_type not in ARTIFACT_TYPES:
            raise ValueError(f"artifact index entry {ordinal} has an invalid artifact_type")
        if not isinstance(relative_path, str) or not relative_path:
            raise ValueError(f"artifact index entry {ordinal} has no relative_path")
        if not isinstance(expected_bytes, int) or isinstance(expected_bytes, bool) or expected_bytes < 0:
            raise ValueError(f"artifact index entry {ordinal} has invalid bytes")
        relative = Path(relative_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"artifact index entry {ordinal} escapes the artifact root")
        artifact_path = (root / relative).resolve()
        try:
            artifact_path.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"artifact index entry {ordinal} escapes the artifact root") from exc
        if not artifact_path.is_file():
            raise ValueError(f"artifact index entry {ordinal} file is missing: {relative_path}")
        if artifact_path.stat().st_size != expected_bytes:
            raise ValueError(f"artifact index entry {ordinal} byte count mismatch")
        if sha256_file(artifact_path) != digest:
            raise ValueError(f"artifact index entry {ordinal} sha256 mismatch")
        if digest in indexed:
            raise ValueError(f"duplicate artifact digest: {digest}")
        relative_paths.add_unique(relative_path, "artifact relative_path")
        indexed[digest] = entry
    return indexed


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_jsonl(rows: Iterable[Dict[str, Any]]) -> str:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    )


def load_key(path: Path) -> bytes:
    key = path.read_bytes().strip()
    if len(key) < 32:
        raise ValueError("freeze key must contain at least 32 bytes")
    return key


def opaque_id(key: bytes, candidate_id: str) -> str:
    digest = hmac.new(key, b"id\0" + candidate_id.encode("utf-8"), hashlib.sha256).digest()[:10]
    token = base64.b32encode(digest).decode("ascii").rstrip("=")
    return "T1-" + token


def secret_order_key(key: bytes, candidate_id: str) -> bytes:
    return hmac.new(key, b"order\0" + candidate_id.encode("utf-8"), hashlib.sha256).digest()


def ensure_outside_repository(path: Path, repository: Path = ROOT) -> None:
    resolved = path.resolve()
    try:
        resolved.relative_to(repository.resolve())
    except ValueError:
        return
    raise ValueError("release-private inputs and blind/judge packages must be outside the repository")


def validate_release_contract(allocation_path: Path, schema_path: Path, *, unsafe_dev: bool) -> None:
    """Pin release packaging to the reviewed allocation and candidate schema."""

    if unsafe_dev:
        return
    actual_allocation = sha256_file(allocation_path)
    actual_schema = sha256_file(schema_path)
    if actual_allocation != RELEASE_ALLOCATION_SHA256:
        raise ValueError(
            "release allocation hash mismatch; use the reviewed allocation or --unsafe-dev for non-release tests"
        )
    if actual_schema != RELEASE_CANDIDATE_SCHEMA_SHA256:
        raise ValueError(
            "release candidate schema hash mismatch; review and pin the schema or use --unsafe-dev for tests"
        )


def has_substantive_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, bool):
        return True
    if isinstance(value, (int, float)):
        return not isinstance(value, float) or math.isfinite(value)
    if isinstance(value, (list, tuple)):
        return bool(value) and any(has_substantive_value(item) for item in value)
    if isinstance(value, dict):
        return bool(value) and any(has_substantive_value(item) for item in value.values())
    return False


def queue_by_slot(authoring_queue: Optional[Sequence[Dict[str, Any]]], target_total: int) -> Optional[Dict[str, Dict[str, Any]]]:
    if authoring_queue is None:
        return None
    if len(authoring_queue) != target_total:
        raise ValueError(f"authoring queue must contain exactly {target_total} slots")
    indexed: Dict[str, Dict[str, Any]] = {}
    source_locators: SetLike = SetLike()
    for index, row in enumerate(authoring_queue, start=1):
        slot_id = row.get("slot_id")
        source = row.get("mother_source")
        if not isinstance(slot_id, str) or not slot_id:
            raise ValueError(f"authoring queue row {index} has no slot_id")
        if slot_id in indexed:
            raise ValueError(f"duplicate authoring queue slot: {slot_id}")
        if not isinstance(source, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(source.get("source_locator_hash", ""))):
            raise ValueError(f"authoring queue row {index} has no valid source locator")
        source_locators.add_unique(source["source_locator_hash"], "authoring queue source locator")
        indexed[slot_id] = row
    return indexed


def validate_run_screen(candidate_id: str, problem: str, model_screen: Dict[str, Any]) -> None:
    runs = model_screen["runs"]
    run_counts = Counter(run["mode"] for run in runs)
    expected_counts = {mode: RUNS_PER_MODE for mode in RUN_MODES}
    if dict(run_counts) != expected_counts:
        raise ValueError(f"{candidate_id}: model runs must be exactly three per required mode")

    expected_problem_hash = problem_sha256(problem)
    attempt_ids: SetLike = SetLike()
    evidence_hashes: SetLike = SetLike()
    request_hashes: SetLike = SetLike()
    by_mode: Dict[str, List[Dict[str, Any]]] = {mode: [] for mode in RUN_MODES}
    allowed_outcomes = {
        "raw_no_skill": {"pass", MATHEMATICAL_FAILURE},
        "end_to_end": {"pass", MATHEMATICAL_FAILURE, "routing_causal_failure"},
        "oracle_route": {"pass", MATHEMATICAL_FAILURE},
        "strong_gpt_control": {"pass", MATHEMATICAL_FAILURE},
    }
    for run in runs:
        mode = run["mode"]
        attempt_ids.add_unique(run["attempt_id"], "model attempt_id")
        evidence_hashes.add_unique(run["run_evidence_hash"], "model run_evidence_hash")
        request_hashes.add_unique(run["request_hash"], "model request_hash")
        if run["candidate_problem_sha256"] != expected_problem_hash:
            raise ValueError(f"{candidate_id}: model run is bound to a different problem")
        if run["run_evidence_hash"] != run_evidence_hash(run):
            raise ValueError(f"{candidate_id}: model run evidence hash does not match its payload")
        if run["outcome"] not in allowed_outcomes[mode]:
            raise ValueError(
                f"{candidate_id}: {mode} outcome {run['outcome']} is not valid hardness evidence"
            )
        by_mode[mode].append(run)

    intern_models = {run["model_id"] for mode in RUN_MODES[:3] for run in by_mode[mode]}
    strong_models = {run["model_id"] for run in by_mode["strong_gpt_control"]}
    if len(intern_models) != 1:
        raise ValueError(f"{candidate_id}: the three Intern-S modes must use one fixed model snapshot")
    if len(strong_models) != 1 or not intern_models.isdisjoint(strong_models):
        raise ValueError(f"{candidate_id}: strong GPT control must use one distinct fixed model snapshot")

    passes = {mode: sum(run["outcome"] == "pass" for run in mode_runs) for mode, mode_runs in by_mode.items()}
    math_failures = {
        mode: sum(run["outcome"] == MATHEMATICAL_FAILURE for run in mode_runs)
        for mode, mode_runs in by_mode.items()
    }
    for mode in ("raw_no_skill", "end_to_end", "strong_gpt_control"):
        if passes[mode] > 1:
            raise ValueError(f"{candidate_id}: {mode} exceeds the frontier-hard pass ceiling of 1/3")
    if math_failures["oracle_route"] < 1:
        raise ValueError(f"{candidate_id}: oracle_route needs a genuine mathematical_failure")

    if model_screen["status"] == "ultra_hard":
        for mode in ("raw_no_skill", "end_to_end", "strong_gpt_control"):
            if passes[mode] != 0:
                raise ValueError(f"{candidate_id}: ultra_hard requires {mode} to pass 0/3")
        if math_failures["oracle_route"] < 2:
            raise ValueError(f"{candidate_id}: ultra_hard requires at least 2/3 oracle mathematical failures")


def validate_artifact_references(
    candidate_id: str,
    row: Dict[str, Any],
    artifact_index: Dict[str, Dict[str, Any]],
) -> None:
    required: List[Tuple[str, str]] = []
    required.extend(
        (digest, "verification_derivation") for digest in row["verification"]["artifact_hashes"]
    )
    required.extend((review["review_hash"], "blind_review") for review in row["reviews"])
    required.extend(
        (digest, "contamination_scan") for digest in row["contamination"]["artifact_hashes"]
    )
    for run in row["model_screen"]["runs"]:
        required.extend(
            (
                (run["request_hash"], "model_request"),
                (run["response_hash"], "model_response"),
                (run["run_evidence_hash"], "model_run_evidence"),
            )
        )
    for digest, expected_type in required:
        entry = artifact_index.get(digest)
        if entry is None:
            raise ValueError(f"{candidate_id}: {expected_type} artifact {digest} is absent from the index")
        if entry["artifact_type"] != expected_type:
            raise ValueError(
                f"{candidate_id}: artifact {digest} is typed {entry['artifact_type']}, expected {expected_type}"
            )


def validate_candidates(
    rows: Sequence[Dict[str, Any]],
    allocation: Dict[str, Any],
    schema: Dict[str, Any],
    authoring_queue: Optional[Sequence[Dict[str, Any]]] = None,
    artifact_index: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, int]:
    validator = jsonschema.Draft202012Validator(schema)
    target_total = allocation["target_total"]
    if len(rows) != target_total:
        raise ValueError(f"expected {target_total} final candidates, found {len(rows)}")

    ids: SetLike = SetLike()
    families: SetLike = SetLike()
    authoring_slots: SetLike = SetLike()
    authoring_source_locators: SetLike = SetLike()
    problem_hashes: SetLike = SetLike()
    structural_hashes: SetLike = SetLike()
    module_counts: Counter[str] = Counter()
    indexed_queue = queue_by_slot(authoring_queue, target_total)
    allocation_modules = {
        allocation_row["module_slug"]: allocation_row.get("module")
        for allocation_row in allocation["allocations"]
    }

    for index, row in enumerate(rows, start=1):
        errors = sorted(validator.iter_errors(row), key=lambda error: list(error.path))
        if errors:
            location = ".".join(str(part) for part in errors[0].path)
            raise ValueError(f"candidate row {index} violates schema at {location}: {errors[0].message}")
        if row["candidate_status"] != "final":
            raise ValueError(f"candidate row {index} is not final")
        ids.add_unique(row["candidate_id"], "candidate_id")
        families.add_unique(row["family_id"], "family_id")
        authoring_slot = row["authoring_slot"]
        authoring_slots.add_unique(authoring_slot["slot_id"], "authoring slot_id")
        authoring_source_locators.add_unique(
            authoring_slot["source_locator_hash"], "authoring source locator"
        )
        problem_hashes.add_unique(
            hashlib.sha256(canonical_problem(row["problem"]).encode("utf-8")).hexdigest(),
            "canonical problem",
        )
        structural_hashes.add_unique(
            hashlib.sha256(structural_problem(row["problem"]).encode("utf-8")).hexdigest(),
            "parameter-only/structural problem family",
        )
        if not has_substantive_value(row["answer"]):
            raise ValueError(f"{row['candidate_id']}: answer must be non-null and substantive")
        if len(row["solution"].strip()) < 80:
            raise ValueError(f"{row['candidate_id']}: solution evidence must contain at least 80 characters")
        artifacts = row["verification"]["artifact_hashes"]
        if (
            len(artifacts) < row["verification"]["independent_derivations"]
            or len(set(artifacts)) != len(artifacts)
        ):
            raise ValueError(
                f"{row['candidate_id']}: each independent derivation needs a distinct verification artifact"
            )
        if not row["contamination"]["scanned_corpora"]:
            raise ValueError(f"{row['candidate_id']}: contamination scan evidence is required")

        source_locators = {source["record_locator_hash"] for source in row["sources"]}
        if authoring_slot["source_locator_hash"] not in source_locators:
            raise ValueError(f"{row['candidate_id']}: authoring slot is not bound to a declared source")
        if indexed_queue is not None:
            queue_row = indexed_queue.get(authoring_slot["slot_id"])
            if queue_row is None:
                raise ValueError(f"{row['candidate_id']}: authoring slot is absent from the frozen queue")
            if canonical_json_sha256(queue_row) != authoring_slot["queue_record_sha256"]:
                raise ValueError(f"{row['candidate_id']}: authoring queue record hash mismatch")
            if queue_row["module_slug"] != row["module_slug"]:
                raise ValueError(f"{row['candidate_id']}: authoring queue module mismatch")
            queue_locator = queue_row["mother_source"]["source_locator_hash"]
            if queue_locator != authoring_slot["source_locator_hash"]:
                raise ValueError(f"{row['candidate_id']}: authoring queue source locator mismatch")
        if row.get("assets"):
            raise ValueError("asset packaging is not enabled; embed no unresolved external assets")
        module_counts[row["module_slug"]] += 1
        expected_module = allocation_modules.get(row["module_slug"])
        if expected_module is not None and row["module"] != expected_module:
            raise ValueError(
                f"{row['candidate_id']}: module name does not match allocation for {row['module_slug']}"
            )
        if len({review["reviewer_id"] for review in row["reviews"]}) < 2:
            raise ValueError(f"{row['candidate_id']}: two distinct blind reviewers are required")
        if len({review["review_hash"] for review in row["reviews"]}) != len(row["reviews"]):
            raise ValueError(f"{row['candidate_id']}: review evidence hashes must be distinct")
        if any(review["verdict"] != "pass" for review in row["reviews"]):
            raise ValueError(f"{row['candidate_id']}: all retained reviews must pass")
        validate_run_screen(row["candidate_id"], row["problem"], row["model_screen"])
        if artifact_index is not None:
            validate_artifact_references(row["candidate_id"], row, artifact_index)

    expected = {row["module_slug"]: row["target_count"] for row in allocation["allocations"]}
    if dict(module_counts) != expected:
        missing = {slug: expected[slug] - module_counts[slug] for slug in expected if expected[slug] != module_counts[slug]}
        raise ValueError(f"frozen category quota mismatch: {missing}")
    if indexed_queue is not None and authoring_slots.values != set(indexed_queue):
        raise ValueError("final candidates do not consume every authoring queue slot exactly once")
    return dict(sorted(module_counts.items()))


class SetLike:
    """Small helper that gives duplicate errors a precise field name."""

    def __init__(self) -> None:
        self.values = set()

    def add_unique(self, value: str, label: str) -> None:
        if value in self.values:
            raise ValueError(f"duplicate {label}: {value}")
        self.values.add(value)


def build_rows(rows: Sequence[Dict[str, Any]], key: bytes) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    ordered = sorted(rows, key=lambda row: secret_order_key(key, row["candidate_id"]))
    blind_rows = []
    judge_rows = []
    seen_public_ids = set()
    for row in ordered:
        public_id = opaque_id(key, row["candidate_id"])
        if public_id in seen_public_ids:
            raise ValueError("opaque identifier collision")
        seen_public_ids.add(public_id)
        blind = {"id": public_id, "problem": row["problem"]}
        if set(blind) - BLIND_KEYS:
            raise AssertionError("blind allowlist violated")
        blind_rows.append(blind)
        judge_rows.append(
            {
                "id": public_id,
                "authoring_id": row["candidate_id"],
                "family_id": row["family_id"],
                "module": row["module"],
                "module_slug": row["module_slug"],
                "subfield": row["subfield"],
                "problem_type": row["problem_type"],
                "answer_kind": row["answer_kind"],
                "answer": row["answer"],
                "solution": row["solution"],
                "rubric": row["rubric"],
                "answer_equivalence": row.get("answer_equivalence", {}),
                "sources": row["sources"],
                "transformation": row["transformation"],
                "verification": row["verification"],
                "contamination": row["contamination"],
                "reviews": row["reviews"],
                "model_screen": row["model_screen"],
            }
        )
    return blind_rows, judge_rows


def write_staged_package(target: Path, files: Dict[str, str]) -> None:
    ensure_outside_repository(target)
    if target.exists():
        raise FileExistsError(f"refusing to overwrite existing package: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.build-", dir=str(target.parent)))
    try:
        for relative, content in files.items():
            destination = staging / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
        staging.replace(target)
    except Exception:
        # The target is a freshly-created, verified staging directory under the
        # caller-selected parent; removing it cannot touch pre-existing data.
        if staging.exists() and staging.resolve().parent == target.parent.resolve():
            shutil.rmtree(staging)
        raise


def package_hashes(files: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
    return {
        name: {
            "bytes": len(content.encode("utf-8")),
            "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        }
        for name, content in sorted(files.items())
    }


def run(args: argparse.Namespace) -> int:
    validate_release_contract(args.allocation, args.candidate_schema, unsafe_dev=args.unsafe_dev)
    if args.authoring_queue is None and not args.unsafe_dev:
        raise ValueError("--authoring-queue is required for a release freeze")
    if args.artifact_index is None and not args.unsafe_dev:
        raise ValueError("--artifact-index is required for a release freeze")
    ensure_outside_repository(args.candidates)
    ensure_outside_repository(args.blind_output)
    ensure_outside_repository(args.judge_output)
    if args.key_file is not None:
        ensure_outside_repository(args.key_file)
    if args.artifact_index is not None and not args.unsafe_dev:
        ensure_outside_repository(args.artifact_index)
    if args.blind_output.resolve() == args.judge_output.resolve():
        raise ValueError("blind and judge outputs must be different directories")
    if args.blind_output.exists() or args.judge_output.exists():
        raise FileExistsError("refusing to overwrite an existing blind or judge package")

    allocation = json.loads(args.allocation.read_text(encoding="utf-8"))
    schema = json.loads(args.candidate_schema.read_text(encoding="utf-8"))
    rows = read_jsonl(args.candidates)
    authoring_queue = read_jsonl(args.authoring_queue) if args.authoring_queue is not None else None
    artifact_index = load_artifact_index(args.artifact_index) if args.artifact_index is not None else None
    module_counts = validate_candidates(rows, allocation, schema, authoring_queue, artifact_index)
    if args.validate_only:
        print("final candidates: validation passed")
        return 0

    key = load_key(args.key_file)
    blind_rows, judge_rows = build_rows(rows, key)
    blind_files = {
        "questions.jsonl": render_jsonl(blind_rows),
        "README.md": (
            "# Testset 1.0 blind questions\n\n"
            "This package contains only opaque IDs and self-contained questions. "
            "It contains no subject, answer type, source, difficulty, gold, or scoring hints.\n"
        ),
    }
    judge_files = {
        "gold.jsonl": render_jsonl(judge_rows),
        "allocation.json": render_json(allocation),
    }
    freeze_manifest = {
        "dataset": allocation["dataset"],
        "status": "frozen",
        "count": len(rows),
        "module_counts": module_counts,
        "candidate_input_sha256": sha256_file(args.candidates),
        "allocation_sha256": sha256_file(args.allocation),
        "candidate_schema_sha256": sha256_file(args.candidate_schema),
        "authoring_queue_sha256": sha256_file(args.authoring_queue) if args.authoring_queue is not None else None,
        "artifact_index_sha256": sha256_file(args.artifact_index) if args.artifact_index is not None else None,
        "artifact_index_authentication": (
            {
                "algorithm": "HMAC-SHA256",
                "domain": "testset-v1-artifact-index",
                "key_id": hashlib.sha256(key).hexdigest()[:16],
                "hmac_sha256": hmac_file(key, args.artifact_index, b"testset-v1-artifact-index"),
            }
            if args.artifact_index is not None
            else None
        ),
        "release_contract_enforced": not args.unsafe_dev,
        "id_scheme": "HMAC-SHA256 truncated to 80 bits and Base32 encoded",
        "order_scheme": "ascending secret HMAC-SHA256 order key",
        "blind_files": package_hashes(blind_files),
        "judge_files": package_hashes(judge_files),
    }
    blind_files["freeze_manifest.json"] = render_json(
        {
            "dataset": freeze_manifest["dataset"],
            "status": "frozen_blind",
            "count": freeze_manifest["count"],
            "files": freeze_manifest["blind_files"],
        }
    )
    judge_files["freeze_manifest.json"] = render_json(freeze_manifest)
    write_staged_package(args.blind_output, blind_files)
    write_staged_package(args.judge_output, judge_files)
    print(f"blind package: {args.blind_output}")
    print(f"judge package: {args.judge_output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--allocation", type=Path, default=DEFAULT_ALLOCATION)
    parser.add_argument("--candidate-schema", type=Path, default=DEFAULT_CANDIDATE_SCHEMA)
    parser.add_argument(
        "--authoring-queue",
        type=Path,
        help="exact queue JSONL whose slots and mother-source locators are consumed by the candidates",
    )
    parser.add_argument(
        "--artifact-index",
        type=Path,
        help=(
            "external typed evidence index; every listed artifact file is rehashed and every final evidence hash "
            "must resolve"
        ),
    )
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--blind-output", type=Path, required=True)
    parser.add_argument("--judge-output", type=Path, required=True)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument(
        "--unsafe-dev",
        action="store_true",
        help="allow unpinned allocation/schema or no authoring queue; never use for a release",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.validate_only and args.key_file is None:
        raise SystemExit("--key-file is required unless --validate-only is used")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
