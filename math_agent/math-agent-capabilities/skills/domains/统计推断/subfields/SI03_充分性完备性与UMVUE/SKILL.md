---
name: si03-sufficiency-completeness-umvue
description: 统计推断 SI03 子领域。用于充分性、完备性与 UMVUE等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI03_充分性完备性与UMVUE

本子领域包含 6 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [Fisher_Neyman因子分解定理](references/Fisher_Neyman因子分解定理.md)
- [充分统计量求解](references/充分统计量求解.md)
- [指数族与自然统计量识别](references/指数族与自然统计量识别.md)
- [完备性判定与证明](references/完备性判定与证明.md)
- [充分完备统计量构造](references/充分完备统计量构造.md)
- [UMVUE构造与证明](references/UMVUE构造与证明.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
