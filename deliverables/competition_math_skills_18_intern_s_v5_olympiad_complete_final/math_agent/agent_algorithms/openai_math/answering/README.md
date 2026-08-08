# 本文件说明 OpenAI-Math 答案处理子目录的职责和文件分工。
# answering 目录说明

这里放 `openai_math` 算法内部的最终答案整理与编排逻辑。主循环和接力求解产生的候选都会先由答案整理 LLM 添加固定标记，再由代码提取并回写结构化 Math conclusions。

## 职责边界

- `nodes/extract.py` 负责题意抽取：原始题目 -> 结构化题目信息
- `answering/` 负责答案处理：求解候选 -> 标记答案 -> 结构化 Math conclusions -> 最终答案

## 文件说明

- `compiler.py`：按 `part_id` 编排 Math conclusions，并原样保留数学结论
- `final_answer_formatter.py`：构造答案整理请求，解析 ANSWER/PART 标记并回写 Math conclusions
- `__init__.py`：包入口


