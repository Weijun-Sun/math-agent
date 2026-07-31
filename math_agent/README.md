# math_agent 目录说明

`math_agent/` 是项目的核心在线解题实现目录。这里放的是比赛运行时真正会用到的主逻辑、协议、工具、知识库和校验模块。

## 目录职责

- `agent_algorithms/`：在线解题算法入口，当前仅保留 `openai_math`。
- `answering/`：答案抽取、编排、兜底恢复。
- `common/`：通用小工具，如异常、序列化、文本处理。
- `knowledge/`：题型能力、子领域、技能卡片等知识层定义。
- `mathmcp/`：MathMCP 协议、状态、证据、动作、工具执行。
- `math_tools/`：实际数学计算工具库。
- `problem_understanding/`：共享题意结构的规范化、校验与确定性补全能力。
- `rule_tools/`：规则求解器与确定性直解通道。
- `schemas/`：全项目共享的数据结构。
- `verification/`：确定性验证器与本地答案检查。
- `observability/`：已清空的可观测性占位目录，后续可继续移除。
- `registry/`：已清空的旧注册表占位目录，后续可继续移除。

## 当前文件

- `__init__.py`：保留旧名字的兼容别名，方便老测试和过渡代码继续导入新实现。
