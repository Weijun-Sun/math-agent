# math_agent 目录说明

`math_agent/` 是项目的核心在线解题实现目录。这里放比赛运行时使用的唯一算法、能力卡和必要数据结构。

## 目录职责

- `agent_algorithms/`：在线解题算法实现根目录，直接承载当前唯一算法。
- `agent_algorithms/reasoning/`：模型动作解析、校验与工具证据绑定。
- `agent_algorithms/agents/`：Helper、Code Agent 与模型工具调度。
- `math-agent-capabilities/`：当前数学领域、子领域和方法能力卡。
- `common/`：通用小工具，如异常、序列化、文本处理。
- `agent_algorithms/state.py`：主链状态与轻量数据结构。
- `agent_algorithms/agents/model_response.py`：官方模型响应适配。
