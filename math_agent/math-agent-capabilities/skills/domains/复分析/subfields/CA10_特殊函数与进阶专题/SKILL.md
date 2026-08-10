---
name: ca10-special-functions-advanced
description: 复分析 CA10 子领域。用于Gamma函数、椭圆函数、Phragmen-Lindelof、Hartogs延拓、多复变与复Monge-Ampere基础等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA10_特殊函数与进阶专题

本子领域包含 6 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [Gamma函数积分表示与递推](references/Gamma函数积分表示与递推.md)
- [Gamma函数解析延拓](references/Gamma函数解析延拓.md)
- [Weierstrass_wp与椭圆函数](references/Weierstrass_wp与椭圆函数.md)
- [Phragmen_Lindelof增长原理](references/Phragmen_Lindelof增长原理.md)
- [Hartogs延拓](references/Hartogs延拓.md)
- [多复变与复Monge_Ampere基础](references/多复变与复Monge_Ampere基础.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。