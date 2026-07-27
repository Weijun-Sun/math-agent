# 本文件说明 OpenAI-Math 答案处理子目录的职责和文件分工。
# answering 目录说明

这里放 `openai_math` 算法内部的最终答案编排逻辑。答案直接来自结构化 Claims，不再从自由文本或额外答案协议中抽取。

## 职责边界

- `nodes/extract.py` 负责题意抽取：原始题目 -> 结构化题目信息
- `answering/` 负责答案处理：结构化 Claims -> 最终答案

## 文件说明

- `compiler.py`：按 `part_id` 编排 Claims，并原样保留数学结论
- `__init__.py`：包入口


