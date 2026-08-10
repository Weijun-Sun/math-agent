---
name: si02-point-estimation-properties
description: 统计推断 SI02 子领域。用于点估计与估计量性质等题型；根据具体题目信号读取 references 中的方法文件。
---

# SI02_点估计与估计量性质

本子领域包含 9 个方法族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [似然函数与对数似然构造](references/似然函数与对数似然构造.md)
- [矩估计法](references/矩估计法.md)
- [最大似然估计_MLE](references/最大似然估计_MLE.md)
- [MLE的不变性原理](references/MLE的不变性原理.md)
- [无偏性与偏差计算](references/无偏性与偏差计算.md)
- [相合性判定](references/相合性判定.md)
- [均方误差_MSE计算与比较](references/均方误差_MSE计算与比较.md)
- [偏差_方差分解](references/偏差_方差分解.md)
- [估计量有效性比较](references/估计量有效性比较.md)

## 使用方式

先判断题目是描述统计、估计、区间、检验、非参数、ANOVA、渐近还是贝叶斯，再只加载主方法和必要辅助方法。输出时务必保留样本统计量、分布依据、自由度、拒绝域、区间或后验比这些可复核信息。
