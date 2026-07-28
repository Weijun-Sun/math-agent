# 本文件说明 OpenAI-Math 算法目录的职责、结构和核心文件分工。

# openai_math 目录说明

`openai_math/` 是当前主解题算法目录。它把读题、路由、上下文装配、推理、工具调用、答案整理、证据提交、验证、修复和最终输出拆成多个清晰模块。

## 目录结构

- `nodes/`：流程节点实现，由 `workflow.py` 统一编排
- `routing/`：题目路由与能力调度
- `reasoning/`：模型侧推理、动作解析、候选管理
- `policies/`：预算、动作、证据、路由等确定性策略
- `answering/`：统一整理主循环和接力求解的答案、解析固定标记并编排 Claims
- `verification/`：本算法内部的验证规划与管理

## 核心文件

- `solver.py`：算法执行器，负责组装依赖、构建工作流、初始化状态并启动求解
- `bootstrap.py`：环境装配，承载 `ReasoningAgent`、LLM 子代理、状态辅助方法和节点调用的内部能力
- `workflow.py`：流程拓扑定义，只负责节点和边
- `state.py`：本算法状态结构
- `config.py`：算法配置
- `constants.py`：常量定义
- `prompts.py`：提示词文本
- `__init__.py`：算法包入口

## 节点传输契约

每个节点都返回统一的最小结构：

```python
{
    "solve_state": {"...": "更新后的完整求解状态"},
    "trace": [{"step": "阶段名", "content": {"...": "诊断信息"}}],
}
```

只有 `finalize` 额外返回 `final_response` 和 `structured_result`。题意、路由、动作、工具结果、候选答案、验证结果和预算都放在 `solve_state` 中；`trace` 只用于日志，不参与流程决策。

## 答案出口

主循环提交答案和 `fallback_reason` 接力求解使用同一条出口：

```text
reason / fallback_reason
-> format_answer
-> verify
-> recover / finalize
```

`format_answer` 调用低温、关闭深度思考的整理模型，要求按 `ANSWER_BEGIN`、`PART_n`、`ANSWER_END` 标记输出。代码只截取标记内容并回写 Claims；未经过该节点的候选不能写入 `final_response`。

