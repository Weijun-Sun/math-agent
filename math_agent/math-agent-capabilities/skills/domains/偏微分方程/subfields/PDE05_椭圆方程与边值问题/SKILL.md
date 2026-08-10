---
name: pde05-elliptic-laplace-poisson-bvp
description: 偏微分方程 PDE05 子领域。用于椭圆型方程与 Laplace-Poisson 边值问题等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE05_椭圆方程与边值问题

本子领域包含 8 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [矩形域分离变量法](references/矩形域分离变量法.md)
- [边界数据Fourier展开](references/边界数据Fourier展开.md)
- [圆盘极坐标分离变量法](references/圆盘极坐标分离变量法.md)
- [调和模态r^n_cos_nθ_sin_nθ](references/调和模态r^n_cos_nθ_sin_nθ.md)
- [Poisson方程特征函数展开](references/Poisson方程特征函数展开.md)
- [Dirichlet边值问题求解](references/Dirichlet边值问题求解.md)
- [Neumann问题相容条件](references/Neumann问题相容条件.md)
- [Neumann解的常数不唯一性](references/Neumann解的常数不唯一性.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
