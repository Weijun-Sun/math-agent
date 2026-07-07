# 实验记录

本文件用于记录每次重要改动和评测结果。每次合并 PR 前，建议补一行，保证实验可复现。

## 记录格式

| 版本 | 日期 | 改动 | 输入集 | 输出目录 | 准确率 | 平均耗时 | 模型调用 | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v9 | 2026-06-13 | FINAL_ANSWER 抽取 + 窄规则 | sample_data/dev.jsonl | sample_outputs_v9 | 3/3 | - | - | 当前已知稳定样例基线 |
| meta-skeleton | 2026-06-13 | meta-agent 骨架、题型路由、consensus 评分 | sample_data/dev.jsonl | 待跑 | 待测 | 待测 | 待测 | 需要配置 INTERN_API_KEY 后完整跑 main.py |
| rules-direct | 2026-06-13 | simple_residue 落地，3 道 sample 均由规则层命中 | sample_data/dev.jsonl | sample_outputs_rules | 3/3 | - | 0 | 使用 dummy key 跑通 main.py，未触发真实 API 调用 |

## 推荐实验组

```text
Full：完整智能体
No Rule：关闭规则求解，只走模型
No Verifier：关闭 verifier，只靠多候选投票
No Consensus：关闭答案一致性评分
Rule Only：只用规则，规则未命中则返回 UNKNOWN
Answer Only：单次模型输出 + 答案抽取
```

## 每次实验要记录

```text
1. git commit hash
2. 使用模型
3. input_file
4. output_dir
5. tools/evaluation/eval_sample.py 输出
6. 每类 subject 正确率
7. 主要错题原因
```

## 常用命令

```bash
.venv310/bin/python -m py_compile user_agent.py tools/evaluation/eval_sample.py llm_client.py main.py agent_core/answer_check.py tools/evaluation/ablation_eval.py

JUPYTER_PLATFORM_DIRS=1 LOCAL_MAX_CONCURRENCY=3 .venv310/bin/python main.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_meta

.venv310/bin/python tools/evaluation/eval_sample.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_meta \
  --show_correct

.venv310/bin/python tools/evaluation/ablation_eval.py \
  --input_file sample_data/dev.jsonl \
  --run stable=sample_outputs_v9 \
  --run meta=sample_outputs_meta

.venv310/bin/python tools/evaluation/build_ledger.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules \
  --ledger_out reports/ledgers/sample_rules.jsonl \
  --markdown_out reports/error_analysis/sample_rules.md
```
