#!/usr/bin/env python3
"""Create physically separated blind-review and coordinator files for a draft batch."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

try:
    from scripts.testset_v1 import validate_authoring_batch as batch_validator
except ModuleNotFoundError:  # direct ``py scripts/testset_v1/...`` execution
    import validate_authoring_batch as batch_validator


ROOT = Path(__file__).resolve().parents[2]


def canonical_jsonl(rows: Iterable[Mapping[str, Any]]) -> bytes:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    ).encode("utf-8")


def review_id(key: bytes, batch_id: str, candidate_id: str) -> str:
    digest = hmac.new(key, f"{batch_id}|{candidate_id}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"R-{digest[:24].upper()}"


def blind_row(identifier: str, candidate: Mapping[str, Any]) -> Dict[str, Any]:
    row: Dict[str, Any] = {"id": identifier, "problem": candidate["problem"]}
    if candidate.get("assets"):
        row["assets"] = candidate["assets"]
    return row


def private_row(identifier: str, candidate: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "id": identifier,
        "candidate_id": candidate["candidate_id"],
        "slot_id": candidate["authoring_slot"]["slot_id"],
        "problem_sha256": hashlib.sha256(candidate["problem"].encode("utf-8")).hexdigest(),
        "answer": candidate["answer"],
        "solution": candidate["solution"],
        "rubric": candidate["rubric"],
        "answer_equivalence": candidate.get("answer_equivalence", {}),
    }


def ensure_outside_repository(path: Path) -> None:
    resolved = path.resolve()
    try:
        resolved.relative_to(ROOT.resolve())
    except ValueError:
        return
    raise ValueError(f"private review artifact must be outside repository: {resolved}")


def write_new_file(path: Path, content: bytes) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(content)


def run(args: argparse.Namespace) -> Dict[str, Any]:
    ensure_outside_repository(args.batch_dir)
    ensure_outside_repository(args.output_dir)
    ensure_outside_repository(args.key_file)
    if args.output_dir.exists():
        raise FileExistsError(f"refusing to overwrite existing output directory: {args.output_dir}")

    validation = batch_validator.validate_batch(args.batch_dir, args.queue, args.schema)
    manifest = batch_validator.load_json(args.batch_dir / "batch_manifest.json")
    candidates = batch_validator.load_jsonl(args.batch_dir / "candidates.jsonl")
    key = args.key_file.read_bytes()
    if len(key) < 32:
        raise ValueError("blind-review key file must contain at least 32 bytes")

    batch_id = manifest["batch_id"]
    identifiers = [review_id(key, batch_id, candidate["candidate_id"]) for candidate in candidates]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("review ID collision")
    blind_rows = [blind_row(identifier, candidate) for identifier, candidate in zip(identifiers, candidates)]
    private_rows = [private_row(identifier, candidate) for identifier, candidate in zip(identifiers, candidates)]

    args.output_dir.mkdir(parents=True, exist_ok=False)
    blind_path = args.output_dir / "01_blind_questions.jsonl"
    private_path = args.output_dir / "02_coordinator_key_PRIVATE.jsonl"
    write_new_file(blind_path, canonical_jsonl(blind_rows))
    write_new_file(private_path, canonical_jsonl(private_rows))

    leaked = {"candidate_id", "slot_id", "module", "module_slug", "answer", "solution", "rubric"}
    for row in blind_rows:
        if set(row) - {"id", "problem", "assets"}:
            raise ValueError("blind row contains unexpected fields")
        if leaked.intersection(row):
            raise ValueError("blind row leaks coordinator-only fields")

    output_manifest = {
        "status": "BLIND_REVIEW_READY_NOT_MODEL_SCREENED",
        "batch_id": batch_id,
        "candidate_count": len(candidates),
        "input_sha256": {
            "candidates": batch_validator.sha256_file(args.batch_dir / "candidates.jsonl"),
            "batch_manifest": batch_validator.sha256_file(args.batch_dir / "batch_manifest.json"),
            "queue": batch_validator.sha256_file(args.queue),
            "schema": batch_validator.sha256_file(args.schema),
        },
        "output_sha256": {
            blind_path.name: batch_validator.sha256_file(blind_path),
            private_path.name: batch_validator.sha256_file(private_path),
        },
        "blind_fields": ["id", "problem", "assets(optional)"],
        "validation_status": validation["status"],
        "contains_gold_in_blind_file": False,
    }
    manifest_path = args.output_dir / "manifest.json"
    write_new_file(
        manifest_path,
        (json.dumps(output_manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    )
    return output_manifest


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--batch-dir", type=Path, required=True)
    result.add_argument("--output-dir", type=Path, required=True)
    result.add_argument("--key-file", type=Path, required=True)
    result.add_argument("--queue", type=Path, default=batch_validator.DEFAULT_QUEUE)
    result.add_argument("--schema", type=Path, default=batch_validator.DEFAULT_SCHEMA)
    return result


def main() -> int:
    summary = run(parser().parse_args())
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
