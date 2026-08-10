---
name: si10-asymptotic-bootstrap-selection
description: 统计推断 SI10 子领域。用于渐近推断、重抽样与模型选择等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI10_渐近推断重抽样与模型选择

本子领域包含 5 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [MLE渐近正态性](references/MLE渐近正态性.md)
- [Fisher信息与渐近方差](references/Fisher信息与渐近方差.md)
- [Wilks似然比渐近卡方理论](references/Wilks似然比渐近卡方理论.md)
- [Bootstrap重抽样与标准误估计](references/Bootstrap重抽样与标准误估计.md)
- [AIC信息准则模型选择](references/AIC信息准则模型选择.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
