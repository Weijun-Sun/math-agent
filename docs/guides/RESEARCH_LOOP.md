# 研发闭环说明

这个项目面对的是隐藏数学题，所以不能围绕固定例题写死答案。正确做法是建立一条可复现的研发闭环：

```text
外部题库/队友收集题
  -> 候选题池
  -> 人工确认自测集
  -> 跑 main.py 生成 outputs
  -> 生成逐题 ledger
  -> 错题分析
  -> 补规则/改 prompt/改 verifier
  -> 再评测
```

## 1. 数据分层

建议按以下层级组织数据：

```text
data/
  raw/                  原始题库片段，不直接用于评测
  candidates/           候选题，未确认答案或题型
  dev_extra.jsonl       当前人工确认自测集
  frozen/               稳定冻结版自测集
  schemas/              JSONL 字段说明和校验约定

reports/
  ledgers/              每次运行的逐题结果账本
  error_analysis/       错题分析报告
```

当前已经有：

```text
sample_data/dev.jsonl   官方 3 道样例
data/dev_extra.jsonl    第一版 30 道自测题
```

## 2. JSONL 题目格式

每一行是一道题：

```json
{"idx": 100, "problem": "题目文本", "answer": "标准答案", "subject": "复分析", "source": "self"}
```

推荐字段：

```text
idx         唯一题号
problem     题面
answer      标准答案，本地评测使用，正式平台不会给
subject     题型，如 复分析/微积分/线性代数/数论/组合概率/抽象代数
source      来源，如 sample/self/MATH/M3Exam/GSM8K/Math23K
difficulty  可选：easy/medium/hard
tags        可选：["simple_residue", "rational_function"]
notes       可选：人工备注
```

## 3. 逐题 Ledger

每次运行后，用 `tools/evaluation/build_ledger.py` 生成逐题账本。Ledger 的作用是回答：

```text
哪道题错了？
属于什么 subject？
答案抽取错还是模型算错？
规则有没有命中？
trace 里发生了什么？
下一步应该补哪个模块？
```

推荐字段：

```text
idx
subject
status
expected
final_response
extracted
match_type
failure_type
rule_hit
rule_name
route_subject
candidate_count
verifier_enabled
selected_confidence
```

## 4. 错题进入下一轮开发

错题不要只看一眼就过去，要分原因：

```text
route_error       题型判断错
rule_missing      题型对，但没有规则
rule_error        规则命中但算错
model_error       模型推理错
extract_error     模型答案对，但抽取错
verify_error      verifier 选错
format_error      final_response 格式不适合判分
missing_output    输出文件缺失
runtime_error     程序异常
```

然后变成 Issue：

```text
错题 subject=复分析，failure=rule_missing
-> Issue：增加高阶极点留数规则

错题 subject=线性代数，failure=rule_missing
-> Issue：增加 2x2/3x3 行列式规则

错题 failure=extract_error
-> Issue：增强 answer_check / _extract_final_answer
```

## 5. 推荐日常命令

运行样例：

```bash
INTERN_API_KEY=dummy JUPYTER_PLATFORM_DIRS=1 LOCAL_MAX_CONCURRENCY=3 .venv310/bin/python main.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules
```

评测：

```bash
.venv310/bin/python tools/evaluation/eval_sample.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules \
  --show_correct
```

生成 ledger 和错题报告：

```bash
.venv310/bin/python tools/evaluation/build_ledger.py \
  --input_file sample_data/dev.jsonl \
  --output_dir sample_outputs_rules \
  --ledger_out reports/ledgers/sample_rules.jsonl \
  --markdown_out reports/error_analysis/sample_rules.md
```

比较不同实验：

```bash
.venv310/bin/python tools/evaluation/ablation_eval.py \
  --input_file sample_data/dev.jsonl \
  --run stable=sample_outputs_v9 \
  --run rules=sample_outputs_rules
```

## 6. 队长视角

队长每轮只看三件事：

```text
1. by_subject 哪类题最低
2. ledger 里最常见 failure_type 是什么
3. 下一轮 Issue 应该补哪个 rule_solver 或 answer extractor
```

不要试图一次解决所有数学题。每轮只补一个高频短板。
