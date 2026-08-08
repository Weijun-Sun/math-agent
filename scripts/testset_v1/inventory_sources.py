"""Inventory Testset 1.0 seed sources without copying source text into reports.

This stage measures volume, traceability, missing gold fields, conservative
18-category mappings, and duplicate risk.  It deliberately does not create
final test questions and never treats a public benchmark row as frontier-hard.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence, Set, Tuple


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTRY = ROOT / "data" / "eval_datasets" / "testset_v1" / "source_registry.json"
DEFAULT_ALLOCATION = ROOT / "data" / "eval_datasets" / "testset_v1" / "allocation.json"
DEFAULT_RAW_ROOT = ROOT / "tmp" / "testset_v1_sources"
DEFAULT_OUTPUT_DIR = ROOT / "tmp" / "testset_v1_inventory"

ZERO_WIDTH = re.compile("[\ufeff\u200b\u200c\u200d\u2060]")
WHITESPACE = re.compile(r"\s+")
NUMBER_TOKEN = re.compile(r"(?<![A-Za-z])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
LATEX_SPACING = re.compile(r"\\(?:left|right|quad|qquad)\b|\\[,;!]")
SINGLE_LATIN = re.compile(r"(?<![A-Za-z])([A-Za-z])(?![A-Za-z])")
TOKEN_PATTERN = re.compile(r"\\[A-Za-z]+|<NUM>|<VAR>|[\w]+|[^\s]", re.UNICODE)
WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")
FORBIDDEN_TEXT_KEYS = {"problem", "statement", "question", "prompt", "answer", "solution", "proof"}


@dataclass
class InternalFingerprint:
    public: Dict[str, Any]
    canonical: str
    structural: str


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def normalize_canonical(text: str) -> str:
    """Conservative normalization; mathematical case and symbols are preserved."""
    value = unicodedata.normalize("NFKC", text)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = ZERO_WIDTH.sub("", value)
    return WHITESPACE.sub(" ", value).strip()


def normalize_structural(text: str) -> str:
    """Loose signature used only to flag possible template/number variants."""
    value = normalize_canonical(text)
    value = LATEX_SPACING.sub("", value)
    value = NUMBER_TOKEN.sub("<NUM>", value)
    value = SINGLE_LATIN.sub("<VAR>", value)
    return WHITESPACE.sub(" ", value).strip()


def char_shingles(text: str, width: int = 5) -> Set[str]:
    compact = WHITESPACE.sub(" ", text)
    if len(compact) <= width:
        return {compact} if compact else set()
    return {compact[index : index + width] for index in range(len(compact) - width + 1)}


def token_shingles(text: str, width: int = 3, maximum: int = 192) -> List[str]:
    tokens = TOKEN_PATTERN.findall(text)
    if not tokens:
        return []
    if len(tokens) <= width:
        return ["\u241f".join(tokens)]
    features = {"\u241f".join(tokens[index : index + width]) for index in range(len(tokens) - width + 1)}
    if len(features) <= maximum:
        return sorted(features)
    # A deterministic hash sample prevents very long statements dominating runtime.
    return [
        feature
        for _, feature in sorted((sha256_text(feature), feature) for feature in features)[:maximum]
    ]


def simhash64(text: str) -> int:
    features = token_shingles(text)
    if not features:
        return 0
    weights = [0] * 64
    for feature in features:
        value = int.from_bytes(hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest(), "big")
        for bit in range(64):
            weights[bit] += 1 if value & (1 << bit) else -1
    result = 0
    for bit, weight in enumerate(weights):
        if weight >= 0:
            result |= 1 << bit
    return result


def hamming64(left: int, right: int) -> int:
    return bin(left ^ right).count("1")


def jaccard(left: Set[str], right: Set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def flatten_values(value: Any) -> Iterator[Any]:
    if isinstance(value, (list, tuple, set)):
        for item in value:
            yield from flatten_values(item)
    elif value is not None:
        yield value


def field_values(record: Dict[str, Any], fields: Sequence[str]) -> List[Any]:
    values: List[Any] = []
    for field in fields:
        if field in record:
            values.extend(flatten_values(record[field]))
    return values


def first_nonempty(record: Dict[str, Any], fields: Sequence[str]) -> Any:
    for field in fields:
        if field not in record:
            continue
        value = record[field]
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        if isinstance(value, (list, tuple, dict)) and not value:
            continue
        return value
    return None


def has_content(value: Any, missing_sentinels: Sequence[Any] = ()) -> bool:
    if value is None:
        return False
    if value in missing_sentinels:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def safe_difficulty(value: Any) -> Optional[str]:
    if not has_content(value):
        return None
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return f"source_{value:g}"
    rendered = re.sub(r"[^A-Za-z0-9_.+-]+", "_", str(value).strip())[:48]
    return f"source_{rendered}" if rendered else None


def safe_quality(record: Dict[str, Any], fields: Sequence[str]) -> Dict[str, Any]:
    output: Dict[str, Any] = {}
    for field in fields:
        value = record.get(field)
        if isinstance(value, (bool, int, float)) or value is None:
            output[field] = value
        elif isinstance(value, str):
            output[field] = re.sub(r"[^\w .+/-]+", "_", value, flags=re.UNICODE)[:80]
    return output


def labels_from_record(record: Dict[str, Any], fields: Sequence[str]) -> List[str]:
    labels = []
    for value in field_values(record, fields):
        if isinstance(value, str) and value.strip():
            labels.append(value.strip())
    return labels


def validate_registry(registry: Dict[str, Any], allocation: Dict[str, Any], schema_path: Path) -> None:
    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover - environment dependency guard
        raise RuntimeError("jsonschema is required for registry validation") from exc

    schema = read_json(schema_path)
    jsonschema.Draft202012Validator(schema).validate(registry)

    source_ids = [source["source_id"] for source in registry["sources"]]
    if len(source_ids) != len(set(source_ids)):
        raise ValueError("source_id values must be unique")

    valid_slugs = {row["module_slug"] for row in allocation["allocations"]}
    for source in registry["sources"]:
        if set(source["licenses"]) != {"code", "data"}:
            raise ValueError(f"{source['source_id']}: code/data licenses must be separate")
        for rule in source["module_mapping"]["rules"]:
            target = rule.get("target")
            if target is not None and target not in valid_slugs:
                raise ValueError(f"{source['source_id']}: unknown mapping target {target}")
            if rule["status"] == "exact" and target is None:
                raise ValueError(f"{source['source_id']}: exact mapping requires target")
            if rule["status"] != "exact" and target is not None:
                raise ValueError(f"{source['source_id']}: non-exact mapping cannot force a target")


def _label_matches(label: str, rule: Dict[str, Any]) -> bool:
    left = label.casefold().strip()
    right = rule["value"].casefold().strip()
    if rule["match"] == "equals":
        return left == right
    return right in left


def map_module(
    labels: Sequence[str],
    mapping: Dict[str, Any],
    module_name_to_slug: Dict[str, str],
) -> Tuple[Optional[str], str, List[str]]:
    exact_targets: Set[str] = set()
    saw_manual = False
    saw_excluded = False

    if mapping["strategy"] == "exact_module_name_then_rules":
        for label in labels:
            if label in module_name_to_slug:
                exact_targets.add(module_name_to_slug[label])

    for label in labels:
        for rule in mapping["rules"]:
            if not _label_matches(label, rule):
                continue
            if rule["status"] == "exact":
                exact_targets.add(rule["target"])
            elif rule["status"] == "manual_review":
                saw_manual = True
            elif rule["status"] == "excluded":
                saw_excluded = True

    targets = sorted(exact_targets)
    if len(targets) == 1:
        return targets[0], "exact", targets
    if len(targets) > 1:
        return None, "conflict", targets
    if saw_manual:
        return None, "manual_review", []
    if saw_excluded:
        return None, "excluded", []
    return None, "unmapped", []


def iter_records(path: Path, file_format: str) -> Iterator[Tuple[int, Optional[Dict[str, Any]], Optional[str]]]:
    if file_format == "jsonl":
        with path.open("r", encoding="utf-8") as handle:
            for ordinal, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError:
                    yield ordinal, None, "invalid_json"
                    continue
                if not isinstance(value, dict):
                    yield ordinal, None, "record_not_object"
                    continue
                yield ordinal, value, None
        return

    try:
        data = read_json(path)
    except json.JSONDecodeError:
        yield 1, None, "invalid_json_document"
        return
    if not isinstance(data, list):
        yield 1, None, "json_root_not_array"
        return
    for ordinal, value in enumerate(data, start=1):
        if not isinstance(value, dict):
            yield ordinal, None, "record_not_object"
        else:
            yield ordinal, value, None


def iter_variants(record: Dict[str, Any], fields: Dict[str, Any]) -> Iterator[Tuple[str, Any, Any, Any]]:
    variants = fields.get("variants") or []
    if variants:
        for variant in variants:
            yield (
                variant["name"],
                record.get(variant["problem"]),
                record.get(variant["answer"]) if variant.get("answer") else None,
                record.get(variant["solution"]) if variant.get("solution") else None,
            )
        return
    yield (
        "base",
        first_nonempty(record, fields.get("problem", [])),
        first_nonempty(record, fields.get("answer", [])),
        first_nonempty(record, fields.get("solution", [])),
    )


def git_revision(path: Path) -> Optional[str]:
    if not (path / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "HEAD"],
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def relative_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def make_fingerprint(
    *,
    source: Dict[str, Any],
    asset: Dict[str, Any],
    relative_file: str,
    file_sha256: str,
    ordinal: int,
    variant_name: str,
    record: Dict[str, Any],
    problem: Any,
    answer: Any,
    solution: Any,
    module_names: Dict[str, str],
    role: str = "seed",
) -> Optional[InternalFingerprint]:
    if not isinstance(problem, str) or not problem.strip():
        return None
    fields = asset["fields"]
    labels = labels_from_record(record, fields.get("labels", []))
    module_slug, mapping_status, candidate_modules = map_module(
        labels, source["module_mapping"], module_names
    )
    difficulty = safe_difficulty(first_nonempty(record, fields.get("difficulty", [])))
    quality = safe_quality(record, fields.get("quality", []))

    locator = f"{source['source_id']}|{asset['asset_id']}|{relative_file}|{ordinal}"
    family_id = "fam_" + sha256_text(locator)[:24]
    opaque_id = "src_" + sha256_text(f"{locator}|{variant_name}")[:24]
    canonical = normalize_canonical(problem)
    structural = normalize_structural(problem)
    labels_hash = sha256_text(json.dumps(labels, ensure_ascii=False, sort_keys=True))
    public = {
        "opaque_record_id": opaque_id,
        "family_id": family_id,
        "source_id": source["source_id"],
        "source_role": role,
        "asset_id": asset["asset_id"],
        "asset_file_sha256": file_sha256,
        "record_ordinal": ordinal,
        "variant": variant_name,
        "record_locator_hash": sha256_text(locator),
        "labels_sha256": labels_hash,
        "module_slug": module_slug,
        "mapping_status": mapping_status,
        "candidate_modules": candidate_modules,
        "raw_sha256": sha256_text(problem),
        "canonical_sha256": sha256_text(canonical),
        "structural_sha256": sha256_text(structural),
        "simhash64": f"{simhash64(structural):016x}",
        "character_count": len(problem),
        "has_answer": has_content(answer, fields.get("missing_sentinels", {}).get("answer", [])),
        "has_solution": has_content(solution, fields.get("missing_sentinels", {}).get("solution", [])),
        "difficulty_bucket": difficulty,
    }
    if quality:
        public["source_quality"] = quality
    return InternalFingerprint(public=public, canonical=canonical, structural=structural)


def inventory_registered_sources(
    registry: Dict[str, Any],
    allocation: Dict[str, Any],
    raw_root: Path,
    strict: bool,
) -> Tuple[List[InternalFingerprint], Dict[str, Any], List[Dict[str, Any]]]:
    module_names = {row["module"]: row["module_slug"] for row in allocation["allocations"]}
    fingerprints: List[InternalFingerprint] = []
    source_summaries: Dict[str, Any] = {}
    parse_errors: List[Dict[str, Any]] = []

    for source in registry["sources"]:
        source_root = raw_root / source["retrieval"]["expected_subdir"]
        expected_revision = source["retrieval"].get("pinned_revision")
        actual_revision = git_revision(source_root)
        revision_ok = expected_revision is None or actual_revision == expected_revision
        stats = {
            "title": source["title"],
            "role": source["usage_policy"]["role"],
            "expected_revision": expected_revision,
            "actual_revision": actual_revision,
            "revision_ok": revision_ok,
            "base_records": 0,
            "candidate_instances": 0,
            "missing_problem": 0,
            "missing_answer": 0,
            "missing_solution": 0,
            "parse_errors": 0,
            "mapping_status": Counter(),
            "module_counts": Counter(),
            "difficulty_buckets": Counter(),
            "assets": [],
        }
        if strict and expected_revision and not revision_ok:
            raise RuntimeError(f"{source['source_id']}: pinned Git revision mismatch")

        for asset in source["assets"]:
            files = sorted(source_root.glob(asset["path_glob"]), key=lambda path: path.as_posix())
            if not files:
                if strict:
                    raise FileNotFoundError(f"{source['source_id']}:{asset['asset_id']} has no matching files")
                stats["assets"].append({"asset_id": asset["asset_id"], "status": "missing"})
                continue

            for path in files:
                file_sha = sha256_file(path)
                expected_sha = asset.get("expected_sha256")
                sha_ok = expected_sha is None or file_sha == expected_sha
                if strict and not sha_ok:
                    raise RuntimeError(f"{source['source_id']}:{asset['asset_id']} file hash mismatch")
                relative_file = relative_posix(path, source_root)
                file_records = 0
                file_instances = 0
                for ordinal, record, error_code in iter_records(path, asset["format"]):
                    if error_code:
                        stats["parse_errors"] += 1
                        parse_errors.append(
                            {
                                "source_id": source["source_id"],
                                "asset_id": asset["asset_id"],
                                "relative_file": relative_file,
                                "record_ordinal": ordinal,
                                "error_code": error_code,
                            }
                        )
                        continue
                    assert record is not None
                    file_records += 1
                    stats["base_records"] += 1
                    for variant_name, problem, answer, solution in iter_variants(record, asset["fields"]):
                        if not isinstance(problem, str) or not problem.strip():
                            stats["missing_problem"] += 1
                            continue
                        item = make_fingerprint(
                            source=source,
                            asset=asset,
                            relative_file=relative_file,
                            file_sha256=file_sha,
                            ordinal=ordinal,
                            variant_name=variant_name,
                            record=record,
                            problem=problem,
                            answer=answer,
                            solution=solution,
                            module_names=module_names,
                        )
                        assert item is not None
                        fingerprints.append(item)
                        file_instances += 1
                        stats["candidate_instances"] += 1
                        if not item.public["has_answer"]:
                            stats["missing_answer"] += 1
                        if not item.public["has_solution"]:
                            stats["missing_solution"] += 1
                        stats["mapping_status"][item.public["mapping_status"]] += 1
                        if item.public["module_slug"]:
                            stats["module_counts"][item.public["module_slug"]] += 1
                        if item.public["difficulty_bucket"]:
                            stats["difficulty_buckets"][item.public["difficulty_bucket"]] += 1
                stats["assets"].append(
                    {
                        "asset_id": asset["asset_id"],
                        "relative_file": relative_file,
                        "bytes": path.stat().st_size,
                        "sha256": file_sha,
                        "expected_sha256_ok": sha_ok,
                        "base_records": file_records,
                        "candidate_instances": file_instances,
                    }
                )

        for key in ("mapping_status", "module_counts", "difficulty_buckets"):
            stats[key] = dict(sorted(stats[key].items()))
        source_summaries[source["source_id"]] = stats

    if strict and parse_errors:
        raise RuntimeError(f"strict inventory found {len(parse_errors)} parse errors")
    return fingerprints, source_summaries, parse_errors


def inventory_comparison_file(
    path: Path,
    allocation: Dict[str, Any],
) -> Tuple[List[InternalFingerprint], List[Dict[str, Any]]]:
    """Fingerprint an existing repository set for contamination comparison only."""
    module_names = {row["module"]: row["module_slug"] for row in allocation["allocations"]}
    source_id = "comparison_" + sha256_text(path.name)[:12]
    source = {
        "source_id": source_id,
        "module_mapping": {"strategy": "exact_module_name_then_rules", "rules": []},
    }
    asset = {
        "asset_id": "comparison",
        "fields": {
            "problem": ["problem", "question", "prompt", "statement"],
            "answer": [],
            "solution": [],
            "labels": ["module", "subject", "category"],
            "difficulty": [],
        },
    }
    file_format = "jsonl" if path.suffix.lower() == ".jsonl" else "json"
    file_sha = sha256_file(path)
    output: List[InternalFingerprint] = []
    errors: List[Dict[str, Any]] = []
    for ordinal, record, error_code in iter_records(path, file_format):
        if error_code:
            errors.append(
                {
                    "source_id": source_id,
                    "asset_id": "comparison",
                    "relative_file": path.name,
                    "record_ordinal": ordinal,
                    "error_code": error_code,
                }
            )
            continue
        assert record is not None
        problem = first_nonempty(record, asset["fields"]["problem"])
        item = make_fingerprint(
            source=source,
            asset=asset,
            relative_file=path.name,
            file_sha256=file_sha,
            ordinal=ordinal,
            variant_name="base",
            record=record,
            problem=problem,
            answer=None,
            solution=None,
            module_names=module_names,
            role="comparison_only",
        )
        if item:
            output.append(item)
    return output, errors


def build_duplicate_clusters(fingerprints: Sequence[InternalFingerprint]) -> List[Dict[str, Any]]:
    exact: Dict[str, List[InternalFingerprint]] = defaultdict(list)
    structural: Dict[str, List[InternalFingerprint]] = defaultdict(list)
    for item in fingerprints:
        exact[item.public["canonical_sha256"]].append(item)
        structural[item.public["structural_sha256"]].append(item)

    clusters: List[Dict[str, Any]] = []
    for digest, members in sorted(exact.items()):
        if len(members) < 2:
            continue
        ids = sorted(member.public["opaque_record_id"] for member in members)
        sources = sorted({member.public["source_id"] for member in members})
        families = {member.public["family_id"] for member in members}
        clusters.append(
            {
                "kind": "canonical_exact",
                "fingerprint_sha256": digest,
                "member_count": len(ids),
                "members": ids,
                "source_ids": sources,
                "cross_source": len(sources) > 1,
                "cross_family": len(families) > 1,
                "review_status": "pending",
            }
        )

    for digest, members in sorted(structural.items()):
        canonical_digests = {member.public["canonical_sha256"] for member in members}
        if len(members) < 2 or len(canonical_digests) < 2:
            continue
        ids = sorted(member.public["opaque_record_id"] for member in members)
        sources = sorted({member.public["source_id"] for member in members})
        clusters.append(
            {
                "kind": "structural_template",
                "fingerprint_sha256": digest,
                "member_count": len(ids),
                "members": ids,
                "source_ids": sources,
                "cross_source": len(sources) > 1,
                "review_status": "pending",
            }
        )
    return clusters


def find_near_duplicates(
    fingerprints: Sequence[InternalFingerprint],
    max_pairs: int,
    max_bucket: int,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    bands: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    simhashes = [int(item.public["simhash64"], 16) for item in fingerprints]
    for index, value in enumerate(simhashes):
        for band in range(4):
            bands[(band, (value >> (band * 16)) & 0xFFFF)].append(index)

    candidate_pairs: Set[Tuple[int, int]] = set()
    skipped_large_buckets = 0
    for members in bands.values():
        if len(members) > max_bucket:
            skipped_large_buckets += 1
            continue
        for left_pos in range(len(members)):
            for right_pos in range(left_pos + 1, len(members)):
                pair = (members[left_pos], members[right_pos])
                candidate_pairs.add(pair if pair[0] < pair[1] else (pair[1], pair[0]))

    output: List[Dict[str, Any]] = []
    evaluated = 0
    truncated = False
    for left_index, right_index in sorted(candidate_pairs):
        if evaluated >= max_pairs:
            truncated = True
            break
        left = fingerprints[left_index]
        right = fingerprints[right_index]
        if left.public["canonical_sha256"] == right.public["canonical_sha256"]:
            continue
        if left.public["structural_sha256"] == right.public["structural_sha256"]:
            continue
        left_len = max(1, len(left.canonical))
        right_len = max(1, len(right.canonical))
        if min(left_len, right_len) / max(left_len, right_len) < 0.65:
            continue
        evaluated += 1
        distance = hamming64(simhashes[left_index], simhashes[right_index])
        score = jaccard(char_shingles(left.canonical), char_shingles(right.canonical))
        if distance <= 3 or score >= 0.88:
            output.append(
                {
                    "kind": "near_duplicate_candidate",
                    "left": left.public["opaque_record_id"],
                    "right": right.public["opaque_record_id"],
                    "simhash_hamming": distance,
                    "character_5gram_jaccard": round(score, 6),
                    "cross_source": left.public["source_id"] != right.public["source_id"],
                    "review_status": "pending",
                }
            )
    return output, {
        "band_candidate_pairs": len(candidate_pairs),
        "evaluated_pairs": evaluated,
        "reported_pairs": len(output),
        "max_pairs": max_pairs,
        "max_bucket": max_bucket,
        "skipped_large_buckets": skipped_large_buckets,
        "truncated": truncated,
    }


def to_jsonable(value: Any) -> Any:
    if isinstance(value, Counter):
        return dict(value)
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


def render_json(value: Any) -> str:
    return json.dumps(to_jsonable(value), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def render_jsonl(rows: Iterable[Dict[str, Any]]) -> str:
    return "".join(
        json.dumps(to_jsonable(row), ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    )


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    temporary.replace(path)


def iter_key_values(value: Any) -> Iterator[Tuple[Optional[str], Any]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield key, item
            yield from iter_key_values(item)
    elif isinstance(value, list):
        for item in value:
            yield None, item
            yield from iter_key_values(item)


def audit_output_payload(value: Any) -> None:
    for key, item in iter_key_values(value):
        if key in FORBIDDEN_TEXT_KEYS:
            raise ValueError(f"output contains forbidden source-text field: {key}")
        if isinstance(item, str):
            if WINDOWS_ABSOLUTE.match(item) or PureWindowsPath(item).is_absolute():
                raise ValueError("output contains an absolute local path")


def file_manifest(paths: Sequence[Path], root: Path) -> List[Dict[str, Any]]:
    return [
        {
            "relative_path": relative_posix(path, root),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        for path in sorted(paths, key=lambda item: item.as_posix())
    ]


def run_inventory(args: argparse.Namespace) -> int:
    registry = read_json(args.registry)
    allocation = read_json(args.allocation)
    schema_path = args.registry.parent / "source_registry.schema.json"
    validate_registry(registry, allocation, schema_path)

    fingerprints, source_summaries, parse_errors = inventory_registered_sources(
        registry, allocation, args.raw_root, args.strict
    )
    seed_count = len(fingerprints)
    comparison_summaries = []
    for compare_path in args.compare:
        items, errors = inventory_comparison_file(compare_path, allocation)
        fingerprints.extend(items)
        parse_errors.extend(errors)
        comparison_summaries.append(
            {
                "file_name": compare_path.name,
                "file_sha256": sha256_file(compare_path),
                "fingerprint_count": len(items),
                "parse_error_count": len(errors),
            }
        )

    duplicates = build_duplicate_clusters(fingerprints)
    near_summary: Dict[str, Any] = {"enabled": False}
    if args.near_duplicates:
        near_rows, near_details = find_near_duplicates(
            fingerprints, args.max_near_pairs, args.max_near_bucket
        )
        duplicates.extend(near_rows)
        near_summary = {"enabled": True, **near_details}

    fingerprints.sort(key=lambda item: item.public["opaque_record_id"])
    duplicates.sort(key=lambda row: (row["kind"], row.get("fingerprint_sha256", ""), row.get("left", "")))
    mapping_review = [
        {
            "opaque_record_id": item.public["opaque_record_id"],
            "source_id": item.public["source_id"],
            "labels_sha256": item.public["labels_sha256"],
            "mapping_status": item.public["mapping_status"],
            "candidate_modules": item.public["candidate_modules"],
            "review_status": "pending",
        }
        for item in fingerprints
        if item.public["source_role"] != "comparison_only" and item.public["mapping_status"] != "exact"
    ]

    module_counts = Counter(
        item.public["module_slug"]
        for item in fingerprints
        if item.public["source_role"] != "comparison_only" and item.public["module_slug"] is not None
    )
    quota_gaps = {
        row["module_slug"]: max(0, row["target_count"] - module_counts[row["module_slug"]])
        for row in allocation["allocations"]
    }
    exact_clusters = [row for row in duplicates if row["kind"] == "canonical_exact"]
    structural_clusters = [row for row in duplicates if row["kind"] == "structural_template"]
    summary = {
        "status": "seed_inventory_only_not_final_testset",
        "registry_sha256": sha256_file(args.registry),
        "allocation_sha256": sha256_file(args.allocation),
        "seed_fingerprint_count": seed_count,
        "comparison_fingerprint_count": len(fingerprints) - seed_count,
        "source_summaries": source_summaries,
        "comparison_summaries": comparison_summaries,
        "mapped_seed_counts": dict(sorted(module_counts.items())),
        "raw_mapped_quota_gaps": quota_gaps,
        "parse_error_count": len(parse_errors),
        "canonical_exact_cluster_count": len(exact_clusters),
        "canonical_exact_member_count": sum(row["member_count"] for row in exact_clusters),
        "structural_template_cluster_count": len(structural_clusters),
        "structural_template_member_count": sum(row["member_count"] for row in structural_clusters),
        "near_duplicate_scan": near_summary,
        "quality_warning": "Counts are raw seed inventory. They do not establish correctness, category validity, novelty, or frontier difficulty.",
    }

    for payload in (
        summary,
        [item.public for item in fingerprints],
        duplicates,
        mapping_review,
        parse_errors,
    ):
        audit_output_payload(payload)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = args.output_dir / "inventory_summary.json"
    fingerprint_path = args.output_dir / "record_fingerprints.jsonl"
    duplicate_path = args.output_dir / "duplicate_clusters.jsonl"
    mapping_path = args.output_dir / "mapping_review.jsonl"
    error_path = args.output_dir / "parse_errors.jsonl"
    atomic_write(summary_path, render_json(summary))
    atomic_write(fingerprint_path, render_jsonl(item.public for item in fingerprints))
    atomic_write(duplicate_path, render_jsonl(duplicates))
    atomic_write(mapping_path, render_jsonl(mapping_review))
    atomic_write(error_path, render_jsonl(parse_errors))

    generated = [summary_path, fingerprint_path, duplicate_path, mapping_path, error_path]
    manifest = {
        "status": "complete",
        "registry_schema_version": registry["schema_version"],
        "source_count": len(registry["sources"]),
        "generated_files": file_manifest(generated, args.output_dir),
    }
    audit_output_payload(manifest)
    atomic_write(args.output_dir / "run_manifest.json", render_json(manifest))
    print(render_json(summary), end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("registry-check")
    check.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    check.add_argument("--allocation", type=Path, default=DEFAULT_ALLOCATION)

    inventory = subparsers.add_parser("inventory")
    inventory.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    inventory.add_argument("--allocation", type=Path, default=DEFAULT_ALLOCATION)
    inventory.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT)
    inventory.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    inventory.add_argument("--compare", type=Path, action="append", default=[])
    inventory.add_argument("--strict", action="store_true")
    inventory.add_argument("--near-duplicates", action="store_true")
    inventory.add_argument("--max-near-pairs", type=int, default=250000)
    inventory.add_argument("--max-near-bucket", type=int, default=200)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "registry-check":
        registry = read_json(args.registry)
        allocation = read_json(args.allocation)
        validate_registry(registry, allocation, args.registry.parent / "source_registry.schema.json")
        print("source registry: OK")
        return 0
    if args.command == "inventory":
        return run_inventory(args)
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())
