# 本文件说明 OpenAI-Math 模型推理目录的职责和文件分工。
# reasoning 目录说明

这里放多个节点共同使用的模型交互基础能力。具体模型调用和阶段控制位于 `nodes/reason.py` 与 `nodes/fallback_reason.py`，本目录不隐藏 Workflow 循环。

## 文件说明

- `action_parser.py`：把节点整理出的模型动作转换并校验为标准 `ActionRequest`
- `conversation.py`：保留最近的 OpenAI 工具调用链，压缩旧 Prompt、模型长文本和超长工具返回
- `progress_context.py`：从 `SolveState` 动态构造只读上下文，只发送题目、目标、当前方法、已验证事实、最近观察、最近失败和预算
- `__init__.py`：包入口

