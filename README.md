# Challenge Cup 2026 数学推理智能体

本项目是面向数学竞赛题的在线解题系统。正式评测入口固定为根目录下的 `user_agent.py`，本地调试入口为 `main.py`。主链路围绕题意抽取、skills 路由、上下文装配、步骤规划、循环求解、验证和答案整理展开。

## 官方入口规范

评测平台只要求固定类和固定方法签名。平台初始化方式如下，代码不得修改这一调用格式：

```python
from user_agent import ReasoningAgent

agent = ReasoningAgent(client=official_client)
```

`ReasoningAgent` 构造函数必须保持：

```python
def __init__(self, client, *args, **kwargs):
    pass
```

`client` 由评测平台统一注入。项目代码禁止硬编码 API Key，禁止依赖本地密钥配置文件完成正式评测。模型调用、接口限流、Token 统计和超时管控均应交给平台官方 Client 托管。调用格式参考基线中的 `llm_client.py`，标准形式如下：

```python
response = client.chat(
    messages=[{"role": "user", "content": problem}],
    temperature=0.2,
    max_tokens=4096,
)
```

`solve` 方法必须保持：

```python
def solve(self, problem: str, metadata: dict) -> dict:
    pass
```

入参含义：

| 参数名 | 类型 | 说明 |
| --- | --- | --- |
| `problem` | `str` | 原始数学题目文本 |
| `metadata` | `dict` | 题目元数据，必含 `idx` 字段；正式评测字段以平台 Runner 为准 |

最低合法返回：

```python
{
    "final_response": "此处填写最终答案字符串（不可为空）"
}
```

推荐返回：

```python
{
    "final_response": "72",
    "trace": [
        {"step": "plan", "content": "整体解题思路规划"},
        {"step": "model_call", "content": "模型调用信息摘要"},
        {"step": "finalize", "content": "答案提取与格式化校验过程"}
    ]
}
```

返回约束：

- `final_response` 必须是非空可读字符串。
- `trace` 是数组结构，用于记录推理步骤、校验流程和候选答案等关键信息。
- 返回字典整体必须支持 JSON 序列化。
- `trace` 中禁止写入密钥、令牌、个人隐私和测试集标准答案。
- Agent 内部可维护运行状态，但不能依赖题目执行顺序，也不能假设多题目共用同一进程。
- 禁止读取测试集标准答案、Judger 逻辑，禁止编写破坏性或恶意执行代码。

## 本项目实际返回

正式评测时，平台直接调用 `ReasoningAgent.solve(problem, metadata)`，本项目实际返回一个可 JSON 序列化的字典。成功时结构如下：

```python
{
    "idx": metadata["idx"],
    "status": "success",
    "final_response": "最终可提交答案字符串",
    "trace": [
        {
            "事件编号": "event_00001",
            "步骤": "输入",
            "事件类型": "收到题目",
            "详情": {
                "题目编号": 0,
                "题目": "原始题目文本"
            }
        }
    ],
    "result_summary": {
        "最终答案": "最终可提交答案字符串",
        "来源": "已整理答案"
    }
}
```

字段说明：

| 字段 | 说明 |
| --- | --- |
| `idx` | 题目编号，来自 `metadata["idx"]` |
| `status` | 当前求解状态，成功为 `success`，异常为 `error` |
| `final_response` | 官方必需字段，非空字符串，也是最终提交答案 |
| `trace` | 中文化后的关键流程轨迹，便于人工检查题意抽取、skills 路由、规划、推理、答案整理等节点 |
| `result_summary` | 面向人工审查的小型中文结果摘要，不替代 `final_response` |

异常时也保证返回合法字典，结构如下：

```python
{
    "idx": metadata.get("idx"),
    "status": "error",
    "final_response": "求解失败，未能生成有效答案。",
    "error": {
        "type": "RuntimeError",
        "message": "错误摘要"
    },
    "trace": []
}
```

本地运行器 `main.py` 会再次整理 `ReasoningAgent.solve()` 的返回，并把每题保存为 `output_dir/{idx}.json`。本地结果文件的实际结构如下：

```python
{
    "final_answer": "最终可提交答案字符串",
    "idx": 0,
    "tools": [
        {
            "tool_id": "chatcmpl-tool-xxx",
            "tool_name": "solve_code_agent"
        }
    ],
    "trace": [
        {
            "事件编号": "event_00001",
            "步骤": "输入",
            "事件类型": "收到题目",
            "详情": {
                "题目编号": 0,
                "题目": "原始题目文本"
            }
        }
    ]
}
```

如果单题达到本地超时上限，`main.py` 仍会写出 `{idx}.json`，并额外带上：

```python
{
    "status": "deferred",
    "completion_reason": "ITEM_TIMEOUT"
}
```

注意：正式评测不依赖 `{idx}.json` 文件名结构；正式评测只依赖 `ReasoningAgent.solve()` 的返回字典。本地 `final_answer` 是为了方便提交文件和人工检查，它来自正式返回中的 `final_response`。

## 核心文件

| 文件 | 职责 |
| --- | --- |
| `user_agent.py` | 官方固定入口，定义 `ReasoningAgent`，接收平台注入的 `client`，装配工作流并返回最终结果 |
| `main.py` | 本地批量运行器，读取 JSONL，逐题调用 `ReasoningAgent.solve`，输出 `{idx}.json` 和事件日志 |
| `llm_client.py` | 本地调试用 InternChatClient；正式评测时不应由 `user_agent.py` 重新构造 Client |
| `math_agent/agent_algorithms/workflow.py` | 主工作流图，串联抽取、上下文、规划、推理、验证、答案整理等节点 |
| `math_agent/agent_algorithms/config.py` | 统一配置，包含推理轮数、token、skills 数量和模块开关 |
| `math_agent/agent_algorithms/state.py` | 共享状态结构、trace 渲染、状态合并和预算刷新 |
| `math_agent/agent_algorithms/presentation.py` | 将内部事件转换为面向人的中文 trace |

## 功能模块

| 模块文件 | 功能 |
| --- | --- |
| `agents/extract_agent.py` | 题意抽取。输入原题，输出学科、子领域候选、变量、条件、硬约束、目标和答案类型 |
| `agents/skill_router_agent.py` | Skills 路由。逐层读取轻量元数据，由 LLM 选择相关数学领域和方法 skill |
| `agents/context.py` | 上下文装配。将原题、结构化题意和命中 skills 内容组装给后续节点 |
| `agents/planner_agent.py` | 步骤规划。输出少量自包含、可独立求解的大步骤；当前代码层最多保留 3 步 |
| `agents/reason_agent.py` | 循环求解。逐步调用推理 LLM，必要时调用 `solve_code_agent` |
| `agents/code_agent.py` | 代码计算助手。只处理适合程序计算的局部数学任务，并在沙箱中运行 |
| `agents/verify_agent.py` | 单步验证和整体验证。当前单步验证为临时自动通过，便于测试主循环 |
| `agents/finalizer_agent.py` | 答案整理。用 `[answer]... [answer]` 方式提取最终可提交答案 |
| `agents/recover.py` | 恢复逻辑。当前默认关闭，后续作为扩展层维护 |

## 主流程

```text
problem
  -> extract_agent
  -> skill_router_agent + context
  -> planner_agent
  -> reason_agent
  -> verify_agent
  -> finalizer_agent
  -> final_response
```

当前重点策略：

- skills 路由只先暴露 `name` 和 `description`，命中后才加载完整 `SKILL.md`。
- 路由结果默认保留 2 个最终 skills。
- 规划器默认生成紧凑步骤，代码层最多保留 3 个大步骤。
- 每个求解步骤最多 2 轮主推理循环。
- 中间推理使用思考模式，答案整理使用快速模式。
- 最终输出不能是 `UNKNOWN`，无格式化答案时使用已有中间产物兜底。

## 模块开关

为方便逐模块排查，当前支持以下开关。默认配置均按主链路开启，除 `recover` 默认关闭。

| 模块名 | 环境变量关闭方式 | 说明 |
| --- | --- | --- |
| `problem_extraction` | `DISABLE_PROBLEM_EXTRACTION=1` | 关闭 LLM 题意抽取，使用保守启发式抽取 |
| `skill_context` | `DISABLE_SKILL_CONTEXT=1` | 关闭 skills 上下文加载 |
| `skill_routing` | `DISABLE_SKILL_ROUTING=1` | 关闭 LLM skills 路由 |
| `planning` | `DISABLE_PLANNING=1` | 关闭规划 LLM，直接把整题装配成单步任务 |
| `reasoning` | `DISABLE_REASONING=1` | 关闭主推理 |
| `code_tool` | `DISABLE_CODE_TOOL=1` | 不向主推理 LLM 暴露代码工具 |
| `step_verification` | `DISABLE_STEP_VERIFICATION=1` | 关闭单步验证约束 |
| `final_verification` | `DISABLE_FINAL_VERIFICATION=1` | 关闭整体验证约束 |
| `answer_formatter` | `DISABLE_ANSWER_FORMATTER=1` | 关闭答案整理 LLM |
| `recover` | `ENABLE_RECOVER=1` | 开启恢复模块 |

也可通过 `metadata` 传入 `enable_planning=False`、`enable_code_tool=False` 等字段控制同名模块。

## 本地运行

单题测试：

```powershell
cd E:\tiaozhanbei\Challenge-Cup-2026

$env:LOCAL_MAX_CONCURRENCY="1"
$env:INTERN_MAX_CONCURRENCY="1"

python main.py `
  --input_file data\test\math_kb_8.4.jsonl `
  --output_dir output\single_idx0 `
  --only_idx 0 `
  --item_timeout_seconds 600 `
  --api_timeout_seconds 600
```

关闭规划后测试：

```powershell
$env:DISABLE_PLANNING="1"

python main.py `
  --input_file data\test\math_kb_8.4.jsonl `
  --output_dir output\no_planning_idx0 `
  --only_idx 0 `
  --item_timeout_seconds 600 `
  --api_timeout_seconds 600
```

跑前 10 题：

```powershell
python main.py `
  --input_file data\test\math_kb_8.4.jsonl `
  --output_dir output\front10 `
  --only_idx 0 --only_idx 1 --only_idx 2 --only_idx 3 --only_idx 4 `
  --only_idx 5 --only_idx 6 --only_idx 7 --only_idx 8 --only_idx 9
```

## 输出结构

本地运行每题输出：

```text
output_dir/{idx}.json
output_dir/{idx}.events.jsonl
output_dir/requests.events.jsonl
```

`{idx}.json` 是最终结果文件；`{idx}.events.jsonl` 是调试事件日志。超时题目也会尽量把已完成的高层 trace 写入 `{idx}.json`，避免误判为只运行了第一步。

## 检查命令

```powershell
python -m compileall -q main.py user_agent.py math_agent\agent_algorithms
git status --short
```
