# schemas 目录说明

这里定义全系统共享的数据结构，供路由、状态、结果、验证统一使用。

## 文件说明

- `model_response_adapter.py`：把 OpenAI SDK 响应规范化为共享模型响应结构。
- `problem.py`：单问数学题的题型、变量、条件、目标、定义域和答案类型。
- `result.py`：最终结果结构。
- `route.py`：路由结果结构。
- `state.py`：求解状态结构。
- `verification.py`：验证结果结构。
- `__init__.py`：包入口。
