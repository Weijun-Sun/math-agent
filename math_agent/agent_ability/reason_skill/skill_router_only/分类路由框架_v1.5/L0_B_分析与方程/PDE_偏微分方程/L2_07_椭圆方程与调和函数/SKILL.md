# 椭圆方程与调和函数 (PDE07)

> L1 域：PDE_偏微分方程 | 教材单元：椭圆方程与调和函数

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：调和函数, 平均值性质, Poisson积分公式, 最大模原理, Liouville定理, Laplace/Poisson方程
- **边界声明**：基本解与Green函数归入 PDE08；极值原理与弱解理论归入 PDE09。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：平均值性质(球面/球体), 最大模原理与唯一性, Poisson 积分公式, 调和函数的解析性与Liouville定理, 分离变量(极坐标/球谐)
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：平均值性质方向混淆——调和函数的值 = 球面平均，反过来"处处满足球面平均 ⟹ 调和"成立但需连续性
- ❌ **陷阱**：最大模原理中开区域内部与边界分开讨论（内部取模最大 ⟹ 常数）
- ❌ **陷阱**：Poisson 公式只适用于球上 Dirichlet 问题，一般区域需 Green 函数
- ❌ **陷阱**：Liouville 定理要求全平面有界调和——仅局部有界不成立

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`调和函数平均值性质与极值原理.md`](references/调和函数平均值性质与极值原理.md) | 平均值性质+最大模 | 调和函数刻画、极值原理 |
| [`Poisson积分公式与Dirichlet问题.md`](references/Poisson积分公式与Dirichlet问题.md) | 球上Poisson公式 | 球内调和、边界值恢复 |
| [`Liouville定理与增长估计.md`](references/Liouville定理与增长估计.md) | 有界性/增长估计 | 全空间调和、多项式增长 |


## 三、实战技能卡列表 (References)
- [Liouville定理与增长估计](references/Liouville定理与增长估计.md)
- [Poisson积分公式与Dirichlet问题](references/Poisson积分公式与Dirichlet问题.md)
- [调和函数平均值性质与极值原理](references/调和函数平均值性质与极值原理.md)
