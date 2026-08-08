"""Package blind questions separately from the private judge key."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
BLIND_NAME = "hardest_180_questions_only_v1"
JUDGE_NAME = "hardest_180_judge_bundle_v1_PRIVATE"
BLIND_DIR = DELIVERABLES / BLIND_NAME
JUDGE_DIR = DELIVERABLES / JUDGE_NAME
BLIND_ZIP = DELIVERABLES / f"{BLIND_NAME}.zip"
JUDGE_ZIP = DELIVERABLES / f"{JUDGE_NAME}.zip"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def _copy(relative: str, destination: Path, target_name: str | None = None) -> None:
    source = ROOT / relative
    if not source.is_file():
        raise FileNotFoundError(relative)
    target = destination / (target_name or relative)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _manifest(directory: Path) -> None:
    files = sorted(path for path in directory.rglob("*") if path.is_file() and path.name != "FILES.sha256")
    if any(path.suffix.lower() == ".pdf" for path in files):
        raise RuntimeError(f"PDF found in {directory}")
    lines = [f"{_sha256(path)}  {path.relative_to(directory).as_posix()}" for path in files]
    (directory / "FILES.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _zip(directory: Path, path: Path) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(directory.rglob("*")):
            if item.is_file():
                archive.write(item, arcname=(Path(directory.name) / item.relative_to(directory)).as_posix())


def build() -> dict[str, str | int]:
    audit_path = ROOT / "reports" / "hardest_180_testset_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("status") != "PASS" or audit.get("scope", {}).get("questions") != 180:
        raise RuntimeError("Refusing to package an incomplete or failed test set")
    for target in (BLIND_DIR, JUDGE_DIR, BLIND_ZIP, JUDGE_ZIP):
        if target.exists():
            raise FileExistsError(f"Refusing to overwrite {target}")

    BLIND_DIR.mkdir(parents=True)
    JUDGE_DIR.mkdir(parents=True)
    _copy("data/eval_datasets/HARDEST_180_README.md", BLIND_DIR, "README.md")
    _copy("data/eval_datasets/hardest_180_questions_blind.jsonl", BLIND_DIR)
    _manifest(BLIND_DIR)

    _copy("data/eval_datasets/HARDEST_180_README.md", JUDGE_DIR, "README.md")
    for relative in (
        "data/eval_datasets/hardest_180_questions_blind.jsonl",
        "data/eval_datasets/hardest_180_questions_labeled.jsonl",
        "data/eval_datasets/hardest_180_manifest.jsonl",
        "data/eval_datasets/hardest_180_gold.jsonl",
        "data/eval_datasets/hardest_180_parts/applied_questions.jsonl",
        "data/eval_datasets/hardest_180_parts/applied_gold.jsonl",
        "data/eval_datasets/hardest_180_parts/analysis_questions.jsonl",
        "data/eval_datasets/hardest_180_parts/analysis_gold.jsonl",
        "data/eval_datasets/hardest_180_parts/probability_questions.jsonl",
        "data/eval_datasets/hardest_180_parts/probability_gold.jsonl",
        "data/eval_datasets/hardest_180_parts/theory_questions.jsonl",
        "data/eval_datasets/hardest_180_parts/theory_gold.jsonl",
        "reports/hardest_180_testset_audit.json",
        "reports/hardest_180_testset_audit.md",
        "reports/hardest_180_applied_cross_review.md",
        "reports/hardest_180_applied_cross_review_v2.md",
        "reports/hardest_180_analysis_cross_review.md",
        "reports/hardest_180_probability_cross_review.md",
        "reports/hardest_180_theory_cross_review.md",
        "reports/hardest_180_cross_review_resolution.md",
        "scripts/build_hardest_180_testset.py",
        "tests/test_hardest_180_testset.py",
    ):
        _copy(relative, JUDGE_DIR)
    _manifest(JUDGE_DIR)

    _zip(BLIND_DIR, BLIND_ZIP)
    _zip(JUDGE_DIR, JUDGE_ZIP)
    result = {
        "blind_directory": str(BLIND_DIR),
        "blind_zip": str(BLIND_ZIP),
        "blind_zip_sha256": _sha256(BLIND_ZIP),
        "judge_directory": str(JUDGE_DIR),
        "judge_zip": str(JUDGE_ZIP),
        "judge_zip_sha256": _sha256(JUDGE_ZIP),
        "blind_files": sum(1 for path in BLIND_DIR.rglob("*") if path.is_file()),
        "judge_files": sum(1 for path in JUDGE_DIR.rglob("*") if path.is_file()),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    build()
