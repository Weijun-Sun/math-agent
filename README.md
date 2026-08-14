# Challenge Cup 2026 数学推理智能体

本项目使用 LangGraph 组织长推理链路。当前提交版只启用循环推理、引理总结、引理验证、覆盖检查和答案整理，不包含题意提取、Skill 路由、步骤规划、工具调用或恢复流程。

`math_agent/math-agent-capabilities/` 中的 Skills、索引和注册表作为数学资源保留，当前提交链路不读取这些资源。

## 官方入口

评测平台固定按以下方式初始化：

```python
from user_agent import ReasoningAgent

agent = ReasoningAgent(client=official_client)
```

入口类与方法签名保持为：

```python
class ReasoningAgent:
    def __init__(self, client, *args, **kwargs):
        pass

    def solve(self, problem: str, metadata: dict) -> dict:
        pass
```

`client` 完全由平台注入。正式入口直接调用 `client.chat()`，不重新创建 Client，不读取 API Key，也不依赖本地密钥文件。

`metadata` 必须是字典并包含 `idx`。代码会过滤 `answer`、`solution`、`ground_truth`、`judger` 等本地调试字段，防止标准答案进入模型上下文或 trace。

## 返回格式

成功返回：

```json
{
  "idx": 0,
  "status": "success",
  "final_response": "最终答案",
  "trace": [
    {
      "step": "循环推理",
      "event_type": "reason_round_completed",
      "content": {
        "round": 1,
        "llm_response": "本轮模型返回的推理原文"
      }
    }
  ]
}
```

异常返回仍保证 `final_response` 非空并可 JSON 序列化：

```json
{
  "idx": 0,
  "status": "error",
  "final_response": "求解失败，未能生成有效答案。",
  "error": {
    "type": "RuntimeError",
    "message": "错误信息"
  },
  "trace": []
}
```

## 求解链路

```text
原题
  -> Reasoner：非流式长推理
  -> Summarizer：提取候选引理
  -> Verifier：反例攻击验证
  -> Coverage Checker：判断已验证引理是否覆盖原题
      -> 不充分：携带引理库和历史思考进入下一轮
      -> 充分：进入答案整理
  -> Finalizer：输出 final_response
```

主要约束：

- 最多进行 10 轮推理。
- Reasoner 使用思考模式，单次最多输出 6144 Token。
- 每轮推理返回后，并发执行思考压缩和引理总结；达到模型输出上限时保留截断前的内容。
- 每轮上下文只包含原题、已验证引理库和此前各轮压缩后的思考。
- Summarizer、Verifier、Coverage Checker 和 Finalizer 使用快速模式。
- 没有已验证引理时，最终整理器使用最近一轮推理原文兜底，避免返回空答案或 `UNKNOWN`。

## 核心文件

| 文件 | 职责 |
| --- | --- |
| `user_agent.py` | 官方固定入口，接收平台 Client，创建单题状态并调用工作流 |
| `math_agent/agent_algorithms/workflow.py` | thinking-only LangGraph 拓扑 |
| `math_agent/agent_algorithms/state.py` | LangGraph 状态、事件 trace 和推理预算 |
| `math_agent/agent_algorithms/config.py` | 核心模型调用参数 |
| `agents/thinking/reason_agent.py` | 非流式推理和历史思考压缩 |
| `agents/thinking/summarizer_agent.py` | 从推理原文提取候选引理 |
| `agents/thinking/verify_agent.py` | 使用反例攻击验证候选引理 |
| `agents/thinking/finalizer_agent.py` | 覆盖检查和最终答案整理 |
| `main.py` | 本地 JSONL 批量运行器 |
| `llm_client.py` | 本地调试 Client，正式评测入口不依赖它 |

## 安装与本地运行

```powershell
python -m pip install -r requirements.txt
```

运行单题：

```powershell
$env:INTERN_API_KEY="本地调试密钥"
python main.py `
  --input_file data\test\math_kb_8.4.jsonl `
  --output_dir output\single `
  --only_idx 0
```

并发运行全部题目：

```powershell
$env:LOCAL_MAX_CONCURRENCY="8"
python main.py `
  --input_file data\test\math_kb_8.4.jsonl `
  --output_dir output\full_c8
```

本地 Runner 为每道题写出 `output_dir/{idx}.json` 和 `output_dir/{idx}.events.jsonl`，已存在且有效的结果支持断点跳过。

## 依赖

- `langgraph`：工作流编排
- `openai`：本地 `InternChatClient` SDK 支持
