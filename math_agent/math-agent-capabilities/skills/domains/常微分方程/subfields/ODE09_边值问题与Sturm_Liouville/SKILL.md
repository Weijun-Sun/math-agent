---
name: ode09-boundary-value-sturm-liouville
description: 常微分方程 ODE09 子领域。用于两点边值问题、Green 函数、Sturm-Liouville 理论、特征函数正交、自伴算子、Euler-Lagrange 变分。基于 8.12 实测校准。
---

# ODE09_边值问题与Sturm_Liouville

本子领域包含 5 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [Green函数构造](references/Green函数构造.md)
- [Sturm_Liouville与特征函数正交](references/Sturm_Liouville与特征函数正交.md)
- [边值问题可解性](references/边值问题可解性.md)
- [Euler_Lagrange与变分](references/Euler_Lagrange与变分.md)
- [自伴算子与对称性](references/自伴算子与对称性.md)

## 使用方式

先判断题目目标：构造 Green 函数、证特征函数正交、判边值可解性、推导 Euler-Lagrange。核心是**自伴算子 L**——它的对称性（Green 对称、特征函数正交）都源于自伴性。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| 特征函数正交 | SL 正交性 | verified 正确 |
| Green 函数 | Green 构造 | recovered 正确 |
| Green 对称性 | Green+自伴 | forced 部分对 |
| Euler-Lagrange | 变分 | recovered 正确 |
| 8.7批次 SL | SL | forced（λ_n 计算）|

**关键经验**：边值可解性题曾只给"存在唯一解"（空泛）；Green 对称性证明需用 Wronskian 与自伴性。见 [Green函数构造](references/Green函数构造.md) 与 [自伴算子与对称性](references/自伴算子与对称性.md)。
