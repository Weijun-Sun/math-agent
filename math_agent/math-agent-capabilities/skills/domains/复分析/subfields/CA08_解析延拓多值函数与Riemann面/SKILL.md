---
name: ca08-analytic-continuation-riemann-surfaces
description: 复分析 CA08 子领域。用于解析延拓、路径延拓、Schwarz反射、Log多值、根式多值、支点、支割线、单值分支、Riemann面与自然边界等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA08_解析延拓多值函数与Riemann面

本子领域包含 10 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [解析延拓与延拓唯一性](references/解析延拓与延拓唯一性.md)
- [沿路径解析延拓](references/沿路径解析延拓.md)
- [Schwarz反射原理](references/Schwarz反射原理.md)
- [Log多值结构](references/Log多值结构.md)
- [n次根多值结构](references/n次根多值结构.md)
- [支点判定](references/支点判定.md)
- [支割线选择](references/支割线选择.md)
- [单值全纯分支构造](references/单值全纯分支构造.md)
- [Riemann面与覆盖结构](references/Riemann面与覆盖结构.md)
- [自然边界判定](references/自然边界判定.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。