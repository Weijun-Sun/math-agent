"""Offline paired scoring and process audit; never imported by the solver."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiment.math_heuristic_answer_eval import grade_answer


def read_events(path):
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                # A running writer may not have completed its final line.
                continue
    return rows


def event_data(event):
    wrapped = event.get("content", {})
    if "content" in wrapped and ("node" in wrapped or "stage" in wrapped):
        return {**wrapped.get("content", {}), "lane_id": wrapped.get("lane_id")}
    return wrapped


def ensemble_audit(final, gold):
    ensemble = final.get("ensemble")
    if not ensemble:
        return None
    lanes = [{"lane_id": lane["lane_id"], "answer": lane.get("final_response", ""),
              "elapsed_seconds": lane.get("elapsed_seconds"), "status": lane.get("status"),
              "rounds": lane.get("rounds"),
              **grade_answer(str(gold), str(lane.get("final_response", "")))}
             for lane in ensemble.get("lanes", [])]
    groups = ensemble.get("groups", [])
    # This is the actual fallback rule when review is removed: top vote group,
    # breaking ties by the fixed lane order. No reference selects the group.
    vote_only = groups[0]["answer"] if groups else "UNDETERMINED"
    vote_correct = grade_answer(str(gold), str(vote_only))["correct"]
    final_correct = grade_answer(str(gold), str(final.get("final_response", "")))["correct"]
    return {"decision": ensemble["decision"], "review_used": ensemble["review_used"],
            "review_error": ensemble["review_error"], "groups": groups, "lanes": lanes,
            "any_lane_correct": any(lane["correct"] is True for lane in lanes),
            "lane_one_correct": next((lane["correct"] for lane in lanes if lane["lane_id"] == 1), False),
            "vote_only_answer": vote_only, "vote_only_correct": vote_correct,
            "review_changed_answer": ensemble["review_used"] and str(final.get("final_response")) != str(vote_only),
            "review_rescued": ensemble["review_used"] and not vote_correct and final_correct,
            "review_harmed": ensemble["review_used"] and vote_correct and not final_correct}


def audit_item(directory, idx, gold):
    events = read_events(directory / f"{idx}.events.jsonl")
    final_path = directory / f"{idx}.json"
    final = json.loads(final_path.read_text(encoding="utf-8")) if final_path.exists() else {}
    start = next((e["timestamp"] for e in events if e["event_type"] == "item_started"), None)
    finish = next((e for e in reversed(events) if e["event_type"] == "item_finished"), {})
    requests, responses = {}, {}
    forced = {}
    stats = Counter()
    first_tool = None
    first_sufficient = None
    first_correct_mentioned = None
    for event in events:
        kind, data = event["event_type"], event_data(event)
        round_key = (data.get("lane_id"), data.get("round"))
        if kind == "reasoner_request_started":
            if data.get("tool_choice") not in ("none", "auto", None):
                forced[round_key] = data.get("tool_choice")
                stats["forced_requests"] += 1
        elif kind == "reasoner_request_completed":
            if round_key in forced:
                stats["forced_native_success"] += int(data.get("tool_call_count", 0) > 0)
        elif kind == "request_started":
            requests[data["request_number"]] = data
            stats["requests"] += 1
            label = data.get("request_label", "")
            stats["reasoner_requests" if label.startswith("reasoner_round") else "auxiliary_requests"] += 1
        elif kind == "request_finished":
            response = data.get("response", {})
            responses[data["request_number"]] = data
            stats["completed_requests"] += 1
            usage = response.get("usage", {}) or {}
            for name in ("prompt_tokens", "completion_tokens", "total_tokens"):
                stats[name] += usage.get(name, 0) or 0
            stats["length_responses"] += int(response.get("finish_reason") in {"length", "token_limit"})
        elif kind == "request_failed":
            stats["request_failures"] += 1
        elif kind == "compute_node_call_completed":
            result = data.get("result", {})
            stats["tool_calls"] += 1
            stats["tool_success"] += int(result.get("status") == "success")
            stats["tool_errors"] += int(result.get("status") == "error")
            if result.get("status") == "success" and start is not None and first_tool is None:
                first_tool = event["timestamp"] - start
        elif kind == "coverage_check_completed":
            stats["coverage_reviews"] += 1
            sufficient = data.get("coverage_status") == "sufficient"
            stats["coverage_sufficient"] += int(sufficient)
            if sufficient and first_sufficient is None and start is not None:
                first_sufficient = event["timestamp"] - start
        elif kind == "reason_finished" and start is not None and first_correct_mentioned is None:
            # This timestamp is a candidate mention, not a claim of valid proof.
            import re
            output = str(data.get("output", ""))
            if re.search(r"(?<!\d)" + re.escape(str(gold)) + r"(?!\d)", output):
                first_correct_mentioned = event["timestamp"] - start
    compute_requests = [r for r in requests.values() if r.get("request_label", "").startswith("compute")]
    stats["compute_requests"] = len(compute_requests)
    stats["compute_warmups_256"] = sum(r.get("max_tokens") == 256 for r in compute_requests)
    answer = final.get("final_response", "")
    grade = grade_answer(str(gold), str(answer)) if final else {"correct": None, "status": "running"}
    return {"idx": idx, "completed": bool(final), "answer": answer, "reference": gold,
            **grade, "elapsed_seconds": finish.get("content", {}).get("elapsed_seconds"),
            "rounds": final.get("rounds"), "status": final.get("status"),
            "coverage_status": final.get("latest_coverage_check", {}).get("coverage_status"),
            "first_successful_tool_seconds": first_tool,
            "first_sufficient_seconds": first_sufficient,
            "first_reference_mention_seconds": first_correct_mentioned,
            "ensemble": ensemble_audit(final, gold),
            "metrics": dict(stats)}


def build(directories, references):
    refs = {str(r["idx"]): r["reference_answer"] for r in read_events(references)}
    result = []
    for directory in directories:
        invalid = directory.parent / "INVALID_EXPERIMENT.json"
        if invalid.exists():
            raise ValueError(f"Contaminated experiment cannot support ablation conclusions: {directory}")
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        items = [audit_item(directory, idx, refs[idx]) for idx in manifest["indices"]]
        totals = Counter()
        for item in items:
            totals.update(item["metrics"])
        finished = [x for x in items if x["completed"]]
        times = [x["elapsed_seconds"] for x in finished if x["elapsed_seconds"] is not None]
        result.append({"directory": str(directory), "arm": manifest["arm"],
                       "overrides": manifest["arm_overrides"], "completed": len(finished),
                       "total": len(items), "correct": sum(x["correct"] is True for x in finished),
                       "mean_seconds": round(statistics.mean(times), 2) if times else None,
                       "median_seconds": round(statistics.median(times), 2) if times else None,
                       "over_1200": sum(t > 1200 for t in times),
                       "metrics": dict(totals), "items": items})
        ensembles = [item for item in finished if item.get("ensemble")]
        if ensembles:
            result[-1]["ensemble_ablation"] = {
                "same_pool_lane_one_correct": sum(x["ensemble"]["lane_one_correct"] is True for x in ensembles),
                "same_pool_vote_only_correct": sum(x["ensemble"]["vote_only_correct"] is True for x in ensembles),
                "vote_with_selective_review_correct": sum(x["correct"] is True for x in ensembles),
                "reviews": sum(x["ensemble"]["review_used"] for x in ensembles),
                "review_rescued": sum(x["ensemble"]["review_rescued"] for x in ensembles),
                "review_harmed": sum(x["ensemble"]["review_harmed"] for x in ensembles),
                "any_lane_correct": sum(x["ensemble"]["any_lane_correct"] for x in ensembles),
                "total": len(ensembles),
            }
    return result


def markdown(results):
    lines = ["# AIME 六题离线消融记录", "",
             "参考答案只由本离线报告脚本读取。运行中的实验不计入结论；六题单次结果不能证明统计显著性。",
             "", "| 实验 | 完成 | 正确 | 平均秒 | 截断响应 | 强制调用成功/请求 | 工具成功/调用 | 充分审核/审核 | tokens |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        m = r["metrics"]
        lines.append(f"| {r['arm']} | {r['completed']}/{r['total']} | {r['correct']} | {r['mean_seconds']} | "
                     f"{m.get('length_responses', 0)} | {m.get('forced_native_success', 0)}/{m.get('forced_requests', 0)} | "
                     f"{m.get('tool_success', 0)}/{m.get('tool_calls', 0)} | "
                     f"{m.get('coverage_sufficient', 0)}/{m.get('coverage_reviews', 0)} | {m.get('total_tokens', 0)} |")
    for r in results:
        lines += ["", f"## {r['arm']}", "", f"独立配置：`{json.dumps(r['overrides'], ensure_ascii=False)}`", "",
                  "| 题目 | 提交 | 参考 | 正确 | 秒 | 轮 | 最终审核 | 首次成功计算秒 |",
                  "|---|---|---|---|---:|---:|---|---:|"]
        for x in r["items"]:
            answer = str(x["answer"]).replace("|", "\\|").replace("\n", " ")
            if len(answer) > 90:
                answer = answer[:90] + "…（完整提交见 JSON）"
            tool_time = x["first_successful_tool_seconds"]
            lines.append(f"| {x['idx']} | {answer} | {x['reference']} | {x['correct']} | "
                         f"{x['elapsed_seconds']} | {x['rounds']} | {x['coverage_status']} | "
                         f"{round(tool_time, 1) if tool_time is not None else '-'} |")
        if r.get("ensemble_ablation"):
            a = r["ensemble_ablation"]
            lines += ["", "### 同一四路轨迹的组件消融", "",
                      "固定使用第 1 路与去掉复审的投票结果均复用同一批采样。平票时去掉复审按固定路序选择最高票组；该比较不使用参考答案挑选候选。", "",
                      "| 方法 | 正确/完成 |", "|---|---:|",
                      f"| 固定第 1 路 | {a['same_pool_lane_one_correct']}/{a['total']} |",
                      f"| 四路投票、去掉复审 | {a['same_pool_vote_only_correct']}/{a['total']} |",
                      f"| 四路投票、选择性复审 | {a['vote_with_selective_review_correct']}/{a['total']} |", "",
                      f"复审 {a['reviews']} 题；救回 {a['review_rescued']} 题；改错 {a['review_harmed']} 题。至少一路正确的题目为 {a['any_lane_correct']}/{a['total']}。", "",
                      "| 题目 | 四路提交（按路号） | 票数组 | 处理 | 复审错误 |",
                      "|---|---|---|---|---|"]
            for x in r["items"]:
                e = x.get("ensemble")
                if not e:
                    continue
                answers = "; ".join(f"{lane['lane_id']}: {lane['answer']} ({'✓' if lane['correct'] else '×'})" for lane in e["lanes"])
                votes = "; ".join(f"{g['answer']}: {g['votes']}" for g in e["groups"])
                lines.append(f"| {x['idx']} | {answers} | {votes} | {e['decision']} | {e['review_error']} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directories", nargs="+", required=True, type=Path)
    parser.add_argument("--references", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    results = build(args.directories, args.references)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.with_suffix(".json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.output.with_suffix(".md").write_text(markdown(results), encoding="utf-8")
    for result in results:
        print(json.dumps({k: v for k, v in result.items() if k not in {"items", "metrics"}}, ensure_ascii=False))
