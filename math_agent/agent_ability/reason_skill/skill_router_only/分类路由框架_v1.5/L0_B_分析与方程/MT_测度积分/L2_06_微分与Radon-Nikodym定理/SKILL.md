# 微分与Radon-Nikodym定理 (MT06)

> L1 域：MT_测度积分 | 教材单元：测度微分与分解理论

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：Radon-Nikodym定理, Lebesgue分解, Lebesgue微分定理, 有界变差与绝对连续, 密度函数
- **边界声明**：符号测度与Hahn-Jordan分解、全变差范数归入 MT09；积分理论三大极限定理归入 MT04。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：有界变差函数与Jordan分解, Lebesgue微分定理与Lebesgue点, 绝对连续性(AC)与积分基本定理, Radon-Nikodym导数计算公式, Lebesgue测度分解定理
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：使用 RN 定理时未验证 ν ≪ μ（绝对连续）前提
- ❌ **陷阱**：把 Lebesgue 微分定理的"几乎处处"误认为处处成立（积分平均在 Lebesgue 点处才收敛）
- ❌ **陷阱**：有界变差函数的导数未必连续，且 BV 函数与 AC 函数混淆（AC 才能由导数积分恢复）
- ❌ **陷阱**：Lebesgue 分解时忽略奇异部分的存在

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Radon-Nikodym导数与Lebesgue测度分解显式计算.md`](references/Radon-Nikodym导数与Lebesgue测度分解显式计算.md) | RN导数与测度分解 | 绝对连续判定、密度商公式、奇异测度分离 |
| [`Lebesgue微分定理与积分平均恢复.md`](references/Lebesgue微分定理与积分平均恢复.md) | 积分平均与Lebesgue点 | 区间平均上界推出 a.e. 函数界、LDT |
| [`有界变差函数与绝对连续函数.md`](references/有界变差函数与绝对连续函数.md) | BV与AC判定 | 单调函数分解、微积分基本定理成立条件 |


## 三、实战技能卡列表 (References)
- [Lebesgue微分定理与积分平均恢复](references/Lebesgue微分定理与积分平均恢复.md)
- [Radon-Nikodym导数与Lebesgue测度分解显式计算](references/Radon-Nikodym导数与Lebesgue测度分解显式计算.md)
- [有界变差函数与绝对连续函数](references/有界变差函数与绝对连续函数.md)
