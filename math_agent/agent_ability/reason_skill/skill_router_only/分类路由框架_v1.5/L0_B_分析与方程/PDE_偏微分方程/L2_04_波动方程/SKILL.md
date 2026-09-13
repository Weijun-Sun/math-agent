# 波动方程 (PDE04)

> L1 域：PDE_偏微分方程 | 教材单元：波动方程

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：能量方法(唯一性/稳定性), d'Alembert公式, 特征锥, 分离变量法, Neumann/Dirichlet边界
- **边界声明**：一阶方程的波传播理论归入 PDE01/PDE02；热方程与抛物型问题归入 PDE05/PDE06。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：能量积分 E(t)=1/2∫(w_t²+w_x²)dx 与 E'(t)=0, d'Alembert 公式 u=F(x-ct)+G(x+ct), 特征锥与依赖区域, 分离变量法 Fourier 级数, 边界项分部积分
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：能量方法中边界项 [w_x w_t]₀¹ 忘记处理（Neumann 边界 w_x=0 才为零）
- ❌ **陷阱**：d'Alembert 公式只适用于无界 Cauchy 问题，有界区间须用反射/分离变量
- ❌ **陷阱**：能量 E(t)=E(0) 推 w_t=w_x=0 后忘记用 w(x,0)=0 定常数
- ❌ **陷阱**：非齐次方程/边界时把 w=u₁-u₂ 的方程误写为齐次

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`能量方法证明唯一性与稳定性.md`](references/能量方法证明唯一性与稳定性.md) | 能量积分+分部积分 | 解唯一性、能量守恒、Neumann边界 |
| [`dAlembert公式与特征锥解法.md`](references/dAlembert公式与特征锥解法.md) | 特征线坐标化 | 无界Cauchy问题、行波分解 |
| [`分离变量法求解有界区间波动.md`](references/分离变量法求解有界区间波动.md) | 变量分离+Fourier级数 | 有界弦振动、Dirichlet/Neumann谱 |


## 三、实战技能卡列表 (References)
- [dAlembert公式与特征锥解法](references/dAlembert公式与特征锥解法.md)
- [分离变量法求解有界区间波动](references/分离变量法求解有界区间波动.md)
- [能量方法证明唯一性与稳定性](references/能量方法证明唯一性与稳定性.md)
