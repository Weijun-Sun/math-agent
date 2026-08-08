"""Evaluate olympiad routing and proof-structure integration without claiming answer accuracy."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.knowledge.skills.registry import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy.competition_categories import classify_competition_category
from math_agent.knowledge.taxonomy.router_taxonomy import classify_subfield, classify_subject
from math_agent.mathmcp.protocol import MODEL_ACTION_SCHEMA


DATASET = ROOT / "data" / "eval_datasets" / "imo_2025_skill_regression.jsonl"
REPORT_JSON = ROOT / "reports" / "imo_2025_skill_adaptation.json"
REPORT_MD = ROOT / "reports" / "imo_2025_skill_adaptation.md"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def evaluate() -> dict[str, Any]:
    rows = _load_jsonl(DATASET)
    route_failures: list[dict[str, str]] = []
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
        subject = classify_subject(problem)
        subfield = classify_subfield(problem, subject)
        category = classify_competition_category(problem, subject)
        actual = {
            "subject": subject,
            "subfield": subfield,
            "competition_category": category,
        }
        expected = {
            "subject": str(row["expected_subject"]),
            "subfield": str(row["expected_subfield"]),
            "competition_category": str(row["expected_competition_category"]),
        }
        if actual != expected:
            route_failures.append({"id": str(row["idx"]), "expected": str(expected), "actual": str(actual)})

        cards = resolve_skill_cards(subject, subfield, category, problem=problem)
        active_topics = [
            str(topic.get("topic") or "")
            for card in cards
            for topic in card.get("active_topics", [])
            if isinstance(topic, dict)
        ]
        required_topic = expected_topics[subfield]
        if required_topic not in active_topics:
            topic_failures.append({"id": str(row["idx"]), "required": required_topic, "actual": active_topics})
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
    for skill_name in ("discrete_mathematics", "advanced_mathematics_topics"):
        card = DEFAULT_SKILL_REGISTRY.get(skill_name) or {}
        provenance = card.get("upstream_provenance", {})
        titles = [str(source.get("title") or "") for source in provenance.get("sources", [])]
        source_titles[skill_name] = titles
        if provenance.get("runtime_dependency") is not False:
            provenance_failures.append(f"{skill_name}: runtime_dependency must be false")
        for required in ("FIMO informal proof corpus", "IMO-Steps", "IMO 2025 official problems and shortlist"):
            if required not in titles:
                provenance_failures.append(f"{skill_name}: missing {required}")

    conclusion_schema = MODEL_ACTION_SCHEMA.get("conclusions", [])
    proof_schema_ok = bool(conclusion_schema) and conclusion_schema[0].get("conclusion_id") == "lemma_1 | final"
    status = "PASS" if not route_failures and not topic_failures and not provenance_failures and proof_schema_ok else "FAIL"
    return {
        "status": status,
        "scope": {
            "official_2025_problem_route_probes": len(rows),
            "shortlist_ids": [row["official_shortlist_id"] for row in rows],
            "evaluation_scope": "routing, runtime topic selection, provenance hygiene, proof DAG schema",
        },
        "routing": {
            "correct": len(rows) - len(route_failures),
            "total": len(rows),
            "failures": route_failures,
        },
        "runtime_topic_selection": {
            "correct": len(rows) - len(topic_failures),
            "total": len(rows),
            "failures": topic_failures,
        },
        "proof_dependency_contract": {
            "schema_has_conclusion_id": proof_schema_ok,
            "requires_backward_dependencies": True,
            "requires_final_closure": True,
        },
        "provenance": {
            "runtime_dependency": False,
            "sources": source_titles,
            "failures": provenance_failures,
        },
        "details": details,
        "model_answer_accuracy": {
            "status": "NOT_MEASURED",
            "note": "Requires a fixed live Intern-S run and official judging; these six probes contain no gold solutions.",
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
    return "\n".join(
        [
            "# IMO 级 Skill 适配评测",
            "",
            f"结论：**{report['status']}**",
            "",
            f"- 2025 六题路由：{report['routing']['correct']}/{report['routing']['total']}",
            f"- 运行时专题选择：{report['runtime_topic_selection']['correct']}/{report['runtime_topic_selection']['total']}",
            f"- 证明协议含稳定引理 ID：{report['proof_dependency_contract']['schema_has_conclusion_id']}",
            "- FIMO、IMO-Steps 与 IMO 官方题目仅作为方法提炼和回归来源，不是运行依赖，也未写入金答案。",
            "",
            *rows,
            "",
            "## 能力边界",
            "",
            "本报告证明路由、专题注入、来源卫生与引理依赖协议已接通；不等于六题已经由 Intern-S 正确解出。正式答案正确率只能在比赛模型与官方评分器上测量。",
        ]
    ) + "\n"


def main() -> int:
    report = evaluate()
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
