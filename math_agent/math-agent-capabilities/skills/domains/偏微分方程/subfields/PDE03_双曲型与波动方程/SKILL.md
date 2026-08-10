---
name: pde03-hyperbolic-wave-equations
description: 偏微分方程 PDE03 子领域。用于双曲型方程与波动方程等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE03_双曲型与波动方程

本子领域包含 9 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [d'Alembert公式](references/d'Alembert公式.md)
- [左右行波分解](references/左右行波分解.md)
- [初始位移与初始速度的匹配](references/初始位移与初始速度的匹配.md)
- [有限区间分离变量法](references/有限区间分离变量法.md)
- [波动方程特征函数_Fourier级数展开](references/波动方程特征函数_Fourier级数展开.md)
- [半直线问题的奇偶延拓](references/半直线问题的奇偶延拓.md)
- [非齐次波动方程的模态展开](references/非齐次波动方程的模态展开.md)
- [受迫振动与共振项处理](references/受迫振动与共振项处理.md)
- [Riemann不变量](references/Riemann不变量.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
