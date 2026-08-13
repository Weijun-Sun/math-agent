---
name: ode04-linear-systems-and-matrix
description: 常微分方程 ODE04 子领域。用于线性微分方程组、基本解矩阵、常数变易、矩阵指数、Floquet 定理、相流与 Liouville 定理、线性相关判定。基于 8.12 实测校准。
---

# ODE04_线性微分方程组与矩阵理论

本子领域包含 5 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [基本解矩阵与常数变易](references/基本解矩阵与常数变易.md)
- [Floquet定理](references/Floquet定理.md)
- [相流与Liouville定理](references/相流与Liouville定理.md)
- [线性相关性与Wronskian](references/线性相关性与Wronskian.md)
- [矩阵指数](references/矩阵指数.md)

## 使用方式

先判断题目目标：解线性系统、证非齐次通解公式、证 Floquet 分解、证相流保持体积、判线性相关性。核心工具是**基本解矩阵 Φ(t)**——它的性质（可逆、满足矩阵微分方程）是整套理论的支柱。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| 非齐次通解常数变易 | 常数变易公式 | recovered 正确 |
| A 负实部 + h 有界，证唯一有界解 | 常数变易 + 有界性 | recovered 正确 |
| Floquet 定理证明 | Floquet | verified / verified |
| Liouville 定理相流体积 | 散度 + 输运 | recovered/verified |
| 解趋于 0 判线性相关 | Wronskian 判定 | verified |
| Floquet 8.7批次 | Floquet | forced（部分对）|

**关键经验**：Floquet 证明的 plan_review 曾因"矩阵对数存在性未证明"和"sanity_check 变独立子问题"被拒——证明 Floquet 时要先证 M 可逆 + 对数存在。见 [Floquet定理](references/Floquet定理.md) 报错纠错。
