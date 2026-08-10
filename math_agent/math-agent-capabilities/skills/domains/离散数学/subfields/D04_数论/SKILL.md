---
name: d04-number-theory
description: 离散数学中的数论能力卡。用于整除、素因数分解、GCD/LCM、同余、线性同余、CRT、丢番图方程、Fermat/Euler 定理、数论函数、乘法阶、原根、二次剩余、p-adic 赋值、进制表示和 Lucas 型组合数同余。
---

# D04 数论

## 路由

- 整除链、互素、素因子：[整除](references/整除.md)、[素因数分解](references/素因数分解.md)。
- 最大公因数与 Bezout：[Euclid_GCD_LCM](references/Euclid_GCD_LCM.md)。
- 剩余类、周期、局部障碍：[模运算](references/模运算.md)。
- 一次同余与逆元：[线性同余](references/线性同余.md)。
- 多模条件拼接：[CRT](references/CRT.md)。
- 整数方程与参数化：[丢番图](references/丢番图.md)。
- 大指数降幂：[Fermat](references/Fermat.md)、[Euler 与 phi](references/Euler与phi.md)。
- 阶、循环子群与原根：[乘法阶与原根](references/乘法阶与原根.md)。
- 平方同余与 Legendre/Jacobi：[二次剩余](references/二次剩余.md)。
- 因子指数、阶乘和组合数：[奇偶与赋值](references/奇偶与赋值.md)。
- 进制、数位和与周期展开：[进制表示](references/进制表示.md)。
- 乘法函数与反演：[数论函数](references/数论函数.md)。
- 组合数模素数：[Lucas 与组合数模素数](references/Lucas与组合数模素数.md)。

## 计算与证明骨架

1. 先分解模数为素幂，在每个局部模数上求解，再用 CRT 拼接。
2. 任何模除法先检查逆元；`ac≡bc (mod m)` 不能无条件约去 (c)。
3. 指数降模先确认底数是单位；不互素时分离 p-adic 赋值与单位部分。
4. 丢番图方程先做 gcd、奇偶、模小素数和赋值障碍，再进入构造/下降/参数化。
5. 证明恒等式时优先比较每个素数的赋值，或建立双向整除。

## 高难题启发

- “局部无解推出整体无解”是最便宜的反证；选择平方/立方剩余集合小的模数。
- 模合数的多项式不是域上对象，根数可超过次数；先拆素幂再用 Hensel 型提升思想。
- 阶乘、二项式的模素幂问题应拆成赋值和单位部分，避免直接计算巨大整数。
- 递推或幂序列模 (m) 状态有限，先找最终周期，再处理进入周期前的 transient。

## 检查与失败条件

- 明确整数解、非负解、正解还是模意义解。
- CRT 非互素版本必须核对余数在 gcd 上相容。
- Euler/Fermat 的互素假设不可省略。
- 从若干小模数都可解不能反推整数解存在。
- 原根只对特定模数存在，不能默认单位群循环。
