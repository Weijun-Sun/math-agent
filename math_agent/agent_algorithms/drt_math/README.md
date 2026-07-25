# drt_math 目录说明

`drt_math/` 是当前主解题算法目录。它把读题、路由、工具调用、证据提交、验证、修复和最终输出拆成多个层。

## 目录结构

- `nodes/`：LangGraph 节点或同类流程节点。
- `routing/`：题目路由与能力调度。
- `reasoning/`：推理控制、动作解析、候选管理。
- `policies/`：预算、动作、证据、路由等策略。
- `extraction/`：答案抽取、修复、验证。
- `answering/`：答案编排与输出。
- `verification/`：本算法内部的验证规划与管理。

## 核心文件

- `solver.py`：对外统一的求解入口。
- `workflow.py`：流程编排定义。
- `state.py`：本算法状态结构。
- `config.py`：算法配置。
- `constants.py`：常量定义。
- `prompts.py`：提示词文本。
- `__init__.py`：算法包入口。
