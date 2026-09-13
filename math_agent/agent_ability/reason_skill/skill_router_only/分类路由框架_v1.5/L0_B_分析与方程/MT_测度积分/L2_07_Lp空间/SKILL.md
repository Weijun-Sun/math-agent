# Lp空间 (MT07)

> L1 域：MT_测度积分 | 教材单元：Lp空间

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：Hölder与Minkowski不等式, Lp范数, 幂插值, 切层公式(layer cake), 完备性与稠密性
- **边界声明**：函数列收敛模式（依范数收敛等）归入 MT11；Hilbert 空间与对偶归入泛函分析域；积分基本定理类问题归入 MT06。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：Hölder不等式(共轭指数), Minkowski不等式, Lp幂插值(凸组合指数), 切层公式表示Lp范数, 密度逼近(简单函数/光滑函数)
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：Hölder 不等式误配共轭指数（需 1/p + 1/q = 1）
- ❌ **陷阱**：幂插值中指数 α 的计算错误（1/r = α/p + (1-α)/q 必须精确）
- ❌ **陷阱**：切层公式中忽略 (p-1) 因子与 t^{p-2} 积分核
- ❌ **陷阱**：|f|^r = (|f|^p)^{αr/p}(|f|^q)^{(1-α)r/q} 的指数守恒未验证

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Holder不等式与Minkowski不等式.md`](references/Holder不等式与Minkowski不等式.md) | Hölder/Minkowski 与齐次化 | 积分不等式、范数三角不等式 |
| [`Lp幂插值定理.md`](references/Lp幂插值定理.md) | 指数凸组合+Hölder | L^p∩L^q ⊂ L^r、范数插值界 |
| [`切层公式与Lp范数估计.md`](references/切层公式与Lp范数估计.md) | layer cake 与分布函数 | ∫u^p 的上界估计、分布函数尾界 |


## 三、实战技能卡列表 (References)
- [Holder不等式与Minkowski不等式](references/Holder不等式与Minkowski不等式.md)
- [Lp幂插值定理](references/Lp幂插值定理.md)
- [Lp空间核心定理与标准化推导](references/Lp空间核心定理与标准化推导.md)
- [切层公式与Lp范数估计](references/切层公式与Lp范数估计.md)
