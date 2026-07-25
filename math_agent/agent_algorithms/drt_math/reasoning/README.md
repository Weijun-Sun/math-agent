# reasoning 目录说明

这里处理模型侧的推理控制，把“动作、计划、候选答案、协议修复”分开。

## 文件说明

- `policy_agent.py`：推理策略主入口。
- `action_parser.py`：把模型输出解析为标准动作。
- `candidate_manager.py`：候选答案池管理。
- `protocol_repair.py`：协议格式修复。
- `__init__.py`：包入口。
