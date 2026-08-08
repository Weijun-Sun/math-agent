"""Evaluate olympiad Skill adaptation without claiming model answer accuracy."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.agent_algorithms.openai_math.prompts import PROOF_VERIFIER_PROMPT
from math_agent.agent_algorithms.openai_math.proof.formatter import compile_verified_proof
from math_agent.knowledge.skills.registry import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy.competition_categories import classify_competition_category
from math_agent.knowledge.taxonomy.router_taxonomy import classify_subfield, classify_subject
from math_agent.mathmcp.protocol import MODEL_ACTION_SCHEMA


DATASET = ROOT / "data" / "eval_datasets" / "imo_2025_skill_regression.jsonl"
MULTILINGUAL_DATASET = ROOT / "data" / "eval_datasets" / "olympiad_multilingual_route_regression.jsonl"
SOURCE_MANIFEST = ROOT / "data" / "eval_datasets" / "olympiad_source_adaptation_manifest.jsonl"
REPORT_JSON = ROOT / "reports" / "imo_2025_skill_adaptation.json"
REPORT_MD = ROOT / "reports" / "imo_2025_skill_adaptation.md"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _route(row: dict[str, Any]) -> dict[str, str]:
    problem = str(row["problem"])
    subject = classify_subject(problem)
    subfield = classify_subfield(problem, subject)
    return {
        "subject": subject,
        "subfield": subfield,
        "competition_category": classify_competition_category(problem, subject),
    }


def _expected_route(row: dict[str, Any]) -> dict[str, str]:
    return {
        "subject": str(row["expected_subject"]),
        "subfield": str(row["expected_subfield"]),
        "competition_category": str(row["expected_competition_category"]),
    }


def _route_failures(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for row in rows:
        actual = _route(row)
        expected = _expected_route(row)
        if actual != expected:
            failures.append(
                {
                    "id": str(row.get("idx") or row.get("id")),
                    "language": str(row.get("language") or "zh"),
                    "expected": expected,
                    "actual": actual,
                }
            )
    return failures


def _proof_contract() -> dict[str, Any]:
    conclusion_schema = MODEL_ACTION_SCHEMA.get("conclusions", [])
    schema_ok = bool(conclusion_schema) and conclusion_schema[0].get("conclusion_id") == "lemma_1 | final"
    levels = ("complete", "almost", "partial", "incorrect")
    prompt_ok = all(token in PROOF_VERIFIER_PROMPT for token in ("lemma_verdicts", "completeness_level", *levels))
    lemma_only = compile_verified_proof(
        [
            {
                "part_id": 1,
                "conclusion_id": "lemma_1",
                "statement": "A",
                "proof": "A is proved.",
                "depends_on": [],
                "status": "verified",
            }
        ]
    )
    complete = compile_verified_proof(
        [
            {
                "part_id": 1,
                "conclusion_id": "lemma_1",
                "statement": "A",
                "proof": "A is proved.",
                "depends_on": [],
                "status": "verified",
            },
            {
                "part_id": 2,
                "conclusion_id": "final",
                "statement": "T",
                "proof": "A implies T.",
                "depends_on": ["lemma_1"],
                "status": "verified",
            },
        ]
    )
    final_gate_ok = (
        lemma_only.get("answer") == "UNKNOWN"
        and lemma_only.get("answer_valid") is False
        and complete.get("answer_valid") is True
        and complete.get("dependency_order") == ["lemma_1", "final"]
    )
    return {
        "schema_has_conclusion_id": schema_ok,
        "per_lemma_verdict_prompt": prompt_ok,
        "completeness_levels": list(levels),
        "requires_backward_dependencies": True,
        "requires_final_closure": True,
        "final_closure_gate_executed": final_gate_ok,
        "passed": schema_ok and prompt_ok and final_gate_ok,
    }


def _source_policy() -> dict[str, Any]:
    rows = _load_jsonl(SOURCE_MANIFEST)
    expected_ids = {
        "google-deepmind/superhuman:imobench",
        "Tencent-IMO/IMO-Lemmas",
        "ShadenA/MathNet",
    }
    failures: list[str] = []
    by_id = {str(row.get("source_id")): row for row in rows}
    if set(by_id) != expected_ids:
        failures.append(f"unexpected source ids: {sorted(by_id)}")
    for source_id, row in by_id.items():
        if row.get("runtime_dependency") is not False:
            failures.append(f"{source_id}: runtime_dependency must be false")
        if not row.get("prohibited_use"):
            failures.append(f"{source_id}: prohibited_use must be explicit")
    deepmind = by_id.get("google-deepmind/superhuman:imobench", {})
    accepted = set(deepmind.get("accepted_assets", []))
    if not {"answerbench_v2", "proofbench_v2"}.issubset(accepted):
        failures.append("IMO Bench must pin answerbench_v2 and proofbench_v2")
    if "deprecated answerbench or proofbench" not in deepmind.get("prohibited_use", []):
        failures.append("IMO Bench deprecated assets are not explicitly blocked")
    return {
        "sources": sorted(by_id),
        "runtime_dependency": False,
        "versioned_imo_bench_assets": sorted(accepted),
        "failures": failures,
        "passed": not failures,
    }


def evaluate() -> dict[str, Any]:
    rows = _load_jsonl(DATASET)
    multilingual_rows = _load_jsonl(MULTILINGUAL_DATASET)
    route_failures = _route_failures(rows)
    multilingual_failures = _route_failures(multilingual_rows)
    topic_failures: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    expected_topics = {
        "discrete_combinatorial_counting": "discrete_combinatorial_counting",
        "discrete_number_theory_crypto": "discrete_number_theory_crypto",
        "olympiad_euclidean_geometry": "olympiad-euclidean-geometry",
        "olympiad_game_strategy": "olympiad-game-strategy",
    }

    for row in rows:
        problem = str(row["problem"])
        actual = _route(row)
        cards = resolve_skill_cards(
            actual["subject"],
            actual["subfield"],
            actual["competition_category"],
            problem=problem,
        )
        active_topics = [
            str(topic.get("topic") or "")
            for card in cards
            for topic in card.get("active_topics", [])
            if isinstance(topic, dict)
        ]
        required_topic = expected_topics[str(row["expected_subfield"])]
        if required_topic not in active_topics:
            topic_failures.append(
                {"id": str(row["idx"]), "required": required_topic, "actual": active_topics}
            )
        details.append(
            {
                "id": row["idx"],
                "official_shortlist_id": row["official_shortlist_id"],
                **actual,
                "loaded_skills": [card.get("name") for card in cards],
                "active_topics": active_topics,
            }
        )

    provenance_failures: list[str] = []
    source_titles: dict[str, list[str]] = {}
    required_titles = (
        "FIMO informal proof corpus",
        "IMO-Steps",
        "IMO 2025 official problems and shortlist",
        "Superhuman Reasoning IMO Bench",
        "Tencent IMO-Lemmas",
        "MathNet",
    )
    for skill_name in ("discrete_mathematics", "advanced_mathematics_topics"):
        card = DEFAULT_SKILL_REGISTRY.get(skill_name) or {}
        provenance = card.get("upstream_provenance", {})
        titles = [str(source.get("title") or "") for source in provenance.get("sources", [])]
        source_titles[skill_name] = titles
        if provenance.get("runtime_dependency") is not False:
            provenance_failures.append(f"{skill_name}: runtime_dependency must be false")
        for required in required_titles:
            if required not in titles:
                provenance_failures.append(f"{skill_name}: missing {required}")

    proof_contract = _proof_contract()
    source_policy = _source_policy()
    status = "PASS" if not any(
        (
            route_failures,
            multilingual_failures,
            topic_failures,
            provenance_failures,
            not proof_contract["passed"],
            not source_policy["passed"],
        )
    ) else "FAIL"
    return {
        "status": status,
        "scope": {
            "official_2025_problem_route_probes": len(rows),
            "multilingual_route_probes": len(multilingual_rows),
            "multilingual_languages": sorted({str(row["language"]) for row in multilingual_rows}),
            "shortlist_ids": [row["official_shortlist_id"] for row in rows],
            "evaluation_scope": (
                "routing, runtime topic selection, source/version hygiene, multilingual structural "
                "signals, per-lemma grading, proof final-closure gate"
            ),
        },
        "routing": {
            "correct": len(rows) - len(route_failures),
            "total": len(rows),
            "failures": route_failures,
        },
        "multilingual_routing": {
            "correct": len(multilingual_rows) - len(multilingual_failures),
            "total": len(multilingual_rows),
            "failures": multilingual_failures,
        },
        "runtime_topic_selection": {
            "correct": len(rows) - len(topic_failures),
            "total": len(rows),
            "failures": topic_failures,
        },
        "proof_dependency_contract": proof_contract,
        "source_policy": source_policy,
        "provenance": {
            "runtime_dependency": False,
            "sources": source_titles,
            "failures": provenance_failures,
        },
        "details": details,
        "model_answer_accuracy": {
            "status": "NOT_MEASURED",
            "note": (
                "Requires a fixed live Intern-S run and official judging; route probes do not contain "
                "gold solutions and are not evidence of solve accuracy."
            ),
        },
    }


def render_markdown(report: dict[str, Any]) -> str:
    rows = [
        "| 题号 | Shortlist | subject | subfield | 激活专题 |",
        "|---|---|---|---|---|",
    ]
    for item in report["details"]:
        rows.append(
            f"| {item['id']} | {item['official_shortlist_id']} | {item['subject']} | "
            f"{item['subfield']} | {', '.join(item['active_topics'])} |"
        )
    proof = report["proof_dependency_contract"]
    sources = report["source_policy"]
    return "\n".join(
        [
            "# IMO 级 Skill 适配评测（v6）",
            "",
            f"结论：**{report['status']}**",
            "",
            f"- 2025 六题结构化路由：{report['routing']['correct']}/{report['routing']['total']}",
            f"- 运行时专题选择：{report['runtime_topic_selection']['correct']}/{report['runtime_topic_selection']['total']}",
            f"- 西/法/德/葡多语言路由：{report['multilingual_routing']['correct']}/{report['multilingual_routing']['total']}",
            f"- 逐引理四级核验提示契约：{proof['per_lemma_verdict_prompt']}",
            f"- final 依赖闭包执行门：{proof['final_closure_gate_executed']}",
            f"- 上游来源版本与运行隔离：{sources['passed']}",
            "- 外部语料只用于方法提炼、版本化回归设计和边界策略；不写入金答案，不在答题时联网查解。",
            "",
            *rows,
            "",
            "## v6 增强",
            "",
            "- 将策略引理生成与证明核验解耦，按依赖顺序逐引理判定；已验证引理可复用，只重做失败节点及其后代。",
            "- 使用 complete、almost、partial、incorrect 四级完整度；只有 complete 且 final 依赖闭包全部通过才能输出证明。",
            "- 新增多语言结构信号、题图缺失/OCR 防护，以及检索同源和近重复污染门控。",
            "- IMO Bench 仅接受 v2 资产标识；旧 answerbench/proofbench 被显式禁用。",
            "",
            "## 能力边界",
            "",
            "本报告证明路由、专题注入、来源卫生和证明协议已经接通，不等于 Intern-S 已正确解出这些题。正式正确率仍须在固定模型、固定参数和官方评分器上测量。",
        ]
    ) + "\n"


def main() -> int:
    report = evaluate()
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
