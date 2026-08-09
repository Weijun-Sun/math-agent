# 比赛 18 板块数学 Skill 使用说明

本目录提供“基于 Intern-S1 的数学智能体设计与推理创新”赛题所需的 18 个数学类别 Skill。类别清单以 `math_agent/knowledge/taxonomy/competition_categories.py` 为唯一权威来源，与赛题所述“18 个子领域”一致。

这些 Skill 是项目运行时知识卡，不依赖教材 PDF，不需要联网读取资料，也不会自动提交到 GitHub。

## 1. 18 个板块

| # | 比赛类别 | Skill 目录 | 运行时名称 | 内部 subject |
|---:|---|---|---|---|
| 1 | 离散数学 | `cards/discrete_mathematics` | `discrete_mathematics` | `discrete_math` |
| 2 | 数值分析 | `cards/numerical_analysis` | `numerical_analysis` | `numerical_analysis` |
| 3 | 测度积分 | `cards/measure_integration` | `measure_integration` | `real_analysis` |
| 4 | 微分几何 | `cards/differential_geometry` | `differential_geometry` | `differential_geometry` |
| 5 | 概率论 | `cards/probability_theory` | `probability_theory` | `probability_statistics` |
| 6 | 抽象代数 | `cards/abstract_algebra` | `abstract_algebra` | `abstract_algebra` |
| 7 | 随机过程 | `cards/stochastic_processes` | `stochastic_processes` | `probability_statistics` |
| 8 | 复分析 | `cards/complex_analysis` | `complex_analysis` | `complex_analysis` |
| 9 | 常微分方程 | `cards/ordinary_differential_equations` | `ordinary_differential_equations` | `ordinary_differential_equations` |
| 10 | 统计推断 | `cards/statistical_inference` | `statistical_inference` | `probability_statistics` |
| 11 | 泛函分析 | `cards/functional_analysis` | `functional_analysis` | `functional_analysis` |
| 12 | 线性回归 | `cards/linear_regression` | `linear_regression` | `probability_statistics` |
| 13 | 偏微分方程 | `cards/partial_differential_equations` | `partial_differential_equations` | `partial_differential_equations` |
| 14 | 非基础及进阶课程 | `cards/advanced_mathematics_topics` | `advanced_mathematics_topics` | `general` |
| 15 | 高等代数 | `cards/advanced_algebra` | `advanced_algebra` | `linear_algebra` |
| 16 | 运筹学 | `cards/operations_research` | `operations_research` | `operations_research` |
| 17 | 数学分析 | `cards/mathematical_analysis` | `mathematical_analysis` | `calculus` |
| 18 | 拓扑学 | `cards/topology` | `topology` | `topology` |

机器可读清单位于 `cards/competition_skill_manifest.json`。

## 2. 每个 Skill 包含什么

```text
cards/<skill>/
├── SKILL.md
├── skill.json
└── references/
    ├── topic-map.md
    ├── theorem-conditions.md
    ├── verification-and-output.md
    └── coverage-map.md
```

- `SKILL.md`：轻量总控，只保存激活边界、固定流程、专题路由、工具策略和答案合同。
- `skill.json`：主程序实际注入模型的紧凑运行时卡片。
- `topic-map.md`：识别信号、最短解法、适用条件和独立校验。
- `theorem-conditions.md`：常用定理的结论、前提、用法和禁区。
- `verification-and-output.md`：证明/计算检查清单与最终 JSON 约束。
- `coverage-map.md`：课程覆盖、学科交界和只作人工整理用途的参考书目。

离散数学额外包含 11 张专题子卡和 11 份细分知识卡；随机过程把原完整手册保存在 `references/full-handbook.md`，总卡按题目只加载对应章节。

## 3. 项目运行时如何使用

程序启动时，`registry.py` 会递归读取 `cards/**/skill.json`。不要手动维护 Python 注册列表。

直接解析卡片：

```python
from math_agent.skills import resolve_skill_cards

cards = resolve_skill_cards(
    subject="probability_statistics",
    subfield="stochastic_processes",
    competition_category="随机过程",
)
```

返回值中会有且只有随机过程总卡。`competition_category` 很重要：概率论、随机过程、统计推断和线性回归共享内部 subject，必须用比赛类别将四者分开。

正式主链路已经接好：

```text
题目
  -> 抽取 problem_type（18类之一）
  -> subject/subfield 路由
  -> resolve_skill_cards(subject, subfield, competition_category)
  -> 注入 decision_protocol/topic_router/invariants/forbidden_steps/answer_contract
  -> 推理与工具
  -> 验证
  -> 最终 JSON
```

LLM 抽取失败时，`classify_competition_category()` 提供高精度中英文确定性降级分类。

## 4. 交给负责人的最小文件范围

如果对方使用当前完整仓库，直接保留以下内容即可：

```text
math_agent/skills/
math_agent/knowledge/taxonomy/competition_categories.py
  math_agent/agent_algorithms/openai_math/nodes/context.py
  math_agent/agent_algorithms/openai_math/nodes/extract.py
  math_agent/agent_algorithms/openai_math/bootstrap.py
  math_agent/modeling/
  math_agent/schemas/model_response_adapter.py
  math_agent/mathmcp/skill_registry.py
  math_agent/mathmcp/protocol.py
  math_agent/agent_algorithms/openai_math/nodes/proof_reason.py
  math_agent/agent_algorithms/openai_math/nodes/proof_precheck.py
  math_agent/agent_algorithms/openai_math/nodes/proof_verify.py
  llm_client.py
  data/eval_datasets/competition_skill_router_gold.jsonl
  data/eval_datasets/imo_2025_skill_regression.jsonl
  tests/test_competition_skill_pack.py
  tests/test_intern_s_compatibility.py
  tests/test_olympiad_skill_adaptation.py
  scripts/evaluate_competition_skill_pack.py
  scripts/evaluate_intern_s_skill_runtime.py
  scripts/evaluate_olympiad_skill_adaptation.py
```

如果只交知识文件，则交付 `cards/` 下 18 个目录和 `competition_skill_manifest.json`；但对方必须自行实现 `competition_category` 级别的选择逻辑，不能只按 subject 加载。

## 5. 本地验证

运行全部项目测试：

```powershell
python -m pytest -q
```

运行 18 门专项测试：

```powershell
python -m pytest -q tests\test_competition_skill_pack.py
```

生成量化验收报告并同时跑全项目测试：

```powershell
python scripts\evaluate_competition_skill_pack.py --run-tests
```

报告输出：

```text
reports/competition_skill_pack_evaluation.md
reports/competition_skill_pack_evaluation.json
```

重建 16 个统一模板 Skill（不会覆盖单独建设的离散数学和随机过程）：

```powershell
python scripts\build_competition_skill_pack.py
```

## 6. 人工抽题测试

对每个板块至少选择：基础计算、条件容易漏的中档题、证明/构造题、英文题和相邻学科负样本。检查 trace 中：

1. `problem_type` 是否为正确比赛类别；
2. `loaded_skills` 是否只含对应总卡及必要专题子卡；
3. 使用定理前是否说明关键条件；
4. 工具失败是否返回“不适用”而非伪结果；
5. 最终 `answer` 是否可直接判分，且没有 `UNKNOWN` 或占位文本。

## 7. 当前验收结论

- 18/18 官方类别均有唯一总卡；
- 18 个 `SKILL.md` 均通过 Skill 结构校验；
- 54 道中英文路由金标准题正确 54 道；
- 2025 IMO 六题结构化路由和运行时专题选择均为 6/6，西/法/德/葡结构路由为 4/4；
- 概率论、随机过程、统计推断和线性回归互不串卡；
- 全项目 60 项测试通过；
- 交付文件不含教材 PDF、个人绝对路径或密钥。

上述结果证明工程完整性、路由与静态知识合同，不等于 Intern-S1 正式答案正确率。正式无 Skill/有 Skill A/B 必须在相同模型、温度、题集和 Judger 下运行后单独报告。

## 8. 维护规则

- 新知识优先加入对应 `references/`，保持 `SKILL.md` 小于 500 行。
- 更新比赛类别时先修改 `competition_categories.py` 和 manifest，再补卡片与测试。
- 不把教材 PDF、下载来源、绝对路径、大段原文或金答案注入运行时卡。
- 不以“文件存在”作为验收；每次修改后至少运行专项测试和量化报告。
- 本目录变更默认仅保存在本地，除非负责人明确决定 commit/push。

## 9. Intern-S 系列适配（1.1）

当前共 29 张运行卡：18 张官方类别总卡，加 11 张离散数学专题子卡。所有卡均包含 `intern_s_profile` 和 `quality_gates`，正式运行采用以下分阶段策略：

1. 题意抽取、工具选择、独立核验、答案整理：关闭 thinking，限制为短结构化输出；
2. 原生工具可用：直接 Tool Call，并按 `assistant tool_call -> tool_call_id -> tool result` 保持对话；
3. 比赛最小 Client 不暴露 `tools`：自动改用单个紧凑 MathMCP JSON，不传平台不支持的参数；
4. 无确定性工具的证明或综合难题：进入独立深度推理阶段，开启 thinking，采样基线为 `temperature=0.7, top_p=1, top_k=50, min_p=0`；
5. 每张运行卡只注入一个与已确定 subfield 一致的专题，所有运行卡合计上限 6500 字符；已验证金标集最大实际注入 4554 字符；
6. 若格式化失败，可保留原数学答案作 best effort，但必须报告 `format_valid=false`，禁止出现状态矛盾。

相关实现：

```text
math_agent/modeling/intern_s.py
math_agent/schemas/model_response_adapter.py
math_agent/agent_algorithms/openai_math/bootstrap.py
math_agent/mathmcp/skill_registry.py
```

专项验证：

```powershell
python -m pytest -q tests\test_intern_s_compatibility.py
python scripts\evaluate_intern_s_skill_runtime.py
```

当前本地结果：60 项测试通过；54/54 双语类别路由正确；29/29 运行卡具备 Intern-S 契约；平均提示词注入相对完整卡减少 51.74%，所有样本均低于 6500 字符。详见：

```text
reports/intern_s_skill_runtime_evaluation.md
reports/intern_s_skill_runtime_evaluation.json
```

这些指标证明接入、压缩、路由和协议回归通过，不等于正式 Intern-S 答题正确率。模型正确率只能在固定模型、固定采样、固定题集和同一 Judger 下做无 Skill/有 Skill A/B 后报告。

正式 A/B 使用同一份题集、模型和环境，分别运行：

```powershell
python main.py --input_file data\problem_test\intern_s1_eval_verified_core.jsonl --output_dir outputs\ab_no_skill --disable_skills
python main.py --input_file data\problem_test\intern_s1_eval_verified_core.jsonl --output_dir outputs\ab_with_skill
```

不得同时修改温度、模型、工具开关或 Judger；`--disable_skills` 只关闭运行时知识卡注入，不关闭其他求解能力。

## 10. IMO 级证明增强（v6）

本版本从 FIMO、IMO-Steps、IMO 官方题目、Google DeepMind Superhuman Reasoning/IMO Bench、Tencent IMO-Lemmas 和 MathNet 中只提炼可迁移的方法，不复制题解，也不把外部仓库、数据集或教材作为运行依赖：

1. 非平凡证明先生成最小引理依赖图；节点使用稳定 `conclusion_id`，`depends_on` 只能引用先前节点；
2. 策略规划与证明核验解耦，独立验证器按依赖顺序给出逐引理判定；修复时保留正确引理，只重做失败节点及其后代；
3. 使用 `complete / almost / partial / incorrect` 四级完整度；只有 `complete` 且 `final` 的全部依赖闭包已验证，答案编译器才允许输出证明；
4. `final` 节点必须覆盖原题全部方向、边界和构造要求；预检拒绝重复 ID、未知依赖、前向引用、循环和缺失 final；
5. 新增奥赛数论函数方程、真因数递推、格点/矩形覆盖、欧氏几何和双人博弈方法卡，并修正相邻板块误路由；
6. 增加西班牙语、法语、德语和葡萄牙语结构路由探针；题图缺失或 OCR 不可靠时禁止猜图，必须先恢复可验证题意；
7. 检索只作为可选候选证据，不在比赛运行时联网查答案；同源、近重复、答案式命中和无法独立重证的结果不得进入留出评测或最终证明；
8. IMO Bench 固定使用 `answerbench_v2`、`proofbench_v2` 等当前资产标识，显式拒绝已弃用的旧版资产。

专项验证：

```powershell
python -m pytest -q tests\test_olympiad_skill_adaptation.py
python scripts\evaluate_olympiad_skill_adaptation.py
```

当前结果：专项测试 12/12；六道 2025 IMO 改写探针的 subject、subfield、比赛类别和实际注入专题均为 6/6；西/法/德/葡结构路由为 4/4；逐引理四级核验、`final` 依赖闭包执行门、来源版本和运行隔离检查全部通过。报告位于：

```text
reports/imo_2025_skill_adaptation.md
reports/imo_2025_skill_adaptation.json
```

这些探针不含官方解答，只评测路由、证明结构和安全边界，因此不能据此声称已经解出 IMO 六题。正式答案正确率仍须等待 Intern-S 比赛环境和官方评分器。

来源使用边界记录在：

```text
data/eval_datasets/olympiad_source_adaptation_manifest.jsonl
math_agent/skills/cards/discrete_mathematics/references/olympiad_evaluation_policy.md
math_agent/skills/cards/advanced_mathematics_topics/references/olympiad_evaluation_policy.md
```

## Claude-style progressive loading

The runtime follows the same separation used by Claude Code Skills:

```text
cards/<category>/SKILL.md
  -> metadata only during discovery
  -> full parent body after deterministic routing
  -> selected references only when the route requests them
  -> competition-skills only for an active contest task
  -> error-cases only after a real failed attempt
```

`competition-skills/` and `error-cases/` are background knowledge layers, so they set
`user-invocable: false`. They are selected by `resolve_skill_layers()` and their bodies
are loaded with a separate character budget. Error-case notes are diagnostic evidence and
must never become verified mathematical facts automatically.

The loader exposes metadata through `discover_skills()` and `discover_skill_layers()`;
`load_skill_context()` performs the lazy body and reference loading. This keeps the full
18-category tree out of every model request while preserving explicit traceable selection.

## Hierarchical retrieval and reranking

The active router follows four rules:

```text
problem
  -> category metadata retrieval (Top-10)
  -> LLM semantic reranking of category cards
  -> selected category child metadata retrieval (Top-10)
  -> LLM semantic reranking of topic cards
  -> selected parent body + selected references
```

The LLM never receives every Skill body. Each routing card contains `when_to_use`
and `when_not_to_use`; the latter is a negative sample boundary for neighboring
categories and topics. Category metadata and child topic metadata are defined by
`skill_tree.json` and the compact `skill.json` cards. `discover_skills()` and
`discover_skill_children()` only expose metadata. `load_skill_context()` is the
only normal path that reads a selected `SKILL.md` body.

## Cross-problem method Skills

The category cards remain the primary Skill tree under `cards/`. Each card's
`competition-skills/` and `error-cases/` directories are category-specific
knowledge layers. Cross-problem methods extracted from multiple training
problems live under `cards/derived/` as a method layer because one method can apply
to several categories. The router first retrieves category metadata, then
topic metadata, then reads the selected category's
`competition-skills/derived-methods/index.json` and retrieves at most ten
applicable derived method descriptors. It
sends only those compact descriptors to the Skill router LLM. The selected
method body is loaded lazily with `load_derived_skill_context()` and appended
to the selected category context; all other method bodies remain unloaded.

This is a logical fusion with the existing `cards` tree, not a new top-level
mathematics category: `cards` owns category knowledge and its competition/error
layers, while `derived` owns reusable cross-category method cards.

The routing result records `skill_routing_trace`, including retrieved candidates,
selected IDs, routing level, and Top-10 limits. Invalid or unavailable LLM output
falls back to the highest-ranked metadata candidate without loading unrelated
Skill content.
