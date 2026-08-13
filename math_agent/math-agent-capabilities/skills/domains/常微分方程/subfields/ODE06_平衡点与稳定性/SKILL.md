---
name: ode06-equilibrium-and-stability
description: 常微分方程 ODE06 子领域。用于平衡点求法与分类、线性化、Lyapunov 函数、LaSalle 不变原理、稳定流形定理、线性化稳定性原理。基于 8.12 实测校准。
---

# ODE06_平衡点与稳定性

本子领域包含 6 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [平衡点求法与分类](references/平衡点求法与分类.md)
- [线性化与线性化稳定性原理](references/线性化与线性化稳定性原理.md)
- [Lyapunov函数法](references/Lyapunov函数法.md)
- [LaSalle不变原理](references/LaSalle不变原理.md)
- [稳定流形定理](references/稳定流形定理.md)
- [极坐标与相图分析](references/极坐标与相图分析.md)

## 使用方式

先判断题目目标：求平衡点、分类（线性化）、证稳定/渐近稳定（Lyapunov）、证局部稳定流形。**Lyapunov 函数法是对非线性系统证稳定的主武器**，函数选取与 \dot V 计算是核心。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| 平衡点 + 线性化分类 | 平衡点/分类 | forced（ 错误：把单位圆判成稳定极限环，实为非孤立平衡点）|
| 非线性摆 临界点分类 | 平衡点分类 | verified |
| Lyapunov 函数 | Lyapunov | forced 部分对（函数选取不同）|
| 线性化稳定性原理 | 负实部→渐近稳定 | verified |
| 严格 Lyapunov 证渐近稳定 | Lyapunov+LaSalle | verified |
| 极坐标相图 | 极坐标 | forced 部分对 |
| Lyapunov 定理证明 | Lyapunov | verified/forced |

**关键经验**：非孤立平衡点题易错——平衡点集合是连续统（如单位圆）时被误判成稳定极限环，不能用孤立平衡点的线性化。见 [平衡点求法与分类](references/平衡点求法与分类.md) 的"报错纠错"板块。
