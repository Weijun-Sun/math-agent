---
name: ode05-existence-uniqueness-comparison
description: 常微分方程 ODE05 子领域。用于 Picard-Lindelöf、Lipschitz、最大存在区间、比较定理、零点个数与符号、渐近行为证明。基于 8.12 实测校准。
---

# ODE05_存在唯一性与比较定理

本子领域包含 5 个方法族，对应实测题目见下文。具体方法文件名不加编号前缀。

## 方法文件

- [Picard_Lindelof定理与存在唯一性](references/Picard_Lindelof定理与存在唯一性.md)
- [Lipschitz与比较不等式](references/Lipschitz与比较不等式.md)
- [零点与极值比较](references/零点与极值比较.md)
- [渐近行为与极限](references/渐近行为与极限.md)
- [最大值原理与振荡](references/最大值原理与振荡.md)

## 使用方式

先判断题目目标：证存在唯一、证零点个数、证极限、证不等式。这类题的核心是**比较思想**——把复杂的 f 与简单的比较函数比较，借用比较函数的性质。

## 实测覆盖

| 题目 | 类型 | 结果 |
|------|------|------|
| Picard-Lindelöf | 存在唯一性 | recovered/forced 正确 |
| y''=-(1+√x)y 零点 | 零点比较 | forced 部分对（下界错）|
| f'=(x²-f²)/(x²(f²+1)) 极限 | 渐近行为 | forced 正确 |
| f+6f'+12f''+8f''' 零点 | 链式法则+零点 | recovered |
| (f')²<2Lf / lim f=0 | 比较/能量 | verified/forced |

**关键经验**：零点下界题易错（曾给出 π/4，正确 π/(2√3)），比较函数选取不当。见 [零点与极值比较](references/零点与极值比较.md) 报错纠错。
