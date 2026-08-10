---
name: measure-and-integration
description: 测度与积分能力域。用于 σ-代数和测度构造、Lebesgue 测度与可测集、可测函数、Lebesgue 积分、极限交换、几乎处处与依测度收敛、乘积测度、Fubini-Tonelli、有符号或复测度、Radon-Nikodym 分解、Lebesgue 微分以及几何测度专题。
---

# 测度积分

本域的核心是控制三种合法性：对象是否可测、积分是否有定义、极限或积分次序是否可交换。证明中必须显式写出所用定理的假设，尤其是非负性、可积支配、σ-有限性和几乎处处意义。

## 子领域

- [M01 测度空间、σ-代数与测度构造](subfields/M01_测度空间σ代数与测度构造/SKILL.md)：生成 σ-代数、外测度、Carathéodory、预测度延拓和唯一性类定理。
- [M02 Lebesgue 测度与可测集](subfields/M02_Lebesgue测度与可测集/SKILL.md)：Lebesgue 可测性、Borel 完备化、正则性和平移不变性。
- [M03 可测函数与简单函数逼近](subfields/M03_可测函数与简单函数逼近/SKILL.md)：原像判定、闭包性质、简单函数逼近、Borel 版本和 Lusin 定理。
- [M04 Lebesgue 积分与可积性](subfields/M04_Lebesgue积分与可积性/SKILL.md)：非负函数积分、正负部分、绝对可积性、层蛋糕和与 Riemann 积分比较。
- [M05 积分收敛定理与极限交换](subfields/M05_积分收敛定理与极限交换/SKILL.md)：MCT、Fatou、DCT、Vitali、级数与参数极限交换。
- [M06 函数列收敛与几乎处处理论](subfields/M06_函数列收敛与几乎处处理论/SKILL.md)：a.e./测度/Lp 收敛、Egorov、Borel-Cantelli 和子列原理。
- [M07 乘积测度与 Fubini-Tonelli](subfields/M07_乘积测度与Fubini_Tonelli/SKILL.md)：乘积构造、截面可测性、换序条件与失效反例。
- [M08 有符号复测度与变差](subfields/M08_有符号复测度与变差/SKILL.md)：Hahn/Jordan 分解、全变差、复测度和互奇异性。
- [M09 Radon-Nikodym 与测度分解](subfields/M09_Radon_Nikodym与测度分解/SKILL.md)：绝对连续、RN 密度、Lebesgue 分解、链式法则和等价测度。
- [M10 Lebesgue 微分理论](subfields/M10_Lebesgue微分理论/SKILL.md)：极大函数、Lebesgue 点和微分定理。
- [M11 几何测度与进阶专题](subfields/M11_几何测度与进阶专题/SKILL.md)：Hausdorff 测度/维数、覆盖论证和 Haar 测度。

## 强制检查

1. 先写底空间、σ-代数、参考测度和“几乎处处”相对于谁。
2. 对符号函数先检查正负部分，排除 `∞-∞`。
3. 换极限前逐项核对定理条件，不以点态收敛替代支配或一致可积。
4. 换积分次序时区分 Tonelli 的非负性与 Fubini 的绝对可积性。
5. 结论若只在 a.e. 意义成立，不得强化为逐点结论。
6. σ-有限性、完备性、有限测度等假设若参与证明，必须在输出中指出。
