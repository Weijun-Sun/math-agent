## 第3章：规划型Agent的任务分解与推理框架实现

### 3.1 规划型Agent的定义与核心特征

规划型Agent（Planning-Oriented Agent）是一类以大语言模型为认知核心、通过显式规划机制将复杂目标分解为可执行子任务序列的自主智能体。与简单的ReAct式"边想边做"Agent不同，规划型Agent的核心特征在于其**前瞻性**——在采取行动之前，先构建完整或部分的行动计划，并具备动态调整该计划的能力。

根据2025年MIT AI Agent Index的分类框架，规划型Agent的核心能力体现为三个维度：**任务分解**（将高层目标"make money"拆解为子目标）、**长程规划**（跨多步行动的时序依赖决策）和**动态适应性**（随环境变化调整计划）[The 2025 AI Agent Index](https://arxiv.org/html/2602.17753v1)。研究综述进一步指出，现代规划模块"使Agent能够构建达成目标所需的动作序列，通常提前多步预测后果与依赖关系"，其底层算法涵盖经典STRIPS风格规划、层次任务网络（HTN）以及蒙特卡洛树搜索（MCTS）等多种范式[AI Agents: Evolution, Architecture](https://arxiv.org/html/2503.12687v1)。

规划型Agent区别于其他类型Agent的关键在于其**认知架构的分层设计**：规划器（Planner）作为"元认知"组件独立于执行器（Executor），使得系统能在不同抽象层次上运作。正如微软首席营销官Jared Spataro所述，"Agent如同语言模型之上的层级，观察和收集信息，向模型提供输入，共同生成行动计划"[AI Agents: Evolution, Architecture](https://arxiv.org/html/2503.12687v1)。

### 3.2 推理框架的演进：从CoT到LATS

推理框架是规划型Agent的认知基石，其演进路径反映了研究者对"如何让LLM更好地思考"的持续探索。

**Chain-of-Thought（CoT，思维链）** 是这一切的起点。Wei et al.（2022）发现，让模型在给出答案前写出逐步推理过程，可大幅提升复杂推理任务的准确率。CoT分为Standard CoT（Few-Shot，提供示例）和Zero-Shot CoT（仅添加"Let's think step by step"）两种模式[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)。然而，CoT存在根本性局限：无法获取实时信息、事实性错误无法自纠、仅能输出文字而无法执行代码或调用API。

**ReAct（Reasoning + Acting）** 由Yao et al.（2022）提出，将LLM的工作模式从"一次性输出"转变为"思考→行动→观察"的循环。其核心三原语——Thought（推理）、Action（工具调用）、Observation（结果观察）——构成了现代Agent交互的基本范式[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)。ReAct的主要优势在于工具调用能力和执行可追溯性，但每一步都需要一次LLM调用，且LLM仅为一个子问题进行规划，可能产生次优轨迹。

**Tree-of-Thought（ToT）** 由Yao et al.（2023）提出，将单条推理链扩展为树形结构。在每个推理步骤，模型生成多个候选续写，用Value Model评估每条分支的前景，选择最优路径继续搜索。ToT包含四个核心组件：Thought Decomposer（问题分解器）、Thought Generator（候选生成器）、State Evaluator（状态评估器）和Search Algorithm（搜索算法，支持BFS/DFS）[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)。ToT在数学证明、代码规划和创意写作等探索性任务中表现优异，但计算成本比ReAct高5~20倍，不适合对延迟敏感的生产环境。

**Graph-of-Thought（GoT）** 由Besta et al.（2023）提出，将ToT的树形结构进一步扩展为有向无环图（DAG）。在树结构中每个节点只有一个父节点，而图中多个分支可以汇聚——允许将多条推理路径的结果聚合合并后再继续推理[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)。GoT目前主要处于研究阶段，生产落地案例较少。

**LATS（Language Agent Tree Search）** 由Zhou et al.（2024）提出，是推理框架演进的集大成者。LATS将ReAct与蒙特卡洛树搜索（MCTS）结合，在每个Action决策点采样多个候选Action，利用LM驱动的价值函数和自反思机制进行择优探索。其关键创新在于引入外部环境反馈，使搜索过程更加审慎和自适应。在HumanEval编程任务上，LATS配合GPT-4取得了92.7%的pass@1准确率；在WebShop网页导航任务上，LATS配合GPT-3.5取得了75.9的平均分，与基于梯度的微调方法性能相当[LATS论文](https://arxiv.org/abs/2310.04406)。但LATS计算成本极高，更适合离线批量任务场景。

### 3.3 任务规划实现模式

规划型Agent的实现模式经历了从简单到复杂的演化，三种主流模式各有适用场景：

**Plan-Then-Execute（先计划后执行）** 是最基础的规划架构。该模式将Agent工作流分为两个阶段：Planner（规划器）提示LLM生成完整的多步骤计划，Executor（执行器）按顺序逐步执行每个子任务。完成后，Agent再次调用重新规划步骤，决定是输出最终响应还是生成后续计划[LangGraph Plan-and-Execute Agents](https://zhuanlan.zhihu.com/p/717742817)。这种架构的优势在于：大模型不需要在每次工具调用后都进行咨询，减少了LLM调用次数；子任务可以使用更小、特定领域的模型；显式规划步骤改善了任务完成率和输出质量。其局限在于受限于串行工具调用，且不支持变量赋值（基础版本）。

**Hierarchical Planning（层级规划）** 在Plan-Then-Execute基础上引入了组织化结构。根据AI Agents: Evolution, Architecture综述（Naveen Krishnan, 2025）的总结，层级规划被定义为"高层Agent将复杂任务拆解为更小的任务并分配给低层Agent，每个Agent独立运作并向其监督者报告进度"[AI Agents: Evolution, Architecture](https://arxiv.org/html/2503.12687v1)。CrewAI框架是层级规划的代表性实现：通过引入Manager Agent角色，负责任务的拆解、分配、监控和结果汇总，每个Worker Agent只关注自己被分配的子任务[层级任务分解实战测评](https://www.holysheep.ai/articles/zh-crewai-planning-agents-hierarchical-task-decomposi-2026-04-27-0048.html)。这种架构的优势在于任务隔离性（降低上下文复杂度）、可追溯性（完整的执行日志）和成本可控性（合理分配模型资源可节省约70%的Token消耗）。

**Reflexion（反思模式）** 由Shinn et al.（2023）提出，在ReAct基础上引入"从失败中学习"的能力。其闭环结构包含三个阶段：错误检测（Detect，定义何为失败）、反思生成（Reflect，将失败转化为结构化反思，包含错误类型、触发条件、不应采取的行为和下次建议策略）、策略更新（Update，将反思注入下一轮执行的提示词或路由策略）[Reflexion论文解读](https://synthly.cn/articles/paper-reflexion-self-correction-feedback-loop-design)。Reflexion使Agent从"短期纠错"走向"跨轮次改进"，但工程上最大的风险是记忆污染——过度泛化、上下文错配和过期记忆可能压制系统性能。工程实践中建议引入记忆分层（短期/长期）、作用域标签（任务类型、工具、租户）、TTL与衰减、审核与回滚等治理策略[Reflexion论文解读](https://synthly.cn/articles/paper-reflexion-self-correction-feedback-loop-design)。

### 3.4 子目标生成机制与执行计划验证

子目标生成是规划型Agent的核心技术挑战。目前主流实现方式有三种：

**LLM-based分解**：直接利用LLM的语言理解能力将高层目标分解为子步骤。例如，在LangGraph的Plan-and-Execute架构中，规划器被提示"生成完整的多步骤计划以完成大任务"，一次LLM调用即可输出步骤序列[LangGraph Plan-and-Execute Agents](https://zhuanlan.zhihu.com/p/717742817)。在CrewAI层级模式下，Manager Agent自动将总目标拆解为子任务并分配给不同Worker[层级任务分解实战测评](https://www.holysheep.ai/articles/zh-crewai-planning-agents-hierarchical-task-decomposi-2026-04-27-0048.html)。

**依赖关系建模**：更先进的架构支持子任务间的显式依赖关系。LangGraph的LLMCompiler模式将任务格式化为有向无环图（DAG），每个任务包含工具、参数和依赖项列表。任务获取单元在所有依赖项满足后调度任务，合并器根据完整图历史动态重新规划或结束。这种DAG化设计使Agent能以比OpenAI并行工具调用更快的速度工作——论文声称速度提升3.6倍[LangGraph Plan-and-Execute Agents](https://zhuanlan.zhihu.com/p/717742817)。

**执行计划验证**：在LATS框架中，每一步的候选Action通过LM驱动的价值函数进行评估，利用自反思机制判断计划质量。规划型Agent的评估体系强调"轨迹评估"而非仅看最终输出——关注工具调用的顺序和参数是否合理、推理步骤是否存在缺陷、早期错误是否会级联导致后续步骤完全失效[AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/)。

### 3.5 规划中的不确定性处理

规划型Agent在实际运行中面临显著的不确定性，需要多层应对机制：

**回退策略与重试机制**：ReAct循环没有自然终止条件，工程上必须设置最大步骤数（通常10~20步）、最大Token预算和重复检测（连续两步Action相同时中断）[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)。Reflexion模式进一步将重试升级为"跨轮次学习"——每次失败后生成结构化反思记忆，在下轮策略中调整行为。

**Human-in-the-Loop（HITL）**：IBM（2024）指出"AI Agent使用反馈机制，如其他AI Agents和Human-in-the-Loop，以提高响应的准确性"[AI Agents: Evolution, Architecture](https://arxiv.org/html/2503.12687v1)。在AutoGen框架中，UserProxyAgent支持`human_input_mode="TERMINATE"`模式，在关键决策点请求人类输入[AutoGen Planning](https://autogenhub.github.io/autogen/docs/notebooks/agentchat_planning/)。MIT Agent Index研究发现，企业工作流Agent采用两阶段模式：设计阶段人工配置触发器和约束，部署后自主执行（L3-L5自主性）[The 2025 AI Agent Index](https://arxiv.org/html/2602.17753v1)。

**自我监控与元认知**：现代Agent架构中的自监控组件支持不确定性估计、置信度校准和对知识空白的显式推理，"允许Agent检测何时缺乏必要信息、何时对特定结论信心不足、何时需要根据新信息修订早期决策"[AI Agents: Evolution, Architecture](https://arxiv.org/html/2503.12687v1)。

### 3.6 代码层面的实现模式

以下是规划型Agent的核心代码模式（Python伪代码）：

**ReAct循环基础实现**：
```python
# ReAct核心循环（伪代码）
max_steps = 15
steps = 0
while not finished and steps < max_steps:
    response = llm.generate(messages)  # 生成Thought + Action
    thought, action = parse_react_output(response)
    if action.tool == "finish":
        return action.args  # 任务完成
    result = execute_tool(action.tool, action.args)
    messages.append({"role": "tool", "content": f"Observation: {result}"})
    # 重复检测：防止Agent卡住
    if action == previous_action:
        messages.append({"role": "system", "content": "检测到重复动作，请尝试不同方法"})
    steps += 1
```

**Plan-and-Execute架构**（基于LangGraph状态图）：
```python
from langgraph.graph import StateGraph

# 规划器节点：生成完整计划
def planner(state):
    plan = llm.invoke(f"为任务生成步骤计划：{state['task']}")
    return {"plan": plan, "current_step": 0}

# 执行器节点：逐步执行并判断是否重规划
def executor(state):
    step = state["plan"][state["current_step"]]
    result = execute_tool(step)
    if needs_replan(result):
        return {"status": "replan"}
    return {"status": "continue", "current_step": state["current_step"] + 1}

# 构建状态图
graph = StateGraph(AgentState)
graph.add_node("planner", planner)
graph.add_node("executor", executor)
graph.add_conditional_edges("executor", 
    lambda s: "planner" if s["status"] == "replan" else "end")
```

### 3.7 主流框架中的规划实现对比

**LangGraph状态图**：LangGraph通过显式状态图和条件边实现规划流程。其Plan-and-Execute架构将规划器和执行器解耦，支持三种变体：基础Plan-and-Execute（串行执行）、ReWOO（变量赋值实现任务间数据依赖、消除每步LLM调用）和LLMCompiler（DAG化任务调度、并行执行速度提升3.6倍）[LangGraph Plan-and-Execute Agents](https://zhuanlan.zhihu.com/p/717742817)。

**CrewAI任务流**：CrewAI通过`Process.hierarchical`模式和Manager Agent实现层级任务分解。Manager负责任务拆解、分配、监控和结果汇总，Worker Agent各自执行子任务。实际测试表明，通过合理设置子任务粒度，可避免让昂贵模型处理简单任务，节省约70%的Token消耗[层级任务分解实战测评](https://www.holysheep.ai/articles/zh-crewai-planning-agents-hierarchical-task-decomposi-2026-04-27-0048.html)。

**AutoGen对话式规划**：AutoGen采用独特的"规划智能体"（Planner Agent）模式——一个独立的AssistantAgent不直接编写代码，而是为其他Agent提供任务分解建议和方案验证。当主助手Agent遇到复杂任务时，通过`ask_planner`函数向规划智能体咨询，规划智能体返回包含步骤分解、执行建议和结果验证方法的完整方案[AutoGen Planning](https://autogenhub.github.io/autogen/docs/notebooks/agentchat_planning/)。截至2025年10月，AutoGen已并入Microsoft Agent Framework，其规划理念被新一代框架继承[AutoGen架构演进](https://news.qq.com/rain/a/20260307A06H3A00)。

### 3.8 规划性能评估

规划型Agent的性能评估正从单一"任务完成率"向多维度体系演进。2025-2026年的评估研究表明：

**评估框架**：企业级评估已系统化为五个维度——成本（Cost，Token消耗与工具调用成本）、延迟（Latency，P95尾部延迟是用户真实感知指标）、准确率（Accuracy，需结合成本与延迟权衡）、稳定性（Stability，多次运行结果一致性）和安全性（Security，提示注入抵御能力）[AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/)。关键发现是实验室得分与实际生产结果之间存在37%的性能差距，相同准确率下不同Agent配置的成本差异可达50倍。

**METR时间范围指标**：模型评估与威胁研究（METR）组织提出了独特的评估视角——不评估"Agent能否完成任务X"，而是评估"Agent有50%概率成功完成的任务，人类专家通常需要花多长时间"。截至2026年初，前沿模型（包括Claude 3.7 Sonnet）的50%时间范围约为50分钟，且该指标自2019年起大约每7个月翻倍[AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/)。

**规划特异性指标**：组件级评估中包含规划保真度（分步计划是否始终与目标一致）、推理链质量（中间步骤是否合理）、工具选择准确性和步骤效率（工具调用次数与最优次数的对比）[AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/)。

### 关键发现

- **推理框架选型应遵循"简单优先"原则**：先试CoT，不够用再升级到ReAct，需要探索多方案且时间充裕时考虑ToT/LATS。对延迟敏感的生产环境永远优先用最简单够用的框架[从CoT到ReAct到Tree-of-Thought](https://yaoyuanzhou.github.io/topics/notes-react.html)
- **Plan-and-Execute架构相比ReAct的核心优势**：更快（无需每次操作后LLM调用）、更省成本（子任务可用小模型）、更好质量（显式规划强制"思考"全部步骤）[LangGraph Plan-and-Execute Agents](https://zhuanlan.zhihu.com/p/717742817)
- **Reflexion的工程风险不可忽视**：记忆污染（过度泛化、上下文错配、过期记忆）是最大挑战，需引入记忆分层、作用域标签和TTL衰减等治理策略[Reflexion论文解读](https://synthly.cn/articles/paper-reflexion-self-correction-feedback-loop-design)
- **LATS在编程任务上达到SOTA**：HumanEval pass@1 92.7%（GPT-4），但计算成本极高，仅适合离线场景[LATS论文](https://arxiv.org/abs/2310.04406)

### 数据摘要

| 指标 | 数据 | 来源 |
|------|------|------|
| LATS HumanEval pass@1（GPT-4） | 92.7% | [LATS论文](https://arxiv.org/abs/2310.04406) |
| LATS WebShop平均分（GPT-3.5） | 75.9 | [LATS论文](https://arxiv.org/abs/2310.04406) |
| LLMCompiler并行速度提升 | 3.6x | [LangGraph Plan-and-Execute](https://zhuanlan.zhihu.com/p/717742817) |
| 层级任务分解Token节省 | ~70% | [层级任务分解实战测评](https://www.holysheep.ai/articles/zh-crewai-planning-agents-hierarchical-task-decomposi-2026-04-27-0048.html) |
| 前沿模型50%时间范围（METR） | ~50分钟 | [AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/) |
| 实验室vs生产性能差距 | 37% | [AI Agent评估](https://zylos.ai/zh/research/2026-05-13-ai-agent-evaluation-benchmarking/) |
