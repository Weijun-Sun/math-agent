# 符号测度RN定理与微分理论 (MT09)

> L1 域：MT_测度积分 | 教材单元：符号测度RN定理与微分理论

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：符号测度, Hahn-Jordan分解, 全变差, Radon-Nikodym定理, Lebesgue分解
- **边界声明**：绝对连续测度与Lebesgue微分定理归入 MT06；测度的具体构造与Lebesgue测度性质归入 MT01/MT02。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：正负集与Hahn分解, Jordan分解 ν = ν⁺ - ν⁻, 全变差范数 ||ν|| = ν⁺ + ν⁻, RN定理与密度函数, Lebesgue分解 ν = ν_ac + ν_s
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：Hahn 分解不唯一（只差零测集），使用时注意"本质唯一"
- ❌ **陷阱**：ν ≪ μ 与 ν ⊥ μ 是互斥情形，Lebesgue 分解的独特部分必须显式分离
- ❌ **陷阱**：全变差范数的定义是 ν⁺ + ν⁻，不是 |ν| 取点值
- ❌ **陷阱**：RN 导数 dν/dμ 是 μ-a.e. 唯一，不能指望逐点唯一

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`符号测度与Hahn-Jordan分解.md`](references/符号测度与Hahn-Jordan分解.md) | 正负集+Hahn+Jordan分解 | 符号测度分解、正负集构造 |
| [`Radon-Nikodym定理与Lebesgue分解.md`](references/Radon-Nikodym定理与Lebesgue分解.md) | RN定理+测度分解 | 绝对连续判定、密度函数、分解 |
| [`全变差范数与测度收敛.md`](references/全变差范数与测度收敛.md) | 全变差范数与收敛 | ||ν_n - ν|| → 0、测度收敛性 |


## 三、实战技能卡列表 (References)
- [Radon-Nikodym定理与Lebesgue分解](references/Radon-Nikodym定理与Lebesgue分解.md)
- [全变差范数与测度收敛](references/全变差范数与测度收敛.md)
- [符号测度RN定理与微分理论核心定理与标准化推导](references/符号测度RN定理与微分理论核心定理与标准化推导.md)
- [符号测度与Hahn-Jordan分解](references/符号测度与Hahn-Jordan分解.md)
