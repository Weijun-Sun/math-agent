---
name: ca04-series-singularities
description: 复分析 CA04 子领域。用于幂级数收敛半径、Taylor展开、几何级数变形、Laurent展开、不同圆环展开、主部、可去奇点、极点、本性奇点等题型；根据具体题目信号读取 references 中的方法文件。
---

# CA04_级数展开与孤立奇点

本子领域包含 9 个方法族。具体方法文件名不加 M01_ 等编号前缀。

## 方法文件

- [幂级数收敛半径](references/幂级数收敛半径.md)
- [Taylor展开](references/Taylor展开.md)
- [几何级数变形展开](references/几何级数变形展开.md)
- [Laurent展开](references/Laurent展开.md)
- [按不同圆环分别展开](references/按不同圆环分别展开.md)
- [主部与解析部分识别](references/主部与解析部分识别.md)
- [可去奇点判定](references/可去奇点判定.md)
- [极点及阶数判定](references/极点及阶数判定.md)
- [本性奇点判定](references/本性奇点判定.md)

## 使用方式

先根据题目关键词、公式结构和目标选择一个主方法；若题目跨多个方法，只加载主方法和一个最相关的辅助方法。输出时保留关键合法性条件，例如全纯区域、路径位置、收敛圆环、分支选择、边界估计或唯一性条件。