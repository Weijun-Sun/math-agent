# 本文件说明 OpenAI-Math 答案处理子目录的职责和文件分工。
# answering 目录说明

这里放 `openai_math` 算法内部的答案后处理逻辑，统一管理答案抽取、格式修复、抽取校验和最终编排。

## 职责边界

- `nodes/extract.py` 负责题意抽取：原始题目 -> 结构化题目信息
- `answering/` 负责答案处理：模型输出或验证结论 -> 最终答案

## 文件说明

- `extractor.py`：从模型输出中抽取答案
- `repair.py`：答案格式损坏时的恢复入口
- `validator.py`：检查抽取结果或答案匹配结果
- `compiler.py`：把验证后的结论编排成最终答案
- `__init__.py`：包入口


