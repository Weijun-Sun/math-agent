---
name: pde04-parabolic-heat-equations
description: 偏微分方程 PDE04 子领域。用于抛物型方程与热方程等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE04_抛物型与热方程

本子领域包含 10 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [热方程分离变量法](references/热方程分离变量法.md)
- [空间Sturm_Liouville特征值问题](references/空间Sturm_Liouville特征值问题.md)
- [Fourier正弦级数展开](references/Fourier正弦级数展开.md)
- [Fourier余弦级数展开](references/Fourier余弦级数展开.md)
- [由初值投影求特征系数](references/由初值投影求特征系数.md)
- [非齐次边界条件齐次化](references/非齐次边界条件齐次化.md)
- [稳态解加瞬态解分解](references/稳态解加瞬态解分解.md)
- [非齐次源项的特征函数展开](references/非齐次源项的特征函数展开.md)
- [Duhamel原理](references/Duhamel原理.md)
- [长期行为与主特征模态分析](references/长期行为与主特征模态分析.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
