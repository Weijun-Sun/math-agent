---
name: solve-linear-regression
description: Solve linear regression problems involving simple and multiple least squares, matrix formulations, inference, ANOVA, nested-model tests, prediction, diagnostics, leverage and influence, weighted or generalized least squares, robust covariance, and model specification. Use when a linear model connects a response to predictors and the requested result concerns coefficients, fit, uncertainty, or diagnostics.
when_to_use: Load as the primary category guidance when this mathematics domain is selected.
user-invocable: false
---

# 线性回归竞赛解题 Skill

运行时标识：`linear_regression`  
比赛类别：`线性回归`  
版本：`1.1.0`

## 作用边界

激活本 Skill：

- 出现响应变量、设计矩阵、回归系数、残差、R²、ANOVA、置信/预测区间。
- 要求比较嵌套线性模型、诊断异常点或处理异方差/相关误差。

不要误激活：

- 仅求一般多元正态分布或估计理论，转概率论/统计推断。
- 只有线性方程组求解而无统计误差模型，转高等代数。

## 固定解题流程

1. 忠实抄录对象、定义域、参数范围、初始或边界条件、目标和答案类型，不补造题设。
2. 用定义而不是孤立关键词判断主板块；若问题跨域，按决定最终结论的数学结构选主 Skill。
3. 把目标改写为标准对象或标准方程，并先列出候选方法所需的全部假设。
4. 选择信息损失最少、验证路径最短的方法；解析推导优先，数值与工具计算作为可复算证据。
5. 分步推导并记录分支条件、等号条件、唯一性条件以及任何除法、换序、极限交换的合法性。
6. 至少使用两种独立检查：定义回代、边界/初值、小规模特例、量纲/符号、结构不变量或第二种算法。
7. 先给可判分的最终结论，再给必要推导；证明题保留关键方向，构造题验证全部约束。

## 专题路由

| 专题 | 范围 | 识别信号 | 最短主线 |
|---|---|---|---|
| `simple-ols` | 一元线性回归与最小二乘 | slope、intercept、simple regression、correlation、Sxx/Sxy | 中心化x,y→b1=Sxy/Sxx→b0=ybar-b1xbar→分解SST |
| `matrix-ols` | 多元线性模型与矩阵最小二乘 | design matrix、normal equations、hat matrix、rank | 写y=Xβ+ε→判断秩→解正规方程/广义逆→投影分解 |
| `coefficient-inference` | 回归系数检验与置信区间 | standard error、t test、confidence interval、contrast | 估σ²→算(X'X)^{-1}→构造t/F统计量→给自由度 |
| `anova-models` | ANOVA、嵌套模型与模型选择 | ANOVA table、partial F、nested models、AIC/BIC、adjusted R2 | 按投影分解平方和→比较RSS差与自由度→校准F；信息准则按同一likelihood |
| `prediction` | 均值响应与新观测预测 | confidence band、prediction interval、new observation | x0'βhat为中心→区分均值响应方差与新观测额外σ²→构造区间 |
| `diagnostics` | 残差、异常点、杠杆与影响 | studentized residual、leverage、Cook distance、influence | 算H对角元→内部/外部学生化残差→Cook/DFFITS→联合解释 |
| `heteroskedasticity` | WLS、GLS与稳健协方差 | heteroskedastic、weighted least squares、GLS、sandwich、HC | 给定Σ时白化→GLS；仅异方差未知时OLS系数配sandwich协方差 |
| `specification` | 共线性、变量编码与模型设定 | multicollinearity、VIF、dummy variable、interaction、transformation | 检查秩/条件数→处理基准水平→层级原则加入交互→残差图诊断函数形式 |

路由后只读取相关专题。详细识别、方法和检查见
[`references/topic-map.md`](references/topic-map.md)；定理适用条件见
[`references/theorem-conditions.md`](references/theorem-conditions.md)。

## 工具策略

- 矩阵工具必须报告秩、条件数、残差与自由度。
- 统计软件结果需与公式中的编码、基准水平、权重和协方差类型一致。
- 图形诊断与数值指标联合使用，任何删点分析都保留敏感性比较。

工具失败、解析不适用或规模超限时，必须返回结构化“不适用”并改走理论推理；不得编造计算结果。

## 验证与提交

读取 [`references/verification-and-output.md`](references/verification-and-output.md)，
逐项检查本板块的不变量、易错前提、边界条件和答案格式。覆盖范围、交界与知识来源见
[`references/coverage-map.md`](references/coverage-map.md)。

答案契约：

- 跟随题目语言作答；中英文混合题默认中文。
- 第一段给最终答案；选择题给选项和值，数值题给精确值并按需附近似值。
- 每次首次调用定理时说明本题为何满足其关键条件。
- 分类讨论必须穷尽且互斥；条件不足时给条件化结论，不臆造缺失信息。
- 证明题明确必要性、充分性或双向；反例题同时验证题设与反例破坏的结论。
- JSON 最终字段只放可判分答案，解释与校验放在独立字段，禁止输出 UNKNOWN 或占位语。

## Intern-S 竞赛运行契约

- 每题只注入最相关的一个专题切片；完整知识仍保存在本 Skill 与 `references/`，不重复塞入上下文。
- 读题、工具选择、验证和答案整理使用短输出并关闭 thinking；只有无确定性工具的证明或综合推理才启用深度 thinking。
- 原生 Tool Call 可用时直接调用注册工具；官方最小 Client 不暴露 tools 时退化为单个紧凑 MathMCP JSON，禁止混入解释文本。
- 发生截断、协议解析失败或工具失败时保留已验证事实，只重做当前最小目标；不得从头复述整条推理链。
- 提交前执行本领域定理条件、边界/反例、独立复算和答案格式四类检查，并保证 `answer_available`、`format_valid` 与真实状态一致。
