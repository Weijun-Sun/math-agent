---
name: ode03-laplace-and-constant-coefficient
description: 常微分方程 ODE03 子领域。用于 Laplace 变换、含初值的线性方程、部分分式分解与逆变换、周期驱动与谐振、复数域求解。基于 8.12 实测校准。
---

# ODE03_Laplace变换与常系数线性方程

本子领域包含 5 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [Laplace变换求解初值问题](references/Laplace变换求解初值问题.md)
- [部分分式分解与逆变换](references/部分分式分解与逆变换.md)
- [周期驱动与谐振](references/周期驱动与谐振.md)
- [Laplace像函数求原函数](references/Laplace像函数求原函数.md)

## 使用方式

先判断题目目标：给初值的线性方程用 Laplace；给像函数 F(s) 求 f(t) 用逆变换；周期/方波驱动用级数或谐振分析。**Laplace 的初值项代入是最易错处**。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| y''+2y'+10y=0, y(0)=0,y'(0)=6 | Laplace | recovered 正确 |
| y''+4y=sin t, y(0)=1,y'(0)=0 | Laplace+部分分式 | forced 答案错（分解反复错）|
| F(s)=2s/((s+1)(s²+2s+5)) | 逆变换 | forced 系数错 |
| 谐振/方波/Laplace像 | 周期驱动 | forced 部分对 |
| 方波驱动谐振周期解 | 谐振分析 | verified 正确 |

**关键经验**：含初值的 Y(s) 部分分式分解曾连续 4 轮算错（s³ 系数、常数项方程组列错）。见 [Laplace变换求解初值问题](references/Laplace变换求解初值问题.md) 与 [部分分式分解与逆变换](references/部分分式分解与逆变换.md) 的"报错纠错"板块。
