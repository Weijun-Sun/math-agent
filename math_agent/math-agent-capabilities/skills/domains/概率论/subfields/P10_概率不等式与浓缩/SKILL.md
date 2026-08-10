---
name: probability-p10
description: 尾概率上界与浓缩证明能力卡。用于 union bound、Markov、Chebyshev、Jensen、矩方法、Hoeffding、Chernoff 和 Azuma-Hoeffding；根据矩、有界性、独立性或鞅差分条件选择最强合法界。
---

# P10_概率不等式与浓缩

先从题干抽取随机对象、信息集、支持集、独立性、矩/尾部条件和极限尺度，再选择一张方法卡；不要因出现同一个术语就机械套公式。优先写出目标事件或目标泛函的测度表达，再决定计数、积分、变换、条件期望、特征函数或渐近路线。

## 路由与执行纪律

1. 先判定问题是建模、分布表示、数字特征、变换、不等式、收敛还是高阶渐近；混合题按“先建模/条件化，再计算，最后验证”的顺序拆分。
2. 逐项列出假设：独立/条件独立、同分布、可积阶、密度存在、矩母函数收敛域、归一化尺度。缺失假设时给出可证明的最弱版本或明确不能推出的结论。
3. 计算后做质量、边界、维数、尺度和极限检查；证明题写清等号条件与反例边界。
4. 需要细节时读取下列方法卡；每张卡均采用“识别信号—选择路线—推导/计算骨架—检查与失败条件—高难题启发”格式。

## 方法卡

- [Azuma_Hoeffding不等式](references/Azuma_Hoeffding不等式.md)
- [Chebyshev不等式](references/Chebyshev不等式.md)
- [Chernoff界](references/Chernoff界.md)
- [Hoeffding不等式](references/Hoeffding不等式.md)
- [Jensen不等式](references/Jensen不等式.md)
- [Markov不等式](references/Markov不等式.md)
- [Union_Bound](references/Union_Bound.md)
- [矩方法与尾概率估计](references/矩方法与尾概率估计.md)

