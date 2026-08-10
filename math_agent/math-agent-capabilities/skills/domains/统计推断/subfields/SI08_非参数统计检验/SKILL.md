---
name: si08-nonparametric-tests
description: 统计推断 SI08 子领域。用于非参数统计检验等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI08_非参数统计检验

本子领域包含 3 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [符号检验](references/符号检验.md)
- [配对符号检验](references/配对符号检验.md)
- [Wilcoxon秩和_Mann_Whitney检验](references/Wilcoxon秩和_Mann_Whitney检验.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
