# Challenge-Cup-2026

面向数学题自动求解的智能体项目。当前比赛主线为 `OpenAI-Math`，通过官方注入的 OpenAI 兼容 Client 完成题意理解、工具增强推理和最终答案输出。

## 1. 比赛接口

平台入口是 `user_agent.py`，外部调用格式保持不变：

```python
from user_agent import ReasoningAgent

agent = ReasoningAgent(client=official_client)
result = agent.solve(problem, metadata)
```

接口约定：

```python
def __init__(self, client, *args, **kwargs): ...
def solve(self, problem: str, metadata: dict) -> dict: ...
```

- `client` 由评测平台注入，项目不硬编码 API Key。
- `problem` 是官方提供的原始题目文本。
- `metadata` 至少包含 `idx`。
- 返回结果包含 `final_response`、`structured_result` 和 `trace`。

`main.py` 只是本地批量运行器，不是算法核心。

## 2. OpenAI-Math 求解流程

```text
原始题目
  -> 题意抽取
  -> 能力路由
  -> 上下文装配
  -> 选择普通题/证明题工作流
  -> LLM 推理与原生 Tool Call
  -> MathMCP 校验并执行数学工具
  -> 返回工具证据
  -> 继续循环或提交答案
  -> 答案整理
  -> 最终输出
```

### 题意抽取

`nodes/extract.py` 使用特殊标记解析模型输出，提取数学大类、子领域候选、变量和数学对象、明确条件、题目目标、定义域及答案类型。

抽取结果用于后续路由和工作流选择。抽取字段缺失时允许重新请求一次，最多两次。

### 能力路由

`nodes/route.py` 根据题意结构选择：

- `subject`
- `subfield`
- `methods`
- `fallback_methods`
- `rules`
- `tools`

路由结果只负责装配本题相关能力，不直接执行数学推理。

### 两套工作流

- `workflows/general.py`：计算题、表达式题、级数、积分、矩阵等普通题。
- `workflows/proof.py`：证明题、构造题和反例题，使用独立的证明推理、证明预检和证明输出流程。

工作流拓扑由 `workflows/__init__.py` 选择，节点业务逻辑放在 `nodes/` 中。

## 3. 推理、工具和接力机制

推理模型优先使用 API 提供的原生 Tool Call。当前已接通的控制工具为：

- `submit_answer`：提交完整最终答案。
- `request_reroute`：请求重新激活更合适的全局工具。
- `handoff_to_fallback`：主动把剩余求解交给接力模型。

控制工具由 Host 拦截，不会误交给数学工具执行。模型不应在普通文本中手写工具调用 JSON。

### 动态工具白名单

全局工具库中的工具只有被本题路由激活后才能调用。如果模型请求的工具存在于全局库但不在当前白名单中，系统可以进行一次重路由；如果全局工具库也不存在，则进入 LLM 接力求解。

### LLM 接力兜底

以下情况会触发接力：

1. 模型主动调用 `handoff_to_fallback`。
2. 请求的工具在全局工具库中不存在。
3. 工具预算耗尽。
4. 重路由后仍没有可用工具。
5. 主循环轮数耗尽且没有可用答案。
6. 模型输出截断、协议解析失败或动作被拒绝，恢复后仍没有答案。

接力模型接收原题、题意结果、路由信息、有效工具结果、失败反馈和压缩后的上下文，只提供 `submit_answer`，不再请求数学工具。接力完成后仍经过统一答案整理。

## 4. 上下文和预算

上下文不是完整 Trace，而是动态装配的当前求解状态，主要保留原始题目、题意结构和当前目标、当前路由、已有工具结果、最近失败反馈及剩余预算。

默认配置：

| 配置 | 默认值 |
| --- | ---: |
| 最大推理轮数 | 5 |
| 单轮最大数学工具调用数 | 5 |
| 最大重路由次数 | 1 |
| 最大接力调用次数 | 1 |
| 上下文消息数 | 12 |
| 上下文字符数 | 16000 |
| 单轮推理输出上限 | 4096 tokens |
| 验证器 | 默认关闭 |

实际总工具预算由运行时根据最大轮数和单轮工具上限装配。配置定义在 `agent_algorithms/openai_math/config.py`。

## 5. MathMCP 与公共层

`math_agent/mathmcp/` 负责协议和动作执行边界：

- 工具注册、检索和动态白名单
- Action Request 校验
- 参数和预算校验
- 数学工具执行
- `ToolEvidence` 工具证据记录
- `MathConclusion` 数学结论记录
- 统一错误码和事件记录

`math_agent/schemas/` 只存全系统共享、与具体协议无关的数据结构，例如题意、路由、状态、模型响应和最终结果。

`math_agent/math_tools/` 存放 SymPy 封装、数值计算、微积分、级数、傅里叶、矩阵等数学工具。

## 6. 项目结构

```text
Challenge-Cup-2026/
├── user_agent.py                    # 比赛统一入口
├── main.py                          # 本地批量运行器
├── llm_client.py                    # OpenAI 兼容 Client
├── math_agent/
│   ├── agent_algorithms/
│   │   ├── openai_math/             # 当前比赛主算法
│   │   │   ├── solver.py             # 算法调度和状态初始化
│   │   │   ├── bootstrap.py          # Client、工具和模型装配
│   │   │   ├── workflows/            # 普通题/证明题工作流
│   │   │   ├── nodes/                # 各节点实现
│   │   │   ├── reasoning/            # 上下文和原生控制工具
│   │   │   ├── answering/            # 答案编排
│   │   │   ├── proof/                # 证明题结构和编排
│   │   │   ├── prompts.py            # 算法提示词
│   │   │   └── config.py             # 算法配置
│   │   ├── drt_math/                 # 隔离实验算法
│   │   └── baseline/                 # 隔离旧基线
│   ├── mathmcp/                      # 工具协议和执行边界
│   ├── math_tools/                   # 数学工具实现
│   ├── rule_tools/                   # 确定性规则工具
│   ├── schemas/                      # 公共数据结构
│   ├── knowledge/                    # 分类、Skill 和知识资源
│   ├── problem_understanding/        # 公共题意理解能力
│   └── verification/                 # 验证能力
├── data/                             # 题目和测试数据
├── outputs/                          # 本地运行输出，默认不提交
├── reports/                          # 实验报告和展示材料
└── requirements.txt                  # Python 依赖
```

## 7. 本地运行

准备环境变量：

```text
INTERN_API_KEY=your_api_key
```

`.env` 已加入 Git 忽略规则，不应提交密钥。

运行测试集：

```powershell
python main.py `
  --input_file "data\problem_test\intern_s1_eval_verified_core.jsonl" `
  --output_dir "outputs\openai_math_local" `
  --max_rounds 5
```

本地默认并发数为 2，可通过环境变量覆盖：

```powershell
$env:LOCAL_MAX_CONCURRENCY = "1"
python main.py --input_file "data\problem_test\intern_s1_eval_verified_core.jsonl" --output_dir "outputs\openai_math_single"
```

已有非空结果文件会被跳过，适合中断后继续运行。

## 8. 开发边界

- `user_agent.py` 只负责比赛入口和算法装配。
- `main.py` 只负责本地读取、并发、落盘和断点跳过。
- `workflows/` 只负责节点顺序和条件分支。
- `nodes/` 负责独立节点业务逻辑。
- `schemas/` 不放具体算法协议和工具执行逻辑。
- `mathmcp/` 不承担具体工作流编排。
- `drt_math` 当前与 `openai_math` 隔离，修改 OpenAI-Math 时不应依赖或改动它。

新增模块时，优先遵循“公共能力下沉、算法逻辑内聚”的原则：多个算法都会复用的能力放公共层，只服务 OpenAI-Math 的流程、提示词和节点逻辑放在 `openai_math/` 内。
