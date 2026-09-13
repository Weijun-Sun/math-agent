# 解析函数与Cauchy积分理论调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`CA_复分析`
- **二级子域名称**：`解析函数与Cauchy积分理论`
- **教材对应单元**：`解析函数与Cauchy积分理论`
- **核心关键词**：解析函数与Cauchy积分理论, 复分析

## 二、基础通法清单 (Base Methods)
- **标准理论推导**
- **特征分解与变换**
- **反例与构造法**
- **渐近与极值分析**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查定义域、充要条件与收敛性边界前提；
- 避免混淆充分条件与必要条件；
- 涉及极限、导数、积分交换次序时必须验证一致收敛或可积条件。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Cauchy-Riemann条件与解析函数判别.md`](references/Cauchy-Riemann条件与解析函数判别.md) | CR条件与解析函数判别 | 分离实虚部 u,v 后验证 u_x=v_y 与 u_y=-v_x、由 u 求调和共轭 v、极坐标 CR 方程 u_r=(1/r)v_θ |
| [`Cauchy积分公式与高阶导数及模估计.md`](references/Cauchy积分公式与高阶导数及模估计.md) | Cauchy积分公式与高阶导数及模估计 | 围道积分 ∮ f(z)/(z-a)^n dz、高阶导数 f^(n)(a)=n!/2πi∮f/(z-a)^(n+1)、由圆周模界 |f|≤M 估计 |f^(n)(a)|≤n!M/R^n |
| [`Liouville定理与代数基本定理.md`](references/Liouville定理与代数基本定理.md) | Liouville定理与代数基本定理 | 有界整函数为常数、增长版 |f|≤A+B|z|^k 推出多项式、代数基本定理用 1/p 反证、lim f(z)/z^m=0 推线性 |
| [`Morera定理与全纯判据.md`](references/Morera定理与全纯判据.md) | Morera定理与全纯判据 | 连续函数沿任意闭合曲线积分为 0 推全纯、局部原函数构造 F(z)=∫f、由 F'=f 反推 f 全纯 |


## 三、实战技能卡列表 (References)
- [Cauchy-Riemann条件与解析函数判别](references/Cauchy-Riemann条件与解析函数判别.md)
- [Cauchy积分公式与高阶导数及模估计](references/Cauchy积分公式与高阶导数及模估计.md)
- [Liouville定理与代数基本定理](references/Liouville定理与代数基本定理.md)
- [Morera定理与全纯判据](references/Morera定理与全纯判据.md)
- [解析函数与Cauchy积分理论核心定理与标准化推导](references/解析函数与Cauchy积分理论核心定理与标准化推导.md)
