---
name: ode07-variable-coefficients-series-special
description: 常微分方程 ODE07 子领域。用于变系数、级数与特殊方程，Euler-Cauchy 方程、幂级数解法、递推关系、Legendre 方程与特殊变系数方程特解构造等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE07_变系数级数与特殊方程

本子领域包含 5 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [Euler_Cauchy方程幂函数试探](references/Euler_Cauchy方程幂函数试探.md)
- [幂级数解法](references/幂级数解法.md)
- [系数比较与递推关系](references/系数比较与递推关系.md)
- [Legendre方程与多项式解](references/Legendre方程与多项式解.md)
- [特殊变系数方程的特解构造](references/特殊变系数方程的特解构造.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
