---
name: lr02-multiple-linear-regression-matrix
description: 线性回归 LR02 子领域。用于多元线性回归与矩阵表示等题型；根据具体题目信号读取 references 中的方法文件。
---

# LR02_多元线性回归与矩阵表示

本子领域包含 6 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [矩阵模型Y等于Xbeta加epsilon](references/矩阵模型Y等于Xbeta加epsilon.md)
- [矩阵正规方程XTXbeta等于XTY](references/矩阵正规方程XTXbeta等于XTY.md)
- [OLS矩阵解beta_hat等于XTX逆XTY](references/OLS矩阵解beta_hat等于XTX逆XTY.md)
- [Hat矩阵H等于X(XTX)逆X转置](references/Hat矩阵H等于X(XTX)逆X转置.md)
- [拟合值Yhat等于HY及其协方差](references/拟合值Yhat等于HY及其协方差.md)
- [多元回归的点预测](references/多元回归的点预测.md)

## 使用方式

先判断题目是拟合、解释、预测、区间推断、变换建模、异方差修正、分类变量编码还是变量选择，再只加载主方法和必要辅助方法。
