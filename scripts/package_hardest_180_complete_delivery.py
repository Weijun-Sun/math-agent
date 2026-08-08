"""Create one coordinator-only archive containing the isolated blind and judge zips."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
NAME = "hardest_180_complete_delivery_v1_COORDINATOR_ONLY"
OUTPUT_DIR = DELIVERABLES / NAME
OUTPUT_ZIP = DELIVERABLES / f"{NAME}.zip"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def build() -> dict[str, object]:
    if OUTPUT_DIR.exists() or OUTPUT_ZIP.exists():
        raise FileExistsError("Refusing to overwrite an existing coordinator package")

    blind_zip = DELIVERABLES / "hardest_180_questions_only_v1.zip"
    judge_zip = DELIVERABLES / "hardest_180_judge_bundle_v1_PRIVATE.zip"
    readme = ROOT / "data" / "eval_datasets" / "HARDEST_180_MASTER_README.md"
    for source in (blind_zip, judge_zip, readme):
        if not source.is_file():
            raise FileNotFoundError(source)

    blind_dir = OUTPUT_DIR / "01_给模型_仅盲题"
    judge_dir = OUTPUT_DIR / "02_负责人私有_严禁给模型"
    blind_dir.mkdir(parents=True)
    judge_dir.mkdir(parents=True)
    shutil.copy2(readme, OUTPUT_DIR / "README_请先阅读.md")
    shutil.copy2(blind_zip, blind_dir / blind_zip.name)
    shutil.copy2(judge_zip, judge_dir / judge_zip.name)

    packaged_files = sorted(
        path for path in OUTPUT_DIR.rglob("*")
        if path.is_file() and path.name != "FILES.sha256"
    )
    manifest = [
        f"{sha256(path)}  {path.relative_to(OUTPUT_DIR).as_posix()}"
        for path in packaged_files
    ]
    (OUTPUT_DIR / "FILES.sha256").write_text(
        "\n".join(manifest) + "\n", encoding="utf-8"
    )

    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(OUTPUT_DIR.rglob("*")):
            if path.is_file():
                archive.write(
                    path,
                    arcname=(Path(OUTPUT_DIR.name) / path.relative_to(OUTPUT_DIR)).as_posix(),
                )

    result = {
        "directory": str(OUTPUT_DIR),
        "zip": str(OUTPUT_ZIP),
        "zip_sha256": sha256(OUTPUT_ZIP),
        "files": len(list(path for path in OUTPUT_DIR.rglob("*") if path.is_file())),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == "__main__":
    build()
