# 数学智能体 Skill 阶段交付（10/18）

这是可先交给负责人的阶段包，包含已完成并通过结构校验的 10 个比赛板块 Skill。它不是最终 18 门总包；其余 8 门仍在建设。

## 已包含

1. 离散数学 `discrete_mathematics`
2. 数值分析 `numerical_analysis`
3. 测度积分 `measure_integration`
4. 微分几何 `differential_geometry`
5. 概率论 `probability_theory`
6. 抽象代数 `abstract_algebra`
7. 随机过程 `stochastic_processes`
8. 复分析 `complex_analysis`
9. 常微分方程 `ordinary_differential_equations`
10. 统计推断 `statistical_inference`

## 每个目录的文件

- `SKILL.md`：给模型按需加载的板块总控规程，包含激活边界、专题路由、解题流程、工具策略和答案合同。
- `skill.json`：本项目运行时实际注入的紧凑知识卡。
- `references/topic-map.md`：各专题的识别信号、最短解题路径、前提和校验。
- `references/theorem-conditions.md`：常用定理的结论、适用条件、用法和禁区。
- `references/verification-and-output.md`：证明/计算校验与最终 JSON 规范。
- `references/coverage-map.md`：课程覆盖、运行时映射、学科边界和参考来源。
- 离散数学另含 11 张专题子卡和更细的专题 reference；随机过程保留其专项覆盖映射。

## 在项目中使用

将包内 10 个目录复制到：

```text
math_agent/knowledge/skills/cards/
```

不需要复制教材 PDF。程序启动时 `math_agent/knowledge/skills/registry.py` 会递归加载每个 `skill.json`。

主链路调用方式：

```python
from math_agent.knowledge.skills import resolve_skill_cards

cards = resolve_skill_cards(
    subject="probability_statistics",
    subfield="stochastic_processes",
    competition_category="随机过程",
)
```

正式答题时，题目抽取器先输出 18 类之一的 `problem_type`，上下文节点再用 `subject + subfield + competition_category` 选中唯一比赛板块，随后将其 `decision_protocol`、`topic_router`、`core_invariants`、`forbidden_steps` 和 `answer_contract` 注入推理 Agent。

## 独立查看或人工测试

打开某一目录的 `SKILL.md`，把一道对应题目交给支持 Skill 的 Agent，并明确要求使用该文件。例如：

```text
请使用 solve-complex-analysis Skill 解答下面问题。先给最终答案，再给必要推导，并按 Skill 做条件与留数校验：……
```

结构校验示例：

```powershell
python -X utf8 C:\Users\zyy20\.codex\skills\.system\skill-creator\scripts\quick_validate.py math_agent\knowledge\skills\cards\complex_analysis
```

项目已有回归：

```powershell
python -m pytest -q tests\test_stochastic_process_skill.py tests\test_discrete_mathematics_skill.py
```

当前结果：33 项通过。其余新板块的统一加载/路由测试将在最终 18 门总包中交付。

## 注意

- 这是本地文件包，没有执行 Git commit 或 push。
- 包内没有教材 PDF、绝对下载路径、密钥或缓存。
- `SKILL.md` 和 `references/` 是知识与流程；`skill.json` 才是本项目运行时的紧凑注入载体，二者都要保留。
