---
name: si05-hypothesis-testing-optimal
description: 统计推断 SI05 子领域。用于假设检验基本理论与最优检验等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI05_假设检验基本理论与最优检验

本子领域包含 9 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [原假设备择假设与单双侧检验构造](references/原假设备择假设与单双侧检验构造.md)
- [检验统计量与零假设分布](references/检验统计量与零假设分布.md)
- [显著性水平与拒绝域](references/显著性水平与拒绝域.md)
- [p值计算与解释](references/p值计算与解释.md)
- [第一类第二类错误](references/第一类第二类错误.md)
- [功效函数与检验功效](references/功效函数与检验功效.md)
- [Neyman_Pearson与最强检验](references/Neyman_Pearson与最强检验.md)
- [UMP及似然比_GLRT检验](references/UMP及似然比_GLRT检验.md)
- [由alpha_beta反求样本量](references/由alpha_beta反求样本量.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
