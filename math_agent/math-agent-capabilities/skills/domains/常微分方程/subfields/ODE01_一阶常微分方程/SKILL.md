---
name: ode01-first-order-equations
description: 常微分方程 ODE01 子领域。用于一阶常微分方程，可分离变量、一阶线性积分因子、齐次型、恰当方程、积分因子、Bernoulli 与 Riccati 降阶等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE01_一阶常微分方程

本子领域包含 7 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [可分离变量法](references/可分离变量法.md)
- [一阶线性方程与积分因子](references/一阶线性方程与积分因子.md)
- [齐次型方程与变量代换](references/齐次型方程与变量代换.md)
- [恰当方程与势函数](references/恰当方程与势函数.md)
- [非恰当方程的积分因子](references/非恰当方程的积分因子.md)
- [Bernoulli方程变换](references/Bernoulli方程变换.md)
- [Riccati方程已知特解降阶](references/Riccati方程已知特解降阶.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
