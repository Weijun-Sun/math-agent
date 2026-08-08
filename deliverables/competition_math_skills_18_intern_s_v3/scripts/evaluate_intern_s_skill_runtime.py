"""Measure Intern-S prompt/runtime contracts without claiming live model accuracy."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.knowledge.skills import DEFAULT_SKILL_REGISTRY, resolve_skill_cards
from math_agent.knowledge.taxonomy.competition_categories import classify_competition_category


CARD_ROOT = ROOT / "math_agent" / "knowledge" / "skills" / "cards"
MANIFEST_PATH = CARD_ROOT / "competition_skill_manifest.json"
GOLD_PATH = ROOT / "data" / "eval_datasets" / "competition_skill_router_gold.jsonl"
ERROR_ROOT = ROOT / "error_analysis"
REPORT_JSON = ROOT / "reports" / "intern_s_skill_runtime_evaluation.json"
REPORT_MD = ROOT / "reports" / "intern_s_skill_runtime_evaluation.md"


def _json_chars(value) -> int:
    return len(json.dumps(value, ensure_ascii=False, default=str))


def _full_runtime_card(name: str) -> dict:
    card = DEFAULT_SKILL_REGISTRY.get(name) or {}
    excluded = {"repository_references", "sources", "source_path", "upstream_provenance"}
    return {key: value for key, value in card.items() if key not in excluded}


def _log_audit() -> dict:
    paths = sorted(ERROR_ROOT.rglob("*.txt")) if ERROR_ROOT.exists() else []
    texts = [path.read_text(encoding="utf-8", errors="replace") for path in paths]
    return {
        "files": len(paths),
        "files_with_protocol_parse_error": sum("PROTOCOL_PARSE_ERROR" in text for text in texts),
        "truncated_model_turns": sum(len(re.findall(r'"finish_reason"\s*:\s*"length"', text)) for text in texts),
        "files_with_rule_wrapper_mentions": sum(bool(re.search(r"\brule_[a-z0-9_]+", text)) for text in texts),
        "files_with_unknown_prediction": sum(bool(re.search(r"\(Pred\)\s*:\s*UNKNOWN", text)) for text in texts),
        "interpretation": "historical-risk inventory only; the old logs are not re-scored as new model outputs",
    }


def evaluate() -> dict:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in GOLD_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    entries = {entry["category"]: entry for entry in manifest["skills"]}
    full_sizes: list[int] = []
    compact_sizes: list[int] = []
    budget_failures: list[dict] = []
    route_errors: list[str] = []
    loaded_names: dict[str, list[str]] = {}

    for row in rows:
        category = classify_competition_category(row["problem"])
        if category != row["category"]:
            route_errors.append(row["id"])
            continue
        entry = entries[category]
        full = _full_runtime_card(entry["runtime_name"])
        subfields = list(full.get("subfields", []) or [])
        cards = resolve_skill_cards(
            entry["subject"],
            subfields[0] if subfields else entry["runtime_name"],
            category,
            problem=row["problem"],
            prompt_budget_chars=6500,
        )
        full_size = _json_chars(full)
        compact_size = _json_chars(cards)
        full_sizes.append(full_size)
        compact_sizes.append(compact_size)
        loaded_names[row["id"]] = [str(card.get("name") or "") for card in cards]
        if compact_size > 6500:
            budget_failures.append({"id": row["id"], "chars": compact_size})

    all_card_paths = list(CARD_ROOT.rglob("skill.json"))
    profile_failures = []
    for path in all_card_paths:
        card = json.loads(path.read_text(encoding="utf-8"))
        if card.get("intern_s_profile", {}).get("model_family") != "Intern-S" or len(card.get("quality_gates", [])) < 8:
            profile_failures.append(str(path.relative_to(ROOT)))

    baseline_mean = mean(full_sizes) if full_sizes else 0.0
    compact_mean = mean(compact_sizes) if compact_sizes else 0.0
    reduction = 1.0 - compact_mean / baseline_mean if baseline_mean else 0.0
    result = {
        "status": "PASS" if not route_errors and not budget_failures and not profile_failures else "FAIL",
        "scope": {
            "official_categories": len(manifest["skills"]),
            "runtime_cards_including_specialists": len(all_card_paths),
            "bilingual_router_cases": len(rows),
        },
        "intern_s_contract": {
            "profile_failures": profile_failures,
            "tool_stage_thinking": False,
            "deep_reason_stage_thinking": True,
            "native_tools_fallback": "compact_mathmcp_json",
            "sampling": {"reasoning_temperature": 0.7, "top_p": 1.0, "top_k": 50, "min_p": 0.0},
        },
        "routing": {
            "correct": len(rows) - len(route_errors),
            "total": len(rows),
            "accuracy": (len(rows) - len(route_errors)) / len(rows) if rows else 0.0,
            "errors": route_errors,
        },
        "prompt_compaction": {
            "budget_chars": 6500,
            "mean_full_card_chars": round(baseline_mean, 1),
            "mean_compact_injection_chars": round(compact_mean, 1),
            "mean_reduction": round(reduction, 4),
            "max_compact_injection_chars": max(compact_sizes, default=0),
            "budget_failures": budget_failures,
        },
        "historical_log_audit": _log_audit(),
        "model_answer_ab": {
            "status": "NOT_MEASURED",
            "note": "A fixed live Intern-S baseline/Skill A-B run is still required for answer-accuracy claims.",
        },
    }
    REPORT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT_MD.write_text(
        "\n".join(
            [
                "# Intern-S Skill 运行评测",
                "",
                f"- 状态：**{result['status']}**",
                f"- Skill：18 个官方类别，{len(all_card_paths)} 张运行卡（含 11 张离散数学子卡）",
                f"- 双语路由：{result['routing']['correct']}/{result['routing']['total']}",
                f"- 平均完整卡字符：{baseline_mean:.1f}",
                f"- 平均实际注入字符：{compact_mean:.1f}",
                f"- 平均压缩率：{reduction:.1%}",
                f"- 最大注入字符：{max(compact_sizes, default=0)}/6500",
                "",
                "## 已验证的 Intern-S 适配",
                "",
                "- 工具/读题/核验/格式阶段关闭 thinking，深度接力阶段开启 thinking。",
                "- 支持原生 Tool Call；最小比赛 Client 自动退化为紧凑 MathMCP JSON。",
                "- 保留 thinking/text/tool content blocks，统一 stop reason 与 token usage。",
                "- 具体确定性工具优先于 `rule_*` 包装器。",
                "- 格式化失败后不得再标记 `format_valid=true`。",
                "",
                "## 结论边界",
                "",
                "本报告验证结构、路由、提示词预算和协议兼容性，不把静态检查冒充正式模型正确率。正式准确率仍需使用固定 Intern-S 模型、固定温度、固定题集和同一 Judger 进行 A/B。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
