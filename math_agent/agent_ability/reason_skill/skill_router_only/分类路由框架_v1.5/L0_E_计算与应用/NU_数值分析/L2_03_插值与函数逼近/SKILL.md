# 插值与函数逼近调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`NU_数值分析`
- **二级子域名称**：`插值与函数逼近`
- **教材对应单元**：`插值法与函数逼近`
- **核心关键词**：数值分析, 插值, Lagrange, Newton插值, 插值余项, Hermite插值, 样条, Chebyshev, 最佳一致逼近, Runge现象

## 二、基础通法清单 (Base Methods)
- **Lagrange 插值与 Newton 差商插值**
- **插值余项与 Runge 现象分析**
- **Hermite 插值（含导数值）**
- **分段三次样条插值（三弯矩方程）**
- **Chebyshev 多项式与最佳一致逼近**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 等距节点下高次多项式插值产生 Runge 现象（端点震荡）；
- 插值余项中的 ξ 依赖 x，估计误差时只能用 $M_{n+1}$ 上界，不能当常数移出；
- 混淆 Lagrange 基函数与 Newton 差商的适用场景；
- 样条三弯矩方程端点条件（自然/固定/周期）选错导致结果失真。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Lagrange与Newton插值余项.md`](references/Lagrange与Newton插值余项.md) | Lagrange 插值、Newton 差商、插值余项与误差界 | Lagrange 基函数 l_i(x)、差商 f[x0..xn]、余项 R_n(x)=f^{(n+1)}(ξ)/(n+1)! Π(x-x_i) |
| [`Hermite插值与分段样条.md`](references/Hermite插值与分段样条.md) | Hermite 插值、三次样条、三弯矩方程 | Hermite 基函数、导数值匹配、样条 S(x) C^2、三弯矩方程 |
| [`最佳一致逼近与Chebyshev多项式.md`](references/最佳一致逼近与Chebyshev多项式.md) | Chebyshev 多项式、极小性质、最佳一致逼近 | T_n(x)=cos(n arccos x)、交错点组、最优节点、Chebyshev 定理 |


## 三、实战技能卡列表 (References)
- [Hermite插值与分段样条](references/Hermite插值与分段样条.md)
- [Lagrange与Newton插值余项](references/Lagrange与Newton插值余项.md)
- [插值与函数逼近核心定理与标准化推导](references/插值与函数逼近核心定理与标准化推导.md)
- [最佳一致逼近与Chebyshev多项式](references/最佳一致逼近与Chebyshev多项式.md)
