# 基本解Green函数与积分变换 (PDE08)

> L1 域：PDE_偏微分方程 | 教材单元：基本解Green函数与积分变换

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：基本解(Laplace/热/波动), Green函数构造, Fourier变换法求解, 半平面/球上Green函数
- **边界声明**：调和函数的平均值性质与Poisson公式归入 PDE07；弱解与变分方法归入 PDE09。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：Laplace基本解 Φ(x)=c_n|x|^{2-n}, 镜像法构造Green函数, 积分表示 u(x)=∫G f, Fourier变换把微分算子变乘法, 卷积定理
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：Green 函数 = 基本解 + 调和修正，修正项必须满足边界条件（Dirichlet 时 $G|_{\partial\Omega} = 0$）
- ❌ **陷阱**：$n = 2$ 时 Laplace 基本解是 $\frac{1}{2\pi}\ln\frac{1}{|x|}$，与 $n \ge 3$ 的 $|x|^{2-n}$ 不同（对数型）
- ❌ **陷阱**：Fourier 变换法要求函数足够可积/衰减，广义函数框架才可一般化
- ❌ **陷阱**：镜像法在非对称区域不适用（需法向反射对称）

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`基本解与Green函数方法.md`](references/基本解与Green函数方法.md) | 基本解+积分表示 | Laplace/Poisson 积分表示、Green恒等式 |
| [`Fourier变换法求解PDE.md`](references/Fourier变换法求解PDE.md) | 变换化乘法 | 热/波动/Laplace 的变换求解 |
| [`特殊区域Green函数构造.md`](references/特殊区域Green函数构造.md) | 镜像法与级数 | 半空间/球/圆上 Green 函数 |


## 三、实战技能卡列表 (References)
- [Fourier变换法求解PDE](references/Fourier变换法求解PDE.md)
- [基本解与Green函数方法](references/基本解与Green函数方法.md)
- [特殊区域Green函数构造](references/特殊区域Green函数构造.md)
