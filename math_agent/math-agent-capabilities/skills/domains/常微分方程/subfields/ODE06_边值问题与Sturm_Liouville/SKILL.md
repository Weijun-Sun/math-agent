---
name: ode06-boundary-value-sturm-liouville
description: 常微分方程 ODE06 子领域。用于边值问题与 Sturm-Liouville 理论，两点边值问题、特征值条件、自伴算子、特征函数正交性、Green 函数和可解性判定等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE06_边值问题与Sturm_Liouville

本子领域包含 8 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [两点边值问题直接求解](references/两点边值问题直接求解.md)
- [边界条件行列式与特征值条件](references/边界条件行列式与特征值条件.md)
- [Sturm_Liouville标准形式](references/Sturm_Liouville标准形式.md)
- [自伴算子判定](references/自伴算子判定.md)
- [特征值与特征函数求解](references/特征值与特征函数求解.md)
- [特征函数正交性证明](references/特征函数正交性证明.md)
- [Green函数构造与积分表示](references/Green函数构造与积分表示.md)
- [边值问题可解性与唯一性判定](references/边值问题可解性与唯一性判定.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
