"""Create a clean local handoff archive for the 18-category Skill pack."""

from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DELIVERY_NAME = "competition_math_skills_18_intern_s_v6_decoupled_proof_complete_final"
DESTINATION = REPO_ROOT / "deliverables" / DELIVERY_NAME
ZIP_PATH = REPO_ROOT / "deliverables" / f"{DELIVERY_NAME}.zip"


FILES = (
    "pytest.ini",
    "main.py",
    "llm_client.py",
    "math_agent/knowledge/taxonomy/__init__.py",
    "math_agent/knowledge/taxonomy/competition_categories.py",
    "math_agent/knowledge/taxonomy/router_taxonomy.py",
    "math_agent/mathmcp/skill_registry.py",
    "math_agent/mathmcp/protocol.py",
    "math_agent/mathmcp/tool_dispatcher.py",
    "math_agent/mathmcp/helper_llm.py",
    "math_agent/modeling/__init__.py",
    "math_agent/modeling/intern_s.py",
    "math_agent/schemas/model_response_adapter.py",
    "math_agent/agent_algorithms/openai_math/bootstrap.py",
    "math_agent/agent_algorithms/openai_math/config.py",
    "math_agent/agent_algorithms/openai_math/nodes/context.py",
    "math_agent/agent_algorithms/openai_math/nodes/execute.py",
    "math_agent/agent_algorithms/openai_math/nodes/extract.py",
    "math_agent/agent_algorithms/openai_math/nodes/fallback_reason.py",
    "math_agent/agent_algorithms/openai_math/nodes/finalize.py",
    "math_agent/agent_algorithms/openai_math/nodes/format_answer.py",
    "math_agent/agent_algorithms/openai_math/nodes/proof_reason.py",
    "math_agent/agent_algorithms/openai_math/nodes/proof_fallback.py",
    "math_agent/agent_algorithms/openai_math/nodes/proof_precheck.py",
    "math_agent/agent_algorithms/openai_math/nodes/proof_verify.py",
    "math_agent/agent_algorithms/openai_math/prompts.py",
    "math_agent/agent_algorithms/openai_math/proof/formatter.py",
    "math_agent/agent_algorithms/openai_math/proof/models.py",
    "math_agent/agent_algorithms/openai_math/nodes/reason.py",
    "math_agent/agent_algorithms/openai_math/nodes/route.py",
    "math_agent/agent_algorithms/openai_math/reasoning/conversation.py",
    "math_agent/agent_algorithms/openai_math/reasoning/progress_context.py",
    "math_agent/agent_algorithms/openai_math/state.py",
    "math_agent/schemas/route.py",
    "math_agent/math_tools/discrete_tools.py",
    "math_agent/rule_tools/rule_solvers.py",
    "math_agent/verification/discrete.py",
    "data/eval_datasets/competition_skill_router_gold.jsonl",
    "data/eval_datasets/discrete_mathematics_course_coverage.jsonl",
    "data/eval_datasets/discrete_mathematics_adjacent_negatives.jsonl",
    "data/eval_datasets/discrete_mathematics_ab_manifest.jsonl",
    "data/eval_datasets/discrete_mathematics_ab_predictions.schema.json",
    "data/eval_datasets/stochastic_processes_skill_regression.jsonl",
    "data/eval_datasets/imo_2025_skill_regression.jsonl",
    "data/eval_datasets/olympiad_multilingual_route_regression.jsonl",
    "data/eval_datasets/olympiad_source_adaptation_manifest.jsonl",
    "data/problem_test/intern_s1_eval_verified_core.jsonl",
    "tests/test_competition_skill_pack.py",
    "tests/test_discrete_mathematics_skill.py",
    "tests/test_stochastic_process_skill.py",
    "tests/test_intern_s_compatibility.py",
    "tests/test_olympiad_skill_adaptation.py",
    "scripts/build_competition_skill_pack.py",
    "scripts/build_discrete_skill_datasets.py",
    "scripts/evaluate_competition_skill_pack.py",
    "scripts/evaluate_discrete_skill.py",
    "scripts/evaluate_intern_s_skill_runtime.py",
    "scripts/evaluate_olympiad_skill_adaptation.py",
    "scripts/upgrade_skills_for_intern_s.py",
    "reports/competition_skill_pack_evaluation.md",
    "reports/competition_skill_pack_evaluation.json",
    "reports/discrete_mathematics_skill_evaluation.md",
    "reports/discrete_mathematics_skill_evaluation.json",
    "reports/intern_s_skill_runtime_evaluation.md",
    "reports/intern_s_skill_runtime_evaluation.json",
    "reports/imo_2025_skill_adaptation.md",
    "reports/imo_2025_skill_adaptation.json",
)


def _copy_file(relative: str) -> None:
    source = REPO_ROOT / relative
    if not source.is_file():
        raise FileNotFoundError(relative)
    target = DESTINATION / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def build() -> None:
    if DESTINATION.exists() or ZIP_PATH.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing delivery: {DESTINATION} or {ZIP_PATH}"
        )
    DESTINATION.mkdir(parents=True)
    # Ship the complete math-agent runtime so the handoff can execute its own
    # tests in isolation instead of relying on missing modules from a parent repo.
    shutil.copytree(
        REPO_ROOT / "math_agent",
        DESTINATION / "math_agent",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )
    for relative in FILES:
        _copy_file(relative)
    shutil.copy2(
        REPO_ROOT / "math_agent" / "knowledge" / "skills" / "README.md",
        DESTINATION / "README.md",
    )

    payload_files = sorted(
        path
        for path in DESTINATION.rglob("*")
        if path.is_file() and path.name != "FILES.sha256"
    )
    if any(path.suffix.lower() == ".pdf" for path in payload_files):
        raise RuntimeError("PDF file found in delivery")
    checksum_lines = [
        f"{_sha256(path)}  {path.relative_to(DESTINATION).as_posix()}"
        for path in payload_files
    ]
    (DESTINATION / "FILES.sha256").write_text(
        "\n".join(checksum_lines) + "\n", encoding="utf-8"
    )

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DESTINATION.rglob("*")):
            if path.is_file():
                archive.write(
                    path,
                    arcname=(Path(DELIVERY_NAME) / path.relative_to(DESTINATION)).as_posix(),
                )

    print(f"directory={DESTINATION}")
    print(f"zip={ZIP_PATH}")
    print(f"files={len(payload_files) + 1}")
    print(f"zip_sha256={_sha256(ZIP_PATH)}")


if __name__ == "__main__":
    build()
