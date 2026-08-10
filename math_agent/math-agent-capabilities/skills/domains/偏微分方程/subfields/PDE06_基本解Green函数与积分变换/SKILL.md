---
name: pde06-fundamental-solutions-green-transforms
description: 偏微分方程 PDE06 子领域。用于基本解、Green 函数与积分变换等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE06_基本解Green函数与积分变换

本子领域包含 10 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [空间Fourier变换降维](references/空间Fourier变换降维.md)
- [频域ODE求解](references/频域ODE求解.md)
- [Fourier逆变换](references/Fourier逆变换.md)
- [热方程高斯基本解构造](references/热方程高斯基本解构造.md)
- [热核与初值卷积](references/热核与初值卷积.md)
- [高斯初值卷积计算](references/高斯初值卷积计算.md)
- [Laplace算子的基本解](references/Laplace算子的基本解.md)
- [Green函数构造](references/Green函数构造.md)
- [镜像法构造Green函数](references/镜像法构造Green函数.md)
- [Green表示_Duhamel卷积表示](references/Green表示_Duhamel卷积表示.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
