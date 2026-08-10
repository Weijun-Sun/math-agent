---
name: ode05-qualitative-stability-periodic-systems
description: 常微分方程 ODE05 子领域。用于定性理论、稳定性与周期动力系统，平衡点、相线、相平面、线性化、特征值稳定性、Lyapunov、极限环、分岔、周期解、Floquet 与 Hill 方程等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE05_定性理论稳定性与周期系统

本子领域包含 10 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [平衡点求解](references/平衡点求解.md)
- [一维相线分析](references/一维相线分析.md)
- [二维相平面与零流线分析](references/二维相平面与零流线分析.md)
- [Jacobian线性化](references/Jacobian线性化.md)
- [特征值判稳定性与平衡点类型](references/特征值判稳定性与平衡点类型.md)
- [Lyapunov直接法](references/Lyapunov直接法.md)
- [极限环分析](references/极限环分析.md)
- [分岔分析与分岔图](references/分岔分析与分岔图.md)
- [周期解与共振判定](references/周期解与共振判定.md)
- [Floquet理论与Hill方程稳定性](references/Floquet理论与Hill方程稳定性.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
