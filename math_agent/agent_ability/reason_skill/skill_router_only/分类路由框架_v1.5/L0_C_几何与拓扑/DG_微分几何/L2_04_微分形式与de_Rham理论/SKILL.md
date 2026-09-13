# 微分形式与de_Rham理论调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`DG_微分几何`
- **二级子域名称**：`微分形式与de_Rham理论`
- **教材对应单元**：`微分形式与外微分`
- **核心关键词**：微分形式, 外微分, 楔积, de Rham, 上同调, Poincare引理, 闭形式, 恰当形式, Stokes定理, 拉回

## 二、基础通法清单 (Base Methods)
- **楔积与外微分 d 运算(反对称与Leibniz规则)**
- **d²=0 与闭形式/恰当形式判定**
- **Poincare引理(可缩区域闭必恰当)**
- **de Rham上同调维数计算**
- **Stokes定理与积分计算**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 楔积反对称 $\alpha\wedge\beta=(-1)^{pq}\beta\wedge\alpha$，交换次序忘符号导致 $dx\wedge dy$ 与 $dy\wedge dx$ 混号；
- 闭形式（$d\alpha=0$）未必恰当，$S^1$ 上 $d\theta$ 是闭不恰当的典型反例，只有可缩区域才有 Poincaré 引理；
- Stokes 定理的边界定向是诱导定向，$\partial\partial M=0$，无边界流形上 $\int d\omega=0$；
- $d(fg)$ 与 $d(\alpha\wedge\beta)$ 的 Leibniz 规则符号不同，$p$-形式前的 $(-1)^p$ 容易遗漏。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`外微分与楔积基本运算.md`](references/外微分与楔积基本运算.md) | 楔积与外微分 d 的计算规则 | 外微分、楔积、d(α∧β)=dα∧β+(−1)^p α∧dβ、d²=0、拉回 |
| [`de_Rham上同调与Poincare引理.md`](references/de_Rham上同调与Poincare引理.md) | 闭/恰当形式与上同调维数 | 闭形式、恰当形式、Poincare 引理、de Rham 上同调、H^1(S^1)=R |
| [`流形上的Stokes定理.md`](references/流形上的Stokes定理.md) | Stokes 定理与积分 | Stokes 定理、格林公式、散度定理、边界定向、∫dω=∫_∂M ω |


## 三、实战技能卡列表 (References)
- [de_Rham上同调与Poincare引理](references/de_Rham上同调与Poincare引理.md)
- [外微分与楔积基本运算](references/外微分与楔积基本运算.md)
- [微分形式与de_Rham理论核心定理与标准化推导](references/微分形式与de_Rham理论核心定理与标准化推导.md)
- [流形上的Stokes定理](references/流形上的Stokes定理.md)
