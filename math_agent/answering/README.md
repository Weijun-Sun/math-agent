# answering 目录说明

这里是全局答案处理层，负责把模型输出变成比赛最终需要的规范答案。

## 文件说明

- `answer_extractor.py`：抽取答案，支持协议块、JSON 和兜底恢复。
- `compiler.py`：把验证后的结论编排成最终答案。
- `fallback_extractor.py`：当结构化抽取失败时的补救入口。
- `normalizer.py`：答案规范化与清洗。
- `__init__.py`：包入口。
