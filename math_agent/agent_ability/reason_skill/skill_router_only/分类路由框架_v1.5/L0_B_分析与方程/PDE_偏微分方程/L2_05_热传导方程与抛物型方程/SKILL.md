# 热传导方程与抛物型方程 (PDE05)

> L1 域：PDE_偏微分方程 | 教材单元：抛物型偏微分方程

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：Gauss热核, 初值问题公式, 极值原理, Duhamel原理, 能量积分与L2衰减
- **边界声明**：热方程基本解的深入性质（光滑化、传播速度）归入 PDE06；椭圆方程与调和函数归入 PDE07。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：Gauss热核 Φ(x,t), 初值问题卷积公式, 最大值原理, Duhamel 原理叠加非齐次项, 能量积分 E'(t) = -∫|∇u|² 与 L2 衰减
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：初值问题公式的卷积是空间卷积（$\Phi * g$），时间方向不卷积
- ❌ **陷阱**：Duhamel 原理的积分核须用 $u(x,t) = \int_0^t \Phi(\cdot, t-s) * f(\cdot, s)\, ds$，$t - s$ 而非 $s$
- ❌ **陷阱**：能量衰减中分部积分边界项（Dirichlet 为 0，Neumann 需检查）
- ❌ **陷阱**：极值原理要求有界区域，无界区域需增长条件

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`热方程基本解Gauss积分公式与极值原理.md`](references/热方程基本解Gauss积分公式与极值原理.md) | 热核卷积+最大值原理 | 初值问题公式、极值原理应用 |
| [`Duhamel原理与非齐次热问题.md`](references/Duhamel原理与非齐次热问题.md) | Duhamel叠加 | 非齐次方程/边界、源项积分 |
| [`能量积分与L2指数衰减.md`](references/能量积分与L2指数衰减.md) | 能量法+Poincaré | L2范数衰减、能量耗散率 |


## 三、实战技能卡列表 (References)
- [Duhamel原理与非齐次热问题](references/Duhamel原理与非齐次热问题.md)
- [热方程基本解Gauss积分公式与极值原理](references/热方程基本解Gauss积分公式与极值原理.md)
- [能量积分与L2指数衰减](references/能量积分与L2指数衰减.md)
