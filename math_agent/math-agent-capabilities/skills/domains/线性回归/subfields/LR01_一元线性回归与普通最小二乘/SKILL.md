---
name: lr01-simple-linear-regression-ols
description: 线性回归 LR01 子领域。用于一元线性回归与普通最小二乘等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR01_一元线性回归与普通最小二乘

本子领域包含 6 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [残差平方和SSE最小化](references/残差平方和SSE最小化.md)
- [正规方程求解](references/正规方程求解.md)
- [斜率beta1的中心化和式公式](references/斜率beta1的中心化和式公式.md)
- [截距beta0等于ybar减beta1xbar](references/截距beta0等于ybar减beta1xbar.md)
- [中心化与标准化后的回归计算](references/中心化与标准化后的回归计算.md)
- [截距斜率及回归系数的实际解释](references/截距斜率及回归系数的实际解释.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
