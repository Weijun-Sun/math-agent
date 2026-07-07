# 队长执行手册

目标：把题目来源、自测集、评测、错题分析、规则开发串成一个小闭环。

## 你每天只看这 4 件事

```text
1. 当前 sample / self-test 准确率
2. by_subject 哪类题最低
3. ledger 里最常见 failure_type
4. 下一轮要补哪个 rule 或 extractor
```

## 队长当天流程

```text
上午
1. 收队友 GitHub 用户名
2. 分 Issue
3. 确认 main 可运行

中午/下午
4. 查看每个 PR 的验证结果
5. 跑 tools/evaluation/eval_sample.py
6. 跑 tools/evaluation/build_ledger.py

晚上
7. 看错题报告
8. 把失败原因转成新 Issue
9. 更新 EXPERIMENT_LOG.md
```

## 当前仓库里要跑的 3 个命令

### 1. 样例评测

```bash
.venv310/bin/python tools/evaluation/eval_sample.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules \
  --show_correct
```

你要看：

```text
Accuracy: 100.00% (3/3)
By subject:
...
```

### 2. 生成 ledger 和错题报告

```bash
.venv310/bin/python tools/evaluation/build_ledger.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules \
  --ledger_out reports/ledgers/sample_rules.jsonl \
  --markdown_out reports/error_analysis/sample_rules.md \
  --summary_out reports/ledgers/sample_rules_summary.json
```

你要看：

```text
rule_hit
failure_type
route_subject
candidate_count
```

### 3. 比较两个版本

```bash
.venv310/bin/python tools/evaluation/ablation_eval.py \
  --input_file sample_data/dev.jsonl \
  --run stable=sample_outputs_v9 \
  --run rules=sample_outputs_rules
```

你要看：

```text
哪个版本准确率更高
哪类 subject 掉分
```

## 任务分配

```text
你：总控、PR Review、实验决策
队友 A：tools/evaluation/eval_sample.py / agent_core/answer_check.py
队友 B：user_agent.py 的 rule_solver
队友 C：data/dev_extra.jsonl 和错题归因
```

## 新题怎么进闭环

```text
1. 先放到 data/candidates/
2. 确认答案和 subject
3. 进 data/dev_extra.jsonl
4. 跑 main.py
5. 跑 tools/evaluation/eval_sample.py
6. 跑 tools/evaluation/build_ledger.py
7. 根据 failure_type 开 Issue
```

## 什么时候算“跑通了”

```text
1. py_compile 通过
2. sample 3/3
3. ledger 能生成
4. markdown 错题报告能生成
5. reports/ 不进 git
```

## 现在的状态

```text
样例闭环：已跑通
ledger / 错题报告：已跑通
题型规则：已跑通 3/3
研发闭环框架：已搭好
```
