# agents 目录说明

这里放的是 Intern 数学求解流程的节点实现。

当前核心链路：

- `extract_agent.py`：题意抽取
- `context.py`：上下文装配
- `planner_agent.py`：步骤规划
- `reason_agent.py`：循环求解；必要时调用 `solve_code_agent`
- `verify_agent.py`：步骤验证与整题验证
- `finalizer_agent.py`：整理并输出最终答案
- `recover.py`：异常恢复
