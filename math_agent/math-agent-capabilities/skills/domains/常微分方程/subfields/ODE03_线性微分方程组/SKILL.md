---
name: ode03-linear-systems-matrix-methods
description: 常微分方程 ODE03 子领域。用于线性微分方程组与矩阵方法，特征值特征向量、矩阵指数、Jordan 标准形、复特征值实解、基本解矩阵与常数变易等题型；根据具体题目信号读取 references 中的方法文件。
---

# ODE03_线性微分方程组

本子领域包含 7 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [特征值特征向量法](references/特征值特征向量法.md)
- [矩阵指数e^{At}](references/矩阵指数e^{At}.md)
- [Jordan标准形与广义特征向量](references/Jordan标准形与广义特征向量.md)
- [复特征值转实解](references/复特征值转实解.md)
- [基本解矩阵](references/基本解矩阵.md)
- [非齐次系统常数变易公式](references/非齐次系统常数变易公式.md)
- [矩阵指数初值问题公式](references/矩阵指数初值问题公式.md)

## 使用方式

先判断题目目标：求显式解、求初值问题、判存在唯一性、研究稳定性、解边值/特征值问题，还是建立应用模型。只加载主方法和必要辅助方法，避免把 Laplace、矩阵指数、Green 函数、Floquet 等工具误升为子领域。
