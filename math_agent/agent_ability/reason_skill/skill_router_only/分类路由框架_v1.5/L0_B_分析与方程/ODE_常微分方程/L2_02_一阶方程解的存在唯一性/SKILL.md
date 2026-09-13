# 一阶方程解的存在唯一性调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`ODE_常微分方程`
- **二级子域名称**：`一阶方程解的存在唯一性`
- **教材对应单元**：`解的存在唯一性理论`
- **核心关键词**：常微分方程, 存在唯一性, Picard迭代, Lipschitz条件, Peano定理, Osgood条件, 连续依赖性, 解的延拓

## 二、基础通法清单 (Base Methods)
- **Picard-Lindelof逐次逼近法**
- **Lipschitz条件与唯一性判别**
- **Peano存在性定理(无唯一性)**
- **Osgood唯一性条件**
- **解对初值与参数的连续依赖与可微性**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 严密检查存在唯一性 Lipschitz 条件与 Picard 迭代收敛半径；
- Rouche 定理与共形映射定向边界严格小于与开映射原则；
- Lyapunov 函数正定与全导数严格负定判定时警惕临界零特征值。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Picard迭代与Lipschitz唯一性定理及解的延拓.md`](references/Picard迭代与Lipschitz唯一性定理及解的延拓.md) | Picard迭代与Lipschitz唯一性定理及解的延拓 | Picard 逐次逼近序列 y_{n+1}(x) = y_0 + int_{x_0}^x f(t, y_n(t)) dt、Lipschitz 条件 |f(x, y_1) - f(x, y_2)| <= L |y_1 - y_2| 保证唯一性 |


## 三、实战技能卡列表 (References)
- [Picard迭代与Lipschitz唯一性定理及解的延拓](references/Picard迭代与Lipschitz唯一性定理及解的延拓.md)
