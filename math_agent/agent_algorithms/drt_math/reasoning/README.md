# 本文件说明 DRT-Math 模型推理目录的职责和文件分工。
# reasoning 目录说明

这里放模型侧推理行为，负责把当前题目状态整理成模型输入，调用 Intern-S，并把模型输出解析成标准动作或候选结论。

## 与 policies 的边界

- `reasoning/`：模型相关行为，包括构造模型输入、调用 LLM、解析模型输出、生成 `ActionRequest`
- `policies/`：代码确定性决策，包括预算控制、证据要求、失败后修复或重路由、是否需要更多候选

## 文件说明

- `reasoner.py`：模型推理入口
- `action_parser.py`：把模型输出解析为标准动作
- `candidate_manager.py`：候选答案池管理
- `protocol_repair.py`：协议格式修复
- `__init__.py`：包入口
