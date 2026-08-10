---
name: ode02-higher-order-linear-theory
description: 常微分方程 ODE02 子领域。用于高阶常微分方程与线性理论，常系数齐次与非齐次、特征方程、待定系数、Laplace 变换、Heaviside、Dirac 冲激与降阶代换等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE02_高阶常微分方程与线性理论

本子领域包含 8 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [常系数齐次方程特征方程法](references/常系数齐次方程特征方程法.md)
- [实根重根复根对应通解构造](references/实根重根复根对应通解构造.md)
- [非齐次方程待定系数法](references/非齐次方程待定系数法.md)
- [共振情形的待定系数修正](references/共振情形的待定系数修正.md)
- [Laplace变换求初值问题](references/Laplace变换求初值问题.md)
- [分段外力与Heaviside处理](references/分段外力与Heaviside处理.md)
- [Dirac冲激与冲激响应](references/Dirac冲激与冲激响应.md)
- [可降阶高阶非线性方程代换](references/可降阶高阶非线性方程代换.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
