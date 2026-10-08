"""Run a reproducible baseline/routed Skill A/B pair.

The two runs use separate output directories but the same input file, model,
budgets, concurrency, and selected rows.  A pair manifest is written before
the first request so the evaluator can reject mismatched or stale runs.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from math_agent.agent_algorithms.config import load_agent_config


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _config_snapshot(config: Any, skill_routing_enabled: bool) -> dict[str, Any]:
    values = dataclasses.asdict(config)
    values["skill_routing_enabled"] = bool(skill_routing_enabled)
    values.pop("intern_api_key", None)
    return values


def _problem_indices(path: Path, only_idx: list[int] | None) -> list[int]:
    selected = set(only_idx or [])
    indices: list[int] = []
    with path.open(encoding="utf-8-sig") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            row = json.loads(raw)
            idx = int(row["idx"])
            if not selected or idx in selected:
                indices.append(idx)
    return indices


def _ensure_fresh(directory: Path) -> None:
    if not directory.exists():
        directory.mkdir(parents=True, exist_ok=True)
        return
    stale = [path for path in directory.glob("*.json") if path.stem.isdigit()]
    if stale:
        raise FileExistsError(
            f"refusing to reuse output directory with result files: {directory}"
        )


def _run_variant(
    input_path: Path,
    output_dir: Path,
    indices: list[int],
    skill_enabled: bool,
    max_concurrency: int,
) -> int:
    command = [
        sys.executable,
        str(Path(__file__).resolve().parents[1] / "main.py"),
        str(input_path),
        str(output_dir),
        "--max-concurrency",
        str(max_concurrency),
    ]
    for idx in indices:
        command.extend(["--only_idx", str(idx)])
    environment = os.environ.copy()
    environment["INTERN_SKILL_ROUTING"] = "1" if skill_enabled else "0"
    completed = subprocess.run(command, env=environment, check=False)
    return int(completed.returncode)


def run_pair(
    input_path: Path,
    output_root: Path,
    *,
    only_idx: list[int] | None = None,
    max_concurrency: int = 1,
) -> dict[str, Any]:
    input_path = input_path.resolve()
    output_root = output_root.resolve()
    baseline_dir = output_root / "baseline"
    routed_dir = output_root / "routed"
    _ensure_fresh(baseline_dir)
    _ensure_fresh(routed_dir)
    indices = _problem_indices(input_path, only_idx)
    if not indices:
        raise ValueError("the selected input contains no rows")
    base_config = load_agent_config()
    base_snapshot = _config_snapshot(base_config, False)
    routed_snapshot = _config_snapshot(base_config, True)
    same_budget_fields = {
        key: value
        for key, value in base_snapshot.items()
        if key != "skill_routing_enabled"
    }
    pair_manifest = {
        "version": "skill-ab-v1",
        "input_path": str(input_path),
        "input_sha256": _sha256(input_path),
        "selected_indices": indices,
        "baseline": base_snapshot,
        "routed": routed_snapshot,
        "same_input": True,
        "same_model": base_snapshot.get("intern_model") == routed_snapshot.get("intern_model"),
        "same_budgets": same_budget_fields == {
            key: value
            for key, value in routed_snapshot.items()
            if key != "skill_routing_enabled"
        },
        "max_concurrency": int(max_concurrency),
    }
    manifest_path = output_root / "pair_manifest.json"
    output_root.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(pair_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    baseline_code = _run_variant(
        input_path,
        baseline_dir,
        indices,
        False,
        max_concurrency,
    )
    routed_code = _run_variant(
        input_path,
        routed_dir,
        indices,
        True,
        max_concurrency,
    )
    pair_manifest["baseline_returncode"] = baseline_code
    pair_manifest["routed_returncode"] = routed_code
    manifest_path.write_text(
        json.dumps(pair_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "manifest": str(manifest_path),
        "baseline": str(baseline_dir),
        "routed": str(routed_dir),
        "baseline_returncode": baseline_code,
        "routed_returncode": routed_code,
        "selected_indices": indices,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--problems", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--only-idx", type=int, action="append")
    parser.add_argument("--max-concurrency", type=int, default=1)
    args = parser.parse_args()
    result = run_pair(
        args.problems,
        args.output_root,
        only_idx=args.only_idx,
        max_concurrency=args.max_concurrency,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["baseline_returncode"] == 0 and result["routed_returncode"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
