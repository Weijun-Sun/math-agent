---
name: ode07-periodic-orbits-and-bifurcation
description: 常微分方程 ODE07 子领域。用于 Poincaré-Bendixson、Dulac 判据、Lyapunov 函数证周期轨道、分岔分析、相平面与行波。基于 8.12 实测校准。
---

# ODE07_周期轨道极限环与分岔

本子领域包含 5 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [Poincare_Bendixson定理](references/Poincare_Bendixson定理.md)
- [Dulac判据与闭轨不存在](references/Dulac判据与闭轨不存在.md)
- [Lyapunov函数证周期轨道](references/Lyapunov函数证周期轨道.md)
- [分岔分析](references/分岔分析.md)
- [相平面与行波](references/相平面与行波.md)

## 使用方式

先判断题目目标：证存在周期轨道、证不存在闭轨、分岔值/相图、行波解存在性。**证存在用 Poincaré-Bendixson / Lyapunov 环；证不存在用 Dulac**——这是两把相反方向的刀。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| 证存在周期轨道 | P-B / 环带 | 网络超时； verified； recovered |
| Dulac 判据 | 闭轨不存在 | verified |
| 分岔分析 | 分岔值/相线 | recovered |
| 相平面与行波 | 相平面/行波 | forced（ 判"稳定"实为不稳定，部分对）|
| 行波/相图 | 相平面 | forced 正确 |

**关键经验**： 网络超时（非 skill 问题）； 的"稳定 vs 不稳定"判定需结合局部收敛与全局逃逸区分。见 [相平面与行波](references/相平面与行波.md) 报错纠错。
