#!/usr/bin/env python3
"""Scan private draft candidates against the audited local mother-problem inventory.

This is a first-pass local scan only.  A clean result does not set a candidate's
formal contamination status to ``clear``; web/public-corpus and final-set scans
remain mandatory before release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

try:
    from scripts.testset_v1 import inventory_sources
    from scripts.testset_v1 import validate_authoring_batch as batch_validator
except ModuleNotFoundError:  # direct script execution
    import inventory_sources
    import validate_authoring_batch as batch_validator


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INVENTORY = ROOT / "tmp" / "testset_v1_inventory" / "record_fingerprints.jsonl"


def render_jsonl(rows: Iterable[Mapping[str, Any]]) -> bytes:
    return "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    ).encode("utf-8")


def write_new(path: Path, content: bytes) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing file: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(content)


def fingerprint_problem(problem: str) -> Dict[str, Any]:
    canonical = inventory_sources.normalize_canonical(problem)
    structural = inventory_sources.normalize_structural(problem)
    return {
        "canonical_sha256": inventory_sources.sha256_text(canonical),
        "structural_sha256": inventory_sources.sha256_text(structural),
        "simhash64": f"{inventory_sources.simhash64(canonical):016x}",
        "character_count": len(problem),
    }


def build_indexes(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    canonical: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    structural: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    simhash_rows = []
    for row in rows:
        canonical[row["canonical_sha256"]].append(row)
        structural[row["structural_sha256"]].append(row)
        simhash_rows.append((int(row["simhash64"], 16), row))
    return {"canonical": canonical, "structural": structural, "simhash": simhash_rows}


def public_match(row: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "source_id": row["source_id"],
        "opaque_record_id": row["opaque_record_id"],
        "record_locator_hash": row["record_locator_hash"],
        "family_id": row["family_id"],
        "module_slug": row["module_slug"],
    }


def scan_candidates(
    candidates: List[Mapping[str, Any]],
    inventory_rows: List[Mapping[str, Any]],
    *,
    near_hamming: int,
) -> List[Dict[str, Any]]:
    indexes = build_indexes(inventory_rows)
    candidate_fingerprints = {
        row["candidate_id"]: fingerprint_problem(row["problem"]) for row in candidates
    }
    output = []
    for candidate in candidates:
        candidate_id = candidate["candidate_id"]
        fp = candidate_fingerprints[candidate_id]
        exact = [public_match(row) for row in indexes["canonical"].get(fp["canonical_sha256"], [])]
        structural = [
            public_match(row) for row in indexes["structural"].get(fp["structural_sha256"], [])
        ]
        candidate_simhash = int(fp["simhash64"], 16)
        near = []
        for source_simhash, source in indexes["simhash"]:
            distance = inventory_sources.hamming64(candidate_simhash, source_simhash)
            if distance <= near_hamming:
                near.append({**public_match(source), "hamming_distance": distance})
        near.sort(key=lambda row: (row["hamming_distance"], row["source_id"], row["opaque_record_id"]))

        peer_exact = []
        peer_structural = []
        for other_id, other_fp in candidate_fingerprints.items():
            if other_id == candidate_id:
                continue
            if other_fp["canonical_sha256"] == fp["canonical_sha256"]:
                peer_exact.append(other_id)
            if other_fp["structural_sha256"] == fp["structural_sha256"]:
                peer_structural.append(other_id)

        status = "REJECT_EXACT_MATCH" if exact or peer_exact else (
            "MANUAL_REVIEW" if structural or near or peer_structural else "PASS_LOCAL_ONLY"
        )
        output.append(
            {
                "candidate_id": candidate_id,
                "slot_id": candidate["authoring_slot"]["slot_id"],
                **fp,
                "status": status,
                "canonical_exact_matches": exact,
                "structural_template_matches": structural,
                "near_simhash_matches": near,
                "peer_exact_candidate_ids": sorted(peer_exact),
                "peer_structural_candidate_ids": sorted(peer_structural),
                "near_hamming_threshold": near_hamming,
                "contains_problem_text": False,
            }
        )
    return output


def run(args: argparse.Namespace) -> Dict[str, Any]:
    batch_validator.validate_batch(args.batch_dir, args.queue, args.schema)
    if args.output_dir.exists():
        raise FileExistsError(f"refusing to overwrite existing output directory: {args.output_dir}")
    try:
        args.output_dir.resolve().relative_to(ROOT.resolve())
    except ValueError:
        pass
    else:
        raise ValueError("contamination scan output must be outside repository")

    candidates_path = args.batch_dir / "candidates.jsonl"
    candidates = batch_validator.load_jsonl(candidates_path)
    inventory_rows = batch_validator.load_jsonl(args.inventory)
    rows = scan_candidates(candidates, inventory_rows, near_hamming=args.near_hamming)

    args.output_dir.mkdir(parents=True, exist_ok=False)
    scan_path = args.output_dir / "contamination_scan.jsonl"
    write_new(scan_path, render_jsonl(rows))
    status_counts = Counter(row["status"] for row in rows)
    summary = {
        "status": "REJECT" if status_counts["REJECT_EXACT_MATCH"] else (
            "PASS_WITH_MANUAL_REVIEW" if status_counts["MANUAL_REVIEW"] else "PASS_LOCAL_ONLY"
        ),
        "scope": "local audited inventory only; public web and final-set rescans still required",
        "candidate_count": len(rows),
        "inventory_record_count": len(inventory_rows),
        "status_counts": dict(sorted(status_counts.items())),
        "near_hamming_threshold": args.near_hamming,
        "input_sha256": {
            "candidates": batch_validator.sha256_file(candidates_path),
            "inventory": batch_validator.sha256_file(args.inventory),
            "queue": batch_validator.sha256_file(args.queue),
        },
        "scan_sha256": batch_validator.sha256_file(scan_path),
        "formal_contamination_clear_count": 0,
        "contains_problem_text": False,
    }
    summary_path = args.output_dir / "summary.json"
    write_new(
        summary_path,
        (json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    )
    manifest = {
        "status": summary["status"],
        "input_sha256": summary["input_sha256"],
        "output_sha256": {
            scan_path.name: batch_validator.sha256_file(scan_path),
            summary_path.name: batch_validator.sha256_file(summary_path),
        },
        "contains_problem_text": False,
    }
    write_new(
        args.output_dir / "manifest.json",
        (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    )
    return summary


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--batch-dir", type=Path, required=True)
    result.add_argument("--output-dir", type=Path, required=True)
    result.add_argument("--queue", type=Path, default=batch_validator.DEFAULT_QUEUE)
    result.add_argument("--schema", type=Path, default=batch_validator.DEFAULT_SCHEMA)
    result.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    result.add_argument("--near-hamming", type=int, default=3)
    return result


def main() -> int:
    summary = run(parser().parse_args())
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
