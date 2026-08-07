# Challenge Cup 2026 数学推理智能体

本项目是面向数学竞赛题的工具增强推理智能体。当前在线算法为
`OpenAI-Math`，主链由确定性 Harness 管理，LLM 负责提出计划、局部推理和
候选结果，工具负责可执行计算，最终答案由统一答案整理模块输出。

## 参赛接口

比赛平台固定从根目录导入 `ReasoningAgent`：

```python
from user_agent import ReasoningAgent

agent = ReasoningAgent(client=official_client)
result = agent.solve(problem, metadata)
```

入口必须保持以下契约：

```python
def __init__(self, client, *args, **kwargs): ...
def solve(self, problem: str, metadata: dict) -> dict: ...
```

返回值至少包含非空字符串 `final_response`：

```python
{
    "final_response": "最终答案",
    "trace": [],
}
```

平台注入 `client`，代码不硬编码 API Key，也不读取标准答案或 Judger 数据。
`metadata` 只作为题目元信息使用，不能依赖题目执行顺序。所有返回内容必须能被
JSON 序列化，`trace` 中不得写入密钥、令牌或隐私信息。

## 安装

建议使用 Python 3.10 或更高版本：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

本地运行需要在项目根目录创建 `.env`，或直接设置环境变量：

```text
INTERN_API_KEY=your_api_key
INTERN_OPENAI_BASE_URL=https://chat.intern-ai.org.cn/api/v1/
INTERN_MODEL=Intern-S2-Preview-397B
```

`.env` 已被 Git 忽略。比赛平台会注入官方 Client 时，不需要在代码中配置密钥。

## 求解架构

当前主流程是：

```text
Problem
  -> Extract 条件、变量、硬约束和目标
  -> Route 能力路由
  -> Planner 生成候选步骤
  -> Solve Graph 管理当前 Step、Artifact、Fact 和失败记录
  -> Controller 选择动作
  -> Tool Dispatcher 校验并执行工具
  -> Step Artifact
  -> 确定性非空和协议检查
  -> Fact/Working Result
  -> Root Goal Closure
  -> Final Candidate
  -> Answer Formatter
  -> final_response
```

Planner 只负责把题目拆成可执行步骤，不直接决定数学事实。当前版本不使用
Critic LLM 阻断计划，计划只经过确定性结构检查，避免审查器误杀导致
`UNKNOWN`。中间 Step 结果保留原文，不经过有损格式化；只有最终整体答案经过
答案整理 LLM。

证明型 Step 走证明工作流，计算、枚举和数值 Step 走通用工作流。所有 Step 都
携带抽取出的 `conditions` 和 `hard_constraints`。原题的完整文本不作为中间
局部求解器的主要输入，局部求解器只接收当前 Step、相关条件和已准入的前置事实。

## Solve Graph

求解图由 Harness 维护，是运行时的唯一状态来源：

- 已完成的 Step 和可靠 Fact 在局部回滚时保留。
- 工具返回首先形成 Artifact，不能因为工具调用成功就直接成为 Fact。
- 只有当前有效 Artifact 参与当前 Step 的后续处理，旧节点会归档或标记替代。
- 运行错误不会修改数学事实，也不会直接触发数学重规划。
- 失败方法、反例和失败原因写入失败记录，后续重规划从最近可靠前缀继续。
- 连续没有状态进展时停止重复调用，避免死循环。

详细设计见：

- `math_agent/agent_algorithms/openai_math/SOLVE_GRAPH_V1.md`
- `math_agent/agent_algorithms/openai_math/reasoning/TOOL_TRANSACTION_V1.md`
- `math_agent/agent_algorithms/openai_math/error_contract/README.md`

## 工具与代码助手

确定性数学工具优先于通用代码助手。`solve_local_goal` 将一个局部任务交给
Helper LLM；当局部任务需要有限计算时，Helper 在私有上下文中调用
`solve_code_agent`。

代码助手链路为：

```text
Main Controller Tool Call
  -> Code Intent v1
  -> Code LLM 生成 Python
  -> Harness 临时目录执行
  -> stdout 组装 Code Result v1
  -> Helper 消费结果
  -> Candidate Artifact
```

代码助手适合有限枚举、组合计数、子集和状态 DP、图搜索、匹配、网络流、路径、
连通性、欧拉/哈密顿搜索、图着色、生成树、递推、概率计算、矩阵计算、反例搜索、
小规模验证以及大整数和符号数值计算等。上述类别是常见示例，不是能力白名单。
代码助手可以选择合适算法，但不能补造题目条件、数学模型或缺失数据，也不能替代
一般证明。

代码在临时目录中以 `python -I` 执行，并经过 AST 基础安全检查和超时限制。该机制
适合比赛内的受控数学计算，不等同于容器或操作系统级强隔离。

## 本地测试

运行全部离线测试：

```powershell
pytest -q
python -m compileall -q math_agent
git diff --check
```

使用本地批量运行器测试数据集：

```powershell
python main.py `
  --input_file "data\test\math_kb_8.4.jsonl" `
  --output_dir "outputs\math_kb_test" `
  --max_reasoning_rounds 5
```

只测试前五题：

```powershell
python main.py --input_file "data\test\math_kb_8.4.jsonl" `
  --output_dir "outputs\front5" `
  --only_idx 0 --only_idx 1 --only_idx 2 --only_idx 3 --only_idx 4
```

只开放 Helper、Code Agent 和控制工具进行链路实验：

```powershell
python main.py --input_file "data\test\math_kb_8.4.jsonl" `
  --output_dir "outputs\code_helper_test" --code_helper_only `
  --only_idx 0 --only_idx 1 --only_idx 2 --only_idx 3 --only_idx 4
```

每道题的结果和事件日志保存在输出目录中。重点查看：

- `final_response` 是否非空且不是 `UNKNOWN`；
- `action_proposed` 后是否有合法执行或明确的 `action_rejected`；
- `tools_executed` 是否包含完整参数、事务 ID 和 Artifact ID；
- 工具成功后是否产生 Artifact 并进入下一轮上下文；
- `step_completed`、`root_goal_closed` 和 `finalized` 是否按顺序出现。

## 目录说明

```text
user_agent.py                         比赛固定入口
main.py                               本地批量运行器
llm_client.py                         官方 OpenAI 兼容 Client 封装
math_agent/agent_algorithms/openai_math/ 当前在线算法
math_agent/mathmcp/                   工具协议、Dispatcher 和代码助手
math_agent/math_tools/                确定性数学工具
math_agent/schemas/                   公共结构化数据
math_agent/knowledge/                 题型分类和 Skill
tests/                                离线测试
scripts/                              真实 API 和专项实验脚本
data/                                 测试数据
outputs/                              本地运行产物，不提交到仓库
```

正式平台只要求根目录的 `user_agent.py` 和固定 `ReasoningAgent`/`solve` 接口；其余
工程模块可以自由调整，但必须使用相对路径，不得依赖本机绝对路径。
