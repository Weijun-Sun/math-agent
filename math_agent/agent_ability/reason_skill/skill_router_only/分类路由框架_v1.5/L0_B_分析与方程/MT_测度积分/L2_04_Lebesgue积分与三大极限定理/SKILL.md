# Lebesgue积分与三大极限定理 (MT04)

> L1 域：MT_测度积分 | 教材单元：Lebesgue积分理论

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：Levi单调收敛定理(MCT), Fatou引理, Lebesgue控制收敛定理(DCT), Scheffé引理, 极限与积分交换
- **边界声明**：更一般的收敛模式与极限交换综合判定归入 MT05；函数列收敛与几乎处处归入 MT11；可积性判定（切层/二进分解）归入 MT10；Lp 范数不等式归入 MT07。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：Levi单调收敛定理(MCT), Fatou引理, Lebesgue控制收敛定理(DCT), Scheffé引理, 积分号下求导
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：使用 DCT 时未验证全局可积控制函数 g 存在（只有逐点收敛不够）
- ❌ **陷阱**：MCT 要求非负且逐点单调递增，负部未处理不能直接套用
- ❌ **陷阱**：Fatou 引理是 ≤ 不等式，误当等式使用
- ❌ **陷阱**：未验证 ∫f_n → ∫f 就用 Scheffé 引理（该条件不可省）

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Lebesgue积分三大极限定理(MCT_Fatou_DCT).md`](references/Lebesgue积分三大极限定理(MCT_Fatou_DCT).md) | MCT/Fatou/DCT | 单调收敛、控制收敛、极限与积分交换 |
| [`Scheffe引理与逐点收敛积分收敛.md`](references/Scheffe引理与逐点收敛积分收敛.md) | Scheffé引理与min技巧 | 逐点收敛+积分收敛、∫_E f_n → ∫_E f |
| [`控制收敛定理的反例与边界情形.md`](references/控制收敛定理的反例与边界情形.md) | DCT边界反例 | 质量逃逸、无控制函数、Fatou严格不等式 |


## 三、实战技能卡列表 (References)
- [Lebesgue积分三大极限定理(MCT_Fatou_DCT)](references/Lebesgue积分三大极限定理(MCT_Fatou_DCT).md)
- [Scheffe引理与逐点收敛积分收敛](references/Scheffe引理与逐点收敛积分收敛.md)
- [控制收敛定理的反例与边界情形](references/控制收敛定理的反例与边界情形.md)
