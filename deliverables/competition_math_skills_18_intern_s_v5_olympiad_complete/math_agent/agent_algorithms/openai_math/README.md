# 本文件说明 OpenAI-Math 算法目录的职责、结构和核心文件分工。

# openai_math 目录说明

`openai_math/` 是当前主解题算法目录。它把读题、路由、上下文装配、推理、工具调用、答案整理、证据提交、验证、修复和最终输出拆成多个清晰模块。

## 目录结构

- `nodes/`：完整的流程阶段实现；读题、路由、推理、执行、验证和恢复逻辑均由对应节点负责
- `reasoning/`：节点共享的动作解析、对话窗口和进度上下文，不负责隐藏流程循环
- `answering/`：统一整理主循环和接力求解的答案、解析固定标记并编排 `MathConclusion`

## 核心文件

- `solver.py`：算法执行器，负责组装依赖、构建工作流、初始化状态并启动求解
- `bootstrap.py`：启动时装配 LLM 子代理、配置和工具调度器，不承载阶段业务
- `workflows/`：工作流拓扑与选择入口；题意理解后切换普通题或证明题流程
- `state.py`：本算法状态结构
- `config.py`：算法配置
- `constants.py`：常量定义
- `prompts.py`：提示词文本
- `__init__.py`：算法包入口

## 节点职责

- `extract.py`：调用读题模型、校验结构并提供启发式降级
- `route.py`：选择领域、方法、工具、证据类型、验证器和预算
- `context.py`：检索本题规则并生成禁止步骤
- `reason.py`：每次只调用一次模型并生成一个 MathMCP `ActionRequest`
- `execute.py`：执行已校验工具请求并提交 `ToolEvidence`
- `format_answer.py`：把主循环或接力候选整理成统一答案
- `verify.py`：先做确定性结构和证据校验，再核对数学答案
- `recover.py`：根据状态和预算选择修复、重路由、接力或结束
- `fallback_reason.py`：主循环失败后基于已有事实进行一次接力求解
- `finalize.py`：只从 `verified_conclusions` 生成正式结果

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

`format_answer` 调用低温、关闭深度思考的整理模型，要求按 `ANSWER_BEGIN`、`PART_n`、`ANSWER_END` 标记输出。代码只截取标记内容并回写 `MathConclusion`；未经过该节点的候选不能写入 `final_response`。

