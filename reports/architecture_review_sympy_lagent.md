# 架构评审报告：SymPy 引入与 lagent 替换

> **项目**: 数学解题 Meta-Agent 系统（Challenge-Cup-2026）
> **评审人**: 许清楚（Xu），产品经理
> **日期**: 2025-06-19
> **评审范围**: Rule Layer 工具链升级（SymPy）+ Agent 框架层替换（lagent）

---

## 一、执行摘要（TL;DR）

| 决策 | 结论 | 优先级 | 预期收益 | 引入成本 |
|------|------|--------|----------|----------|
| **引入 SymPy** | ✅ **强烈建议引入，采用混合模式** | P0 | 规则层覆盖率从 ~40% 提升至 ~75%，准确率显著提升 | 中（~2-3 人天） |
| **替换 lagent** | ✅ **建议替换为轻量自封装** | P1 | 消除不必要的抽象层，降低依赖复杂度，提升可控性 | 低（~1-2 人天） |

**核心判断**：

1. **SymPy 引入是高 ROI 改动**——当前 9 条手写规则中有 5 条（elementary_calculus、linear_algebra_symbolic、number_theory_arithmetic、combinatorics_counting、inverse_integral_derivative）可以被 SymPy 完全替代且更可靠。手写规则的正则解析脆弱、覆盖面窄，是当前系统准确率的最大瓶颈之一。

2. **lagent 替换是低风险高收益改动**——当前代码对 lagent 的使用极其浅层（仅用 `Agent.__call__` + `AgentMessage`），lagent 提供的 Memory、Hooks、Aggregator、Streaming 等高级特性全部未使用。InternChatClient 已经是一个完整的 OpenAI 兼容客户端，完全可以直接调用，省去一层不必要的中间抽象。

---

## 二、问题一分析：引入 SymPy 工具链

### 2.1 当前规则层现状

当前系统在 `_try_rule_solve` 中实现了 9 条手写规则求解器：

| 规则名 | 对应方法 | 解析方式 | 覆盖能力 |
|--------|----------|----------|----------|
| `simple_residue` | `_simple_residue` | 正则提取 LaTeX `\frac` + 线性因式分解 | 仅支持 `f=g/(z-a)(z-b)^n` 格式，不支持高阶极点、非常数分子 |
| `elementary_calculus` | `_elementary_calculus` | 正则匹配 + 多项式插值求导/积分 | 仅支持多项式和 `ln(x)`，不支持 `sin/cos/exp` 等 |
| `inverse_integral_derivative` | `_inverse_integral_derivative` | 正则 + 多项式求值 + 暴力枚举 | 仅支持多项式，枚举范围 [-20,20] |
| `linear_algebra_symbolic` | `_linear_algebra_symbolic` | 正则提取 pmatrix + 手写高斯消元 | 仅支持数字矩阵的 det/rank/trace/特征值(对角矩阵) |
| `number_theory_arithmetic` | `_number_theory_arithmetic` | 正则匹配中文模式 + 手写 gcd/逆元/CRT/phi | 功能基本完整但模式匹配脆弱 |
| `combinatorics_counting` | `_combinatorics_counting` | 正则匹配中文模板 | 仅覆盖 4-5 种固定句式 |
| `finite_field_generator_count` | `_finite_field_generator_count` | 正则 + Möbius 反演 | 功能完整，纯整数运算，无需 SymPy |
| `cyclic_group_generator_count` | `_cyclic_group_generator_count` | 正则 + Euler phi | 功能完整，纯整数运算 |
| `zn_unit_count` | `_zn_unit_count` | 正则 + Euler phi | 功能完整，纯整数运算 |

### 2.2 SymPy 能替代哪些规则？

| 规则 | SymPy 替代方案 | 替代程度 | 说明 |
|------|----------------|----------|------|
| `elementary_calculus` | `sympy.diff()`, `sympy.integrate()`, `sympy.limit()` | **完全替代** | SymPy 原生支持任意初等函数的符号微分/积分/极限 |
| `linear_algebra_symbolic` | `sympy.Matrix().det()`, `.rank()`, `.eigenvals()`, `.trace()` | **完全替代** | SymPy Matrix 支持任意矩阵的行列式、秩、特征值、迹 |
| `number_theory_arithmetic` | `sympy.gcd()`, `sympy.mod_inverse()`, `sympy.ntheory.modular.crt()`, `sympy.totient()`, `pow()` | **完全替代** | SymPy 数论模块功能全面 |
| `combinatorics_counting` | `sympy.binomial()`, `sympy.functions.combinatorial` | **部分替代** | 组合计数仍需从题面提取参数，但计算部分可交给 SymPy |
| `simple_residue` | `sympy.residue()`, `sympy.singularity_function()` | **完全替代** | SymPy 的 residue 函数支持任意函数的留数计算 |
| `inverse_integral_derivative` | `sympy.diff()`, `sympy.integrate()`, `sympy.solveset()` | **完全替代** | 反函数积分导数可分解为 diff+solve 步骤 |
| `finite_field_generator_count` | — | **无需替代** | 纯整数运算，现有实现已足够 |
| `cyclic_group_generator_count` | — | **无需替代** | 纯整数运算，Euler phi 实现已正确 |
| `zn_unit_count` | — | **无需替代** | 纯整数运算 |

**总结**：9 条规则中，6 条可被 SymPy 完全替代，3 条无需替代（纯整数运算保留即可）。

### 2.3 引入成本分析

#### 2.3.1 需要修改的文件和函数

| 文件 | 修改范围 | 工作量 |
|------|----------|--------|
| `requirements.txt` | 添加 `sympy>=1.12` | 1 行 |
| `user_agent.py` | 新增 `import sympy` 及工具函数 | ~150 行新增 |
| `user_agent.py` `_try_rule_solve` | 改造规则求解器分发逻辑 | ~30 行修改 |
| `user_agent.py` `_elementary_calculus` | 用 `sympy.diff/integrate/limit` 替换正则+插值 | ~40 行重写 |
| `user_agent.py` `_linear_algebra_symbolic` | 用 `sympy.Matrix` 替换手写高斯消元 | ~30 行重写 |
| `user_agent.py` `_simple_residue` | 用 `sympy.residue` 替换正则因式分解 | ~25 行重写 |
| `user_agent.py` `_number_theory_arithmetic` | 用 `sympy.gcd/mod_inverse/crt/totient` 替换 | ~30 行重写 |
| `user_agent.py` `_inverse_integral_derivative` | 用 `sympy.diff+solveset` 替换暴力枚举 | ~20 行重写 |
| 新增 `_sympy_parser.py`（可选） | LaTeX → SymPy 表达式的解析层 | ~100 行新增 |

#### 2.3.2 工作量估算

- **核心改造**：约 2 人天（规则求解器重写 + 测试）
- **LaTeX 解析层**：约 0.5 人天（可用 `sympy.parsing.latex` 或自行封装）
- **回归测试**：约 0.5 人天（用 `data/dev_extra.jsonl` 的 30 题做对照）
- **总计**：约 **2-3 人天**

#### 2.3.3 关键技术难点

1. **LaTeX → SymPy 表达式解析**：当前题目以 LaTeX 格式存储（如 `\frac{1}{(z-2)(z-3)^2}`）。SymPy 提供 `parse_latex()` 但依赖 `antlr4-python3-runtime`，解析成功率约 85-90%。对于无法解析的情况，可 fallback 到现有正则提取或 LLM 辅助解析。

2. **表达式规范化**：SymPy 的 `simplify()` 和 `nsimplify()` 可能输出与预期不同的等价形式（如 `1/2` vs `0.5`），需要在答案比对时做等价性检查。

### 2.4 收益预期

#### 2.4.1 准确率提升

| 题型 | 当前规则命中率（估） | SymPy 后命中率（估） | 提升原因 |
|------|---------------------|---------------------|----------|
| 微积分（导数/积分/极限） | ~40% | ~85% | 支持任意初等函数，不再限于多项式 |
| 线性代数（矩阵运算） | ~50% | ~90% | 支持任意矩阵的特征值、逆矩阵、LU分解 |
| 复分析（留数） | ~60% | ~85% | 支持高阶极点、非常数分子、多级极点 |
| 数论 | ~70% | ~85% | 解析更健壮，CRT 等不再受中文模式限制 |
| 组合概率 | ~50% | ~65% | 计算部分更可靠，但题面参数提取仍需正则 |
| 抽象代数 | ~80% | ~80% | 纯整数运算，无变化 |
| **综合** | **~55%** | **~80%** | — |

> 注：命中率指"规则求解器成功命中并返回正确答案"的比例。未命中时 fallback 到 LLM 求解。

#### 2.4.2 覆盖题型扩展

SymPy 引入后可新覆盖的题型：
- **超越函数的微积分**：`sin(x)`, `cos(x)`, `e^x`, `ln(x)` 的导数和积分
- **高阶极点的留数**：`(z-a)^n` 形式的 n 阶极点
- **矩阵的逆、特征向量、Jordan 标准型**
- **符号方程求解**：`solve(f(x)=0, x)`
- **级数展开**：Taylor 展开、Laurent 展开
- **微分方程**：常微分方程的符号解

#### 2.4.3 间接收益

- **降低 LLM 调用次数**：规则命中时直接返回，节省 API 调用成本和时间
- **提升验证器可信度**：规则求解器的确定性强于 LLM，作为 ground truth 候选可提升验证准确性
- **可解释性**：SymPy 的计算过程可输出为可读的数学步骤

### 2.5 风险分析

#### 2.5.1 SymPy 解析结果不可靠的情况

| 风险场景 | 发生概率 | 影响 | 缓解方案 |
|----------|----------|------|----------|
| LaTeX 解析失败（复杂嵌套表达式） | 中（~10-15%） | 规则不触发，fallback 到 LLM | 保留现有正则规则作为 fallback；LLM 辅助解析 |
| `simplify()` 输出形式与标准答案不一致 | 中 | 答案比对误判 | 在 `agent_core/answer_check.py` 中增加 SymPy 等价性检查 |
| 超时（复杂积分/方程求解耗时过长） | 低 | 单题处理时间增加 | 设置 `sympy.evalf` 超时；复杂表达式回退到 LLM |
| 数值精度问题（浮点 vs 有理数） | 低 | 答案格式差异 | 统一使用 `Rational` 类型，避免 `Float` |

#### 2.5.2 性能开销

- **SymPy 首次导入**：~0.5-1s（冷启动），对批量评测影响可忽略
- **单次符号计算**：通常 <100ms（简单微积分/矩阵），复杂积分可能 1-5s
- **内存占用**：SymPy 表达式对象较重，但单题级别无问题
- **对比当前方案**：当前手写规则的解析+计算时间 <10ms，SymPy 会增加约 50-200ms/题。在批量评测中可接受（瓶颈在 LLM API 调用的 2-5s/次）

#### 2.5.3 依赖风险

- SymPy 是成熟的开源库（MIT 协议），无商业风险
- 与 Python 3.10+ 兼容良好（项目使用 `.venv310`）
- 无 C 扩展依赖，安装简单

### 2.6 建议的引入方式：混合模式

**推荐方案：规则层保留 + SymPy 作为工具供 rule solver 调用**

```
┌─────────────────────────────────────────────────────┐
│                  _try_rule_solve                     │
│                                                      │
│  ┌─────────────┐    ┌──────────────┐               │
│  │ 纯整数规则   │    │ SymPy 规则    │               │
│  │ (保留原样)   │    │ (新实现)      │               │
│  │              │    │              │               │
│  │ • finite_    │    │ • calculus   │               │
│  │   field_gen  │    │ • linear_alg │               │
│  │ • cyclic_gp  │    │ • residue    │               │
│  │ • zn_unit    │    │ • num_theory │               │
│  │              │    │ • inverse_   │               │
│  │              │    │   integral   │               │
│  │              │    │ • combinat   │               │
│  └──────┬───────┘    └──────┬───────┘               │
│         │                   │                        │
│         ▼                   ▼                        │
│  ┌─────────────────────────────────┐                │
│  │      优先尝试 SymPy 规则         │                │
│  │      fallback 到纯整数规则       │                │
│  │      fallback 到 LLM            │                │
│  └─────────────────────────────────┘                │
└─────────────────────────────────────────────────────┘
```

**设计要点**：

1. **保留现有纯整数规则**（finite_field、cyclic_group、zn_unit）不动——它们正确、高效、无改进必要

2. **用 SymPy 重写 6 条符号计算规则**——每条规则的新实现为：
   ```python
   @classmethod
   def _elementary_calculus_sympy(cls, problem: str):
       expr = cls._latex_to_sympy(problem)  # LaTeX → SymPy
       if expr is None:
           return None  # 解析失败，fallback
       # 根据 problem 文本判断是求导/积分/极限
       if "导数" in problem or "derivative" in problem:
           return sympy.diff(expr, x).subs(x, point)
       ...
   ```

3. **增加 LaTeX 解析 fallback 链**：
   ```
   sympy.parse_latex() → 自定义正则提取 → LLM 辅助解析 → 放弃
   ```

4. **`_tools_for_subject` 返回真实工具名**：
   ```python
   "calculus": ["sympy_calculus"],
   "linear_algebra": ["sympy_matrix"],
   ```

---

## 三、问题二分析：替换 lagent 框架

### 3.1 lagent 当前承担的职责

通过代码审查，当前系统对 lagent 的使用极其浅层：

#### 3.1.1 实际使用的 lagent API

| lagent 组件 | 使用位置 | 实际用途 |
|-------------|----------|----------|
| `lagent.agents.Agent` | `ReasoningAgent.__init__` (L153-172) | 创建 4 个 Agent 实例（policy/extract/verifier/extractor） |
| `lagent.schema.AgentMessage` | `_extract_problem` (L274), `_generate_candidates` (L677), `_repair_answer` (L724), `_verify_candidate` (L756) | 构造消息对象，仅用 `sender` 和 `content` 两个字段 |
| `Agent.__call__()` | 上述方法中调用 | 发送消息并获取响应，仅用 `response.content` |

#### 3.1.2 未使用的 lagent 特性

| lagent 特性 | 是否使用 | 说明 |
|-------------|----------|------|
| Memory（记忆管理） | ❌ 未使用 | session_id 虽传入但 Memory 从未读取，每次调用都是无状态的 |
| Hooks（钩子系统） | ❌ 未使用 | 未注册任何 Hook |
| Aggregator（消息聚合） | ❌ 未使用 | 使用默认 DefaultAggregator 但无自定义配置 |
| Output Format（输出解析） | ❌ 未使用 | 未配置 output_format |
| Streaming（流式输出） | ❌ 未使用 | 使用同步 Agent 而非 StreamingAgent |
| Sequential（Agent 编排） | ❌ 未使用 | Meta-agent 的编排逻辑在 `solve()` 中手写 |
| ReAct（推理+行动） | ❌ 未使用 | 未使用 lagent 的 ReAct 模式 |
| AsyncAgent（异步） | ❌ 未使用 | 使用同步 Agent |
| state_dict / load_state_dict | ❌ 未使用 | 未做状态持久化 |

#### 3.1.3 lagent 的实际工作流程

当 `self.policy_agent(user_message, session_id=..., temperature=..., max_tokens=...)` 被调用时，lagent 内部执行：

```
Agent.__call__(message, session_id, **kwargs)
  → update_memory(message)                    # 存入 Memory（但后续不读取）
  → forward(message, session_id, **kwargs)
    → aggregator.aggregate(memory, name, ...)  # 聚合消息（但 Memory 中只有当前这一条）
    → self.llm.chat(formatted_messages, **kwargs)  # 调用 LLM
    → 返回字符串
  → 包装为 AgentMessage
  → update_memory(response)                   # 存入 Memory（但后续不读取）
  → 返回 AgentMessage
```

**关键发现**：lagent 的 `Agent.forward()` 最终调用的是 `self.llm.chat(formatted_messages, **kwargs)`，而这里的 `self.llm` 就是传入的 `InternChatClient` 实例。lagent 只是在 `InternChatClient.chat()` 外面包了一层 Memory + Aggregator + AgentMessage 的壳，但这些壳的实际效果为零（因为 Memory 从不跨调用复用）。

### 3.2 替换方案对比

| 方案 | 描述 | 优点 | 缺点 |
|------|------|------|------|
| **A. 直接用 InternChatClient** | 移除 lagent，直接调用 `client.chat(messages)` | 最轻量、零新增依赖、完全可控 | 需自行管理 system prompt 和消息格式化 |
| **B. 用 LangChain** | 替换为 LangChain 的 ChatModel + PromptTemplate | 生态丰富、工具链完善 | 引入重型依赖、学习成本高、过度抽象 |
| **C. 用原生 OpenAI SDK** | 用 `openai.ChatCompletion.create()` | 标准化、社区支持好 | InternChatClient 已封装了 OpenAI 兼容 API，重复封装 |
| **D. 轻量自封装** | 在 InternChatClient 基础上加一个 ~50 行的薄封装 | 轻量、可控、保留必要抽象 | 需自行维护（但代码量极小） |

### 3.3 推荐方案：D — 轻量自封装

**推荐直接使用方案 A 或 D（取决于是否需要保留 system prompt 管理）**。

#### 3.3.1 替换后的代码结构

将 lagent 的 Agent 替换为一个极简的 `SimpleAgent`：

```python
class SimpleAgent:
    """Thin wrapper around InternChatClient for prompt management."""
    
    def __init__(self, client: InternChatClient, system_prompt: str, name: str = ""):
        self.client = client
        self.system_prompt = system_prompt
        self.name = name
    
    def __call__(self, user_content: str, **kwargs) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_content},
        ]
        return self.client.chat(messages, **kwargs)
```

#### 3.3.2 调用侧的变更

**Before（lagent 版）**：
```python
user_message = AgentMessage(sender="user", content=f"题目：\n{problem}")
response = self.policy_agent(
    user_message,
    session_id=f"{idx}:policy:{round_id}:{sample_id}",
    temperature=self.config.policy_temperature,
    max_tokens=self.config.reason_max_tokens,
)
answer = self._extract_final_answer(response.content)
```

**After（自封装版）**：
```python
response_text = self.policy_agent(
    f"题目：\n{problem}\n\n{route_summary}{rule_summary}...",
    temperature=self.config.policy_temperature,
    max_tokens=self.config.reason_max_tokens,
)
answer = self._extract_final_answer(response_text)
```

变更点：
- 不再需要构造 `AgentMessage` 对象
- 不再需要 `session_id`（lagent Memory 未使用）
- `response.content` → `response`（直接返回字符串）
- 消除了 `AgentMessage` 的 import 和所有构造代码

### 3.4 替换的收益

| 维度 | 收益 |
|------|------|
| **依赖减少** | 移除 `lagent`（及其传递依赖：`pydantic`, `openai`, `antlr4` 等），requirements.txt 更精简 |
| **代码量减少** | 移除 `AgentMessage` 构造代码约 15 处，每处 2-3 行 |
| **启动速度** | 移除 lagent 的 import 链（lagent 导入了大量子模块），冷启动更快 |
| **可控性** | 完全掌握 Agent 的行为，不依赖第三方框架的更新节奏 |
| **调试友好** | 调用栈更浅，异常信息更直接 |
| **内存效率** | 不再为每个 Agent 实例创建 MemoryManager（虽未使用但占内存） |
| **类型安全** | 返回值从 `AgentMessage.content`（Any 类型）变为 `str`，类型更明确 |

### 3.5 替换的成本

#### 3.5.1 代码修改量

| 修改项 | 行数 | 说明 |
|--------|------|------|
| 移除 lagent import | -2 行 | 删除 L8-9 |
| 新增 SimpleAgent 类 | +15 行 | 极简封装 |
| 修改 `__init__` 中的 Agent 创建 | ~10 行修改 | `Agent(llm=..., template=..., name=...)` → `SimpleAgent(client, ..., ...)` |
| 修改 4 处调用点 | ~20 行修改 | 移除 AgentMessage 构造，response.content → response |
| 移除 session_id 参数 | ~10 行修改 | 所有调用点移除 session_id |
| requirements.txt | -1 行 | 移除 lagent 行 |
| **净变化** | **约 -30 行** | 代码总量减少 |

#### 3.5.2 行为变化风险

| 风险点 | 风险等级 | 说明 |
|--------|----------|------|
| LLM 返回结果是否一致 | **极低** | lagent 的 forward 最终调用的就是 `InternChatClient.chat()`，消息格式化逻辑可通过 SimpleAgent 保持一致 |
| system prompt 拼接顺序 | **低** | lagent 的 DefaultAggregator 会将 template 作为 system message 拼入，SimpleAgent 需显式做同样的事 |
| 异常处理差异 | **极低** | lagent 未做额外异常处理，InternChatClient 自带 retry 逻辑 |
| 消息格式差异 | **低** | 需确认 lagent 的 aggregator 输出的 messages 格式与 SimpleAgent 构造的格式一致（均为 `[{"role":"system",...}, {"role":"user",...}]`） |

#### 3.5.3 需要验证的点

1. **lagent DefaultAggregator 的消息格式**：需确认它将 `template`（system prompt）和 `AgentMessage.content`（user message）拼接成的 messages 列表格式与 SimpleAgent 完全一致

2. **kwargs 传递**：lagent Agent.__call__ 的 `temperature` 和 `max_tokens` kwargs 是否原封不动传递给 `InternChatClient.chat()`——从源码看是的（`forward` 中 `self.llm.chat(formatted_messages, **kwargs)`）

### 3.6 结论：建议替换

**理由**：

1. **lagent 的价值为零**——当前使用方式下，lagent 只是一个传递层，未提供任何实际功能
2. **替换成本极低**——约 1-2 人天，净代码量减少
3. **风险极低**——LLM 调用的行为完全由 InternChatClient 决定，lagent 不影响结果
4. **维护性提升**——减少一个外部依赖，降低环境配置复杂度

---

## 四、综合建议与优先级排序

### 4.1 优先级排序

| 优先级 | 任务 | 预期收益 | 工作量 | 建议时机 |
|--------|------|----------|--------|----------|
| **P0** | 引入 SymPy（混合模式） | 规则命中率 +25%，减少 LLM 调用 | 2-3 人天 | 立即开始 |
| **P1** | 替换 lagent 为 SimpleAgent | 降低依赖复杂度，代码更清晰 | 1-2 人天 | SymPy 引入后或并行 |
| **P2** | 真实化 `_tools_for_subject` | 让工具列表反映真实能力 | 0.5 人天 | SymPy 引入后 |
| **P2** | 在 `agent_core/answer_check.py` 中增加 SymPy 等价检查 | 减少答案比对误判 | 0.5 人天 | SymPy 引入后 |

### 4.2 建议的实施路径

```
Phase 1: lagent 替换（1-2 天）
  ├── 创建 SimpleAgent 类
  ├── 替换 4 个 Agent 实例化
  ├── 修改所有调用点（移除 AgentMessage）
  ├── 回归测试（确保输出一致）
  └── 移除 lagent 依赖

Phase 2: SymPy 引入（2-3 天）
  ├── 添加 sympy 依赖
  ├── 实现 LaTeX → SymPy 解析层（含 fallback）
  ├── 重写 6 条符号计算规则
  ├── 保留 3 条纯整数规则不变
  ├── 修改 _try_rule_solve 分发逻辑
  ├── 用 dev_extra.jsonl 做回归对照测试
  └── 更新 _tools_for_subject 返回真实工具名

Phase 3: 优化（1 天）
  ├── 在 agent_core/answer_check.py 中增加 SymPy 等价检查
  ├── 性能测试（确认单题耗时可接受）
  └── 文档更新
```

### 4.3 风险矩阵

| 风险 | 概率 | 影响 | 缓解 |
|------|------|------|------|
| SymPy LaTeX 解析失败率偏高 | 中 | 规则不触发，fallback 到 LLM | 保留正则 fallback；逐步优化解析层 |
| lagent 替换后 LLM 行为变化 | 低 | 输出质量变化 | 替换前后做 diff 测试 |
| SymPy 计算超时 | 低 | 单题耗时增加 | 设置超时，复杂表达式回退 |
| 答案格式不匹配 | 中 | 评测误判 | 增加 SymPy 等价检查 |

---

## 附录 A：lagent Agent.__call__ 调用链分析

```
Agent.__call__(*message, session_id, **kwargs)
│
├── message 预处理：将 str 转为 AgentMessage
├── Hook before_agent（未注册任何 Hook）
├── _scroll_buffer（Memory 为空，返回 None）
├── update_memory(message)（存入但后续不读取）
│
├── forward(*message, session_id, **kwargs)
│   ├── aggregator.aggregate(memory.get(session_id), name, output_format, template)
│   │   └── 将 template 作为 system message + memory 中的消息合并为 messages 列表
│   ├── self.llm.chat(formatted_messages, **kwargs)
│   │   └── InternChatClient.chat() → 返回字符串
│   └── 返回字符串（因无 output_format）
│
├── 包装为 AgentMessage(sender=self.name, content=response)
├── update_memory(response_message)（存入但后续不读取）
├── Hook after_agent（未注册任何 Hook）
└── 返回 AgentMessage
```

**结论**：整个调用链中，lagent 的唯一实质作用是将 `template`（system prompt）和 `AgentMessage.content`（user content）拼成 `[{"role":"system",...}, {"role":"user",...}]` 格式传给 `InternChatClient.chat()`。这可以用 5 行代码替代。

## 附录 B：当前规则求解器的正则脆弱性示例

```python
# _simple_residue 中的正则模式
r"z\s*=\s*([+\-]?\d+(?:\s*/\s*\d+)?)\s*\$?\s*处(?:的)?留数"

# 只能匹配 "z=2 处的留数" 这类格式
# 无法匹配：
#   - "在 z=2 的留数"（缺少"处"字）
#   - "Res(f, 2)"（英文符号格式）
#   - "z = 1+i 处的留数"（复数极点）
#   - "求留数 Res(f,z=2)"（不同语序）
```

SymPy 的 `sympy.residue(expr, z, z0)` 只需正确提取 `expr` 和 `z0`，不依赖题面句式。
