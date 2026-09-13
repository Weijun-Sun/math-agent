# 数值微分与数值积分调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`NU_数值分析`
- **二级子域名称**：`数值微分与数值积分`
- **教材对应单元**：`数值微积分`
- **核心关键词**：数值分析, 数值微分, 差商, 数值积分, Newton-Cotes, 梯形公式, Simpson, 复合求积, Gauss求积, Romberg外推

## 二、基础通法清单 (Base Methods)
- **差商公式与数值微分截断误差**
- **Newton-Cotes 求积公式（梯形/Simpson）**
- **复合求积公式与误差估计**
- **Gauss-Legendre 求积（高代数精度）**
- **Romberg 外推与 Richardson 外推**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 数值微分步长过小导致舍入误差主导，存在最优步长 $h^*$；
- 把代数精度与收敛阶混为一谈；
- Gauss 求积节点权定义在 $[-1,1]$，用于一般区间必须先线性变换；
- Romberg 外推表构造时外推因子 $4^k$ 指数记错。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`数值微分与差商误差.md`](references/数值微分与差商误差.md) | 向前/中心差商、截断误差、最优步长 | 差商、数值微分、中心差分 f(x+h)-f(x-h)/2h、最优步长 |
| [`Newton-Cotes与复合求积公式.md`](references/Newton-Cotes与复合求积公式.md) | 梯形公式、Simpson 公式、复合求积与代数精度 | 梯形公式 (b-a)/2[f(a)+f(b)]、Simpson、复合求积、代数精度 |
| [`Gauss求积与Romberg外推.md`](references/Gauss求积与Romberg外推.md) | Gauss-Legendre 求积、Romberg 外推、Richardson 外推 | Gauss-Legendre 节点权、代数精度 2n-1、Romberg 表、Richardson 外推 |


## 三、实战技能卡列表 (References)
- [Gauss求积与Romberg外推](references/Gauss求积与Romberg外推.md)
- [Newton-Cotes与复合求积公式](references/Newton-Cotes与复合求积公式.md)
- [数值微分与差商误差](references/数值微分与差商误差.md)
- [数值微分与数值积分核心定理与标准化推导](references/数值微分与数值积分核心定理与标准化推导.md)
