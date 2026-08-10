---
name: si07-categorical-contingency-gof
description: 统计推断 SI07 子领域。用于分类数据、列联表与拟合优度检验等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI07_分类数据列联表与拟合优度

本子领域包含 6 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [列联表构造与期望频数计算](references/列联表构造与期望频数计算.md)
- [Pearson卡方独立性检验](references/Pearson卡方独立性检验.md)
- [卡方拟合优度检验](references/卡方拟合优度检验.md)
- [离散分布似然比_G检验](references/离散分布似然比_G检验.md)
- [优势比_Odds_Ratio与条件比例估计](references/优势比_Odds_Ratio与条件比例估计.md)
- [连续数据二分化后的列联表检验](references/连续数据二分化后的列联表检验.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
