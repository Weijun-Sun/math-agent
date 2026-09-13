# 点估计与性质调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`SI_统计推断`
- **二级子域名称**：`点估计与性质`
- **教材对应单元**：`参数点估计理论`
- **核心关键词**：极大似然估计, MLE, 矩估计, 无偏估计, Cramer-Rao下界, Fisher信息量, UMVUE, 充分统计量, 完备性, 指数族, 均方误差

## 二、基础通法清单 (Base Methods)
- **极大似然估计 (MLE)**（正则求导 / 支撑集极值 / 函数不变性三形态）
- **矩估计 (MOM)**（样本矩 = 总体矩）
- **Cramer-Rao下界与有效估计**（CRLB = [τ'(θ)]²/(nI(θ))）
- **充分统计量与Neyman-Fisher因子分解**（f(x|θ)=g(T,θ)·h(x)）
- **Lehmann-Scheffe完备充分统计量UMVUE**（完全充分 + 无偏函数）
- **MSE = Var + Bias² 与估计量比较**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 支撑集依赖参数的分布（如 U(0,θ)）**不能求导求 MLE**，须在极值 X_(n) 处取最大；
- Cramer-Rao 下界要求正则条件（支撑集不依赖参数、求导与积分可交换），U(0,θ) 类分布 CR 不等式不适用；
- 求 τ(θ) 的下界时漏乘 [τ'(θ)]²，直接套 1/(nI(θ))；
- 未证完备性（只充分不完备）就套 Lehmann-Scheffe 断言 UMVUE；
- 矩估计逆矩 E(1/S) 忽略 Gamma 积分可积性条件（n>1、n>2）；
- 混淆"无偏估计"与"UMVUE"：无偏不一定方差最小。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`极大似然估计MLE与Cramer-Rao下界及UMVUE.md`](references/极大似然估计MLE与Cramer-Rao下界及UMVUE.md) | MLE 求解、Fisher 信息量与 CRLB、有效估计 | 对数似然方程 d ln L/dθ=0、I(θ)=-E[d² ln f/dθ²]、Var≥1/(nI(θ)) |
| [`充分统计量指数族与UMVUE构造.md`](references/充分统计量指数族与UMVUE构造.md) | 因子分解、完备性、Lehmann-Scheffe 与 Rao-Blackwell 构造 | 充分统计量、完备性、指数族、正则指数族、UMVUE、条件期望 |
| [`矩估计与MSE估计量比较.md`](references/矩估计与MSE估计量比较.md) | 矩估计、MSE=Var+Bias²、最优常数 c、逆矩 | 矩估计、样本矩=总体矩、MSE、均方误差、无偏性、最优常数、E(1/S) |


## 三、实战技能卡列表 (References)
- [充分统计量指数族与UMVUE构造](references/充分统计量指数族与UMVUE构造.md)
- [极大似然估计MLE与Cramer-Rao下界及UMVUE](references/极大似然估计MLE与Cramer-Rao下界及UMVUE.md)
- [矩估计与MSE估计量比较](references/矩估计与MSE估计量比较.md)
