---
name: fa08-classical-spaces-integral-ops
description: 泛函分析 FA08 子领域。用于 C/K/Lp/c0 空间性质、积分算子、Volterra 算子、同构构造、Lp 对偶。基于 8.12 实测校准。
---

# FA08_经典空间与积分算子

本子领域包含 4 个方法族。具体方法文件名不加编号前缀。

## 方法文件

- [Volterra与积分算子](references/Volterra与积分算子.md)
- [经典空间与同构](references/经典空间与同构.md)
- [Lp对偶与Riesz表示](references/Lp对偶与Riesz表示.md)
- [算子同构构造](references/算子同构构造.md)

## 使用方式

先判断题目目标：证积分算子紧/同构、证空间性质、Lp 对偶、构造同构。**Volterra 用 Arzela-Ascoli + 幂零性质**；同构构造用逆算子的 Neumann 级数。

## 实测覆盖

| 题目类型 | 结果 |
|----------|------|
| K 连续积分算子 Tf=∫Kf，T(B) 相对紧 | verified 正确 |
| Volterra 紧 + 无特征值 | recovered/verified 正确 |
| T=I+V 同构（V Volterra）| forced 正确 |
| Lp 对偶 Riesz 表示 | forced 正确 |
| f≥0 ⟺ 范数不等式 | recovered 正确 |

**关键经验**：T=I+V 同构用 `T^{-1}=Σ(-1)ⁿVⁿ`（V 幂零/紧谱半径 0）。见 [算子同构构造](references/算子同构构造.md)。
