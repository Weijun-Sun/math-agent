---
name: fa06-compact-fredholm
description: 泛函分析 FA06 子领域。用于紧算子判定、Arzela-Ascoli、对角/加权移位算子、伴随紧、Fredholm 二择一、紧自伴算子。基于 8.12 实测校准。
---

# FA06_紧算子与Fredholm理论

本子领域包含 4 个方法族。具体方法文件名不加编号前缀。

## 方法文件

- [紧算子判定](references/紧算子判定.md)
- [伴随与紧性](references/伴随与紧性.md)
- [Fredholm二择一](references/Fredholm二择一.md)
- [紧自伴算子](references/紧自伴算子.md)

## 使用方式

先判断题目目标：证算子紧、证伴随紧、证 Fredholm 二择一、证紧自伴谱定理。**紧性判定用有限秩逼近/Arzela-Ascoli/对角线趋于 0**；Fredholm 用 Riesz 引理（紧算子近似有限维）。

## 实测覆盖

| 题目类型 | 结果 |
|----------|------|
| Volterra 紧 + 无特征值 | verified/recovered 正确 |
| 对角算子紧 ⟺ a_n→0 | recovered 正确 |
| 加权移位 W 紧 + 无特征值 | recovered 正确 |
| 伴随 A^* 紧（A 紧）| forced 正确 |
| T^*T 紧 ⟹ T 紧 | verified 正确 |
| Fredholm 二择一 | verified/recovered 正确 |

**关键经验**：紧算子判定三工具（有限秩逼近/Arzela-Ascoli/对角线），方法选对就顺。见 [紧算子判定](references/紧算子判定.md) 报错纠错。
