# agents 目录说明

这里放的是 Intern 数学求解流程的节点实现。

当前核心链路：

- `extract_agent.py`：题意抽取
- `context.py`：上下文装配
- `reason_agent.py`：基于原题、Skill、引理库和上一轮输出循环推理
- `verify_agent.py`：推理产物验证、引理候选确认与整题验证
- `finalizer_agent.py`：整理并输出最终答案
- `recover.py`：异常恢复
