"""Idempotently add Intern-S runtime and national-award QA contracts to 18 Skills."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CARD_ROOT = ROOT / "math_agent" / "knowledge" / "skills" / "cards"
MANIFEST = CARD_ROOT / "competition_skill_manifest.json"

PROOF_FIRST = {
    "measure_integration",
    "differential_geometry",
    "abstract_algebra",
    "functional_analysis",
    "advanced_mathematics_topics",
    "mathematical_analysis",
    "topology",
}
DETERMINISTIC_FIRST = {
    "discrete_mathematics",
    "numerical_analysis",
    "advanced_algebra",
    "operations_research",
    "linear_regression",
}

PROFILE_SECTION = """
## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
""".strip()

REFERENCE_SECTION = """
## Intern-S final gate

Before submission, check theorem hypotheses, boundary or counterexample cases,
an independent recomputation/invariant, and exact answer shape.  If a tool or
formatter fails, preserve verified mathematics but mark the failed stage as
invalid; never report a fabricated computation or a contradictory status.
""".strip()


def _mode(name: str) -> str:
    if name.startswith("discrete_"):
        return "deterministic_first"
    if name in PROOF_FIRST:
        return "proof_first"
    if name in DETERMINISTIC_FIRST:
        return "deterministic_first"
    return "hybrid"


def _profile(name: str) -> dict:
    mode = _mode(name)
    first = {
        "proof_first": "theorem_conditions_then_deep_reason",
        "deterministic_first": "direct_registered_tool_then_proof",
        "hybrid": "structure_then_tool_or_deep_reason",
    }[mode]
    return {
        "model_family": "Intern-S",
        "mode": mode,
        "prompt_profile": "single_active_topic_v1",
        "prompt_budget_chars": 6500,
        "max_active_topics": 1,
        "stage_order": [first, "independent_verification", "answer_only_format"],
        "tool_protocol": "native_tool_call_or_compact_mathmcp_json",
        "thinking_policy": {
            "extract_tool_verify_format": False,
            "unsupported_proof_or_synthesis": True,
        },
        "sampling": {
            "tool_temperature": 0.2,
            "reasoning_temperature": 0.7,
            "top_p": 1.0,
            "top_k": 50,
            "min_p": 0.0,
        },
        "recovery": "retain_verified_facts_and_retry_only_current_goal",
    }


QUALITY_GATES = [
    "routing: exactly one official competition category and one active topic",
    "theorem: every invoked theorem has its hypotheses checked in this problem",
    "boundary: parameters, endpoints, degenerate cases, units, and domains are explicit",
    "adversarial: search a small case, limiting case, or counterexample before accepting",
    "independent: recompute with a second method, invariant, substitution, or deterministic tool",
    "construction: verify every requested property rather than only presenting the object",
    "proof: cover necessity and sufficiency when the statement is biconditional",
    "output: final answer is directly gradable and contains no UNKNOWN placeholder",
]


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    manifest["schema_version"] = "1.1"
    manifest["runtime_profile"] = "intern_s_compact_v1"
    for entry in manifest["skills"]:
        folder = CARD_ROOT / entry["folder"]
        card_path = folder / "skill.json"
        card = json.loads(card_path.read_text(encoding="utf-8"))
        card["version"] = "1.1.0"
        card["intern_s_profile"] = _profile(card["name"])
        card["quality_gates"] = QUALITY_GATES
        card_path.write_text(
            json.dumps(card, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

        skill_path = folder / "SKILL.md"
        skill_text = skill_path.read_text(encoding="utf-8").rstrip()
        skill_text = skill_text.replace("版本：`1.0.0`", "版本：`1.1.0`")
        skill_text = skill_text.replace("版本：1.0.0", "版本：1.1.0")
        if "## Intern-S 竞赛运行契约" not in skill_text:
            skill_text = skill_text + "\n\n" + PROFILE_SECTION
        skill_path.write_text(skill_text + "\n", encoding="utf-8")

        verification_path = folder / "references" / "verification-and-output.md"
        if verification_path.exists():
            verification_text = verification_path.read_text(encoding="utf-8").rstrip()
            if "## Intern-S final gate" not in verification_text:
                verification_path.write_text(
                    verification_text + "\n\n" + REFERENCE_SECTION + "\n",
                    encoding="utf-8",
                )

    # Discrete mathematics has eleven independently routed specialist cards.
    # They use the same runtime contract even though they are not top-level
    # entries in the official 18-category manifest.
    for card_path in CARD_ROOT.rglob("skill.json"):
        card = json.loads(card_path.read_text(encoding="utf-8"))
        if "intern_s_profile" in card and "quality_gates" in card:
            continue
        card["version"] = "1.1.0"
        card["intern_s_profile"] = _profile(str(card.get("name") or ""))
        card["quality_gates"] = QUALITY_GATES
        card_path.write_text(
            json.dumps(card, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Upgraded {len(manifest['skills'])} Skills for Intern-S.")


if __name__ == "__main__":
    main()
