# OpenAI-Math V5 错题集

该错题集来自 `outputs/openai_math_V5` 与 `data/problem_test/intern_s1_eval_verified_core.jsonl` 的对照快照。

## 收录口径
- 去重总集：1620 题，其中核心错题范围（证明题、未自动确认/错误、UNKNOWN/缺失）去重后为 1506 题；其余记录保留了工具执行或答案格式化故障，便于排查控制层。
- 证明题专项：106 题，全部收录，无论是否自动确认。
- 未自动确认或错误：1071 题。
- 未输出或 UNKNOWN：433 题。
- 标签计数：{'unresolved_or_wrong': 1071, 'tool_execution_failed': 230, 'unknown_answer': 432, 'api_rate_limited': 432, 'answer_format_failed': 106, 'proof': 106, 'missing_output': 1}。

## 文件说明
- `all_error_book.jsonl`：去重总集，适合程序化处理。
- `all_error_book.csv`：可直接筛选的表格版。
- `proof_questions.jsonl`：证明题专项。
- `unresolved_or_wrong.jsonl`：有输出但未能由保守规则确认的题。
- `unavailable_questions.jsonl`：UNKNOWN 或输出缺失的题，主要用于排查限流和运行稳定性。

每条记录包含原题、标准答案、模型答案、学科、子领域、路由、题型、失败标签、限流标记、工具失败数、Token、调用次数和精简 Trace。

`unresolved_or_wrong` 表示未能被保守自动规则确认，复杂等价公式和长证明不应直接视为数学错误；proof 标签用于证明能力专项复盘。
