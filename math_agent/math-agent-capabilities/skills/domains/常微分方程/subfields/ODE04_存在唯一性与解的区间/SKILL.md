---
name: ode04-existence-uniqueness-intervals
description: 常微分方程 ODE04 子领域。用于解的存在唯一性与最大存在区间，Picard-Lindelof、Lipschitz 判定、非唯一解构造、爆破分析与 Gronwall 不等式等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE04_存在唯一性与解的区间

本子领域包含 5 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [Picard_Lindelof存在唯一性定理](references/Picard_Lindelof存在唯一性定理.md)
- [Lipschitz条件判定](references/Lipschitz条件判定.md)
- [Lipschitz失效与不唯一解构造](references/Lipschitz失效与不唯一解构造.md)
- [显式解的最大存在区间与爆破分析](references/显式解的最大存在区间与爆破分析.md)
- [Gronwall不等式](references/Gronwall不等式.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
