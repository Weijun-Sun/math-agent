"""错题分析归档与案例生成脚本 (按团队最新规范)：
把运行摘要 (Executive Summary) 与 完整调试数据 (Full Debug Trace) 明确分隔。
记录：原题、节点、模型调用、工具结果、答案来源、验证结论、首个失败原因。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from math_agent.verification.answer_check import answers_match


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export structured error analysis and case studies.")
    parser.add_argument("--input_file", required=True, help="Path to input JSONL containing ground truth.")
    parser.add_argument("--output_dir", required=True, help="Directory containing per-problem output JSONs.")
    parser.add_argument("--export_dir", default="error_analysis", help="Base directory to export error analysis txt files.")
    parser.add_argument("--case_report", default="reports/case_study_report.md", help="Path to save Case Study Markdown report.")
    return parser.parse_args()


def load_ground_truth(input_path: Path) -> Dict[str, Dict[str, Any]]:
    gt_map = {}
    with input_path.open("r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            if not line.strip():
                continue
            item = json.loads(line)
            key = str(item.get("idx", idx))
            gt_map[key] = item
    return gt_map


def main() -> None:
    args = parse_args()
    input_path = Path(args.input_file)
    output_dir = Path(args.output_dir)
    export_base = Path(args.export_dir)
    case_report_path = Path(args.case_report)

    gt_map = load_ground_truth(input_path)
    error_count = 0

    case_studies = []

    for key, gt_item in gt_map.items():
        out_file = output_dir / f"{key}.json"
        subject = gt_item.get("subject", "未分类大类")
        gold_answer = str(gt_item.get("answer", "")).strip()

        if not out_file.exists():
            continue

        try:
            with out_file.open("r", encoding="utf-8") as f:
                res_data = json.load(f)

            pred_text = str(res_data.get("final_response", "")).strip()
            match_res = answers_match(pred_text, gold_answer)

            # 只处理错题
            if not match_res.gold_match:
                error_count += 1
                subj_dir = export_base / subject
                subj_dir.mkdir(parents=True, exist_ok=True)

                txt_path = subj_dir / f"-{key}.txt"

                trace = res_data.get("trace", [])
                
                # 提取结构化核心要素
                first_failure_reason = "未知错误"
                answer_source = "未知来源"
                verification_conclusion = "验证未通过"
                tool_results_summary = []
                model_calls_summary = []
                nodes_visited = []

                for step in trace:
                    step_name = step.get("step", "")
                    nodes_visited.append(step_name)
                    content = step.get("content", {})

                    if "model" in content:
                        model_info = content["model"]
                        model_calls_summary.append(
                            f"{step_name}: usage(tokens)={model_info.get('usage', {})}"
                        )

                    if step_name == "execute":
                        results = content.get("results", [])
                        for r in results:
                            tool_results_summary.append(
                                f"工具 [{r.get('tool_name')}] -> 状态: {r.get('status')}, 结果: {r.get('result')}"
                            )

                    if "source" in content:
                        answer_source = str(content.get("source"))

                    if step_name == "verify":
                        passed = content.get("valid", content.get("accepted_count", 0) > 0)
                        verification_conclusion = "通过" if passed else "未通过校验"
                        if not passed and first_failure_reason == "未知错误":
                            issues = content.get("issues", content.get("deterministic_issues", []))
                            if issues:
                                first_failure_reason = issues[0].get("message", "未达验证门槛")
                            else:
                                first_failure_reason = content.get("repair_hint", "未通过验证器标准")

                    if step_name == "mathmcp_action_rejected_0" and first_failure_reason == "未知错误":
                        first_failure_reason = f"Action协议拒绝: {content.get('error', {}).get('message', '')}"

                if first_failure_reason == "未知错误" and match_res.match_type:
                    first_failure_reason = f"答案提取或文本格式差异 (Match Type: {match_res.match_type})"

                # 构造符合最新规范的结构化文本
                summary_block = (
                    f"========================================================\n"
                    f" Part 1: 运行摘要 (Executive Summary)\n"
                    f"========================================================\n"
                    f"错题 ID        : {key}\n"
                    f"所属科目大类  : {subject}\n"
                    f"题目来源      : {gt_item.get('source', '未知')}\n"
                    f"标准答案 (Gold): {gold_answer}\n"
                    f"模型预测 (Pred): {pred_text}\n"
                    f"答案提取来源  : {answer_source}\n"
                    f"验证结论      : {verification_conclusion}\n"
                    f"★ 首个失败原因 : {first_failure_reason}\n"
                    f"流经工作流节点: {' -> '.join(nodes_visited)}\n"
                    f"工具调用结果  : {'; '.join(tool_results_summary) if tool_results_summary else '无工具调用'}\n"
                )

                debug_block = (
                    f"\n========================================================\n"
                    f" Part 2: 完整调试数据 (Full Debug Trace)\n"
                    f"========================================================\n"
                    f"【原题完整内容】:\n{gt_item.get('problem', '')}\n\n"
                    f"【Step-by-Step 轨迹明细】:\n"
                )

                for step in trace:
                    debug_block += f"  - [{step.get('step')}]: {json.dumps(step.get('content', {}), ensure_ascii=False)}\n"

                with txt_path.open("w", encoding="utf-8") as tf:
                    tf.write(summary_block + debug_block)

                if len(case_studies) < 10:
                    case_studies.append({
                        "idx": key,
                        "subject": subject,
                        "problem": gt_item.get('problem', ''),
                        "gold": gold_answer,
                        "pred": pred_text,
                        "first_failure": first_failure_reason,
                        "nodes": ' -> '.join(nodes_visited),
                        "answer_source": answer_source,
                        "tool_results": '; '.join(tool_results_summary) if tool_results_summary else '无工具调用'
                    })

        except Exception as e:
            print(f"解析错题 {key} 出错: {e}")

    # 生成 Markdown 案例分析报告
    case_report_path.parent.mkdir(parents=True, exist_ok=True)
    with case_report_path.open("w", encoding="utf-8") as rf:
        rf.write(f"# 智能体数学解题典型案例与错因归因分析报告\n\n")
        rf.write(f"> 本报告自动抽样 {len(case_studies)} 组代表性错题案例，按“运行摘要”与“调试数据”双层架构进行归因分析。\n\n")

        for idx, cs in enumerate(case_studies, start=1):
            rf.write(f"## 案例 {idx}: [{cs['idx']}] - 科目: {cs['subject']}\n\n")
            rf.write(f"### 1. 运行摘要 (Executive Summary)\n")
            rf.write(f"- **标准答案 (Gold)**: `{cs['gold']}`\n")
            rf.write(f"- **模型预测 (Pred)**: `{cs['pred']}`\n")
            rf.write(f"- **答案来源**: `{cs['answer_source']}`\n")
            rf.write(f"- **首个失败原因**: <font color='red'>**{cs['first_failure']}**</font>\n")
            rf.write(f"- **节点路径**: `{cs['nodes']}`\n")
            rf.write(f"- **工具调用汇总**: `{cs['tool_results']}`\n\n")
            rf.write(f"### 2. 案例分析与优化建议\n")
            rf.write(f"**原题文本**:\n> {cs['problem']}\n\n")
            rf.write(f"**归因解读**:\n该题目在流经 `{cs['nodes']}` 时，首个引发异常的节点为验证器捕获的 `{cs['first_failure']}`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。\n\n")
            rf.write("---\n\n")

    print(f"\n================ 错题归档与案例分析生成完毕 ================")
    print(f"累计导出错题 TXT: {error_count} 份 (目录: {export_base.resolve()})")
    print(f"案例分析 Markdown 报告: {case_report_path.resolve()}")


if __name__ == "__main__":
    main()
