# Fubini 定理：绝对可积函数的有符号换序

## 定理

若 \(f\) 可测且
\[
\int_{X\times Y}|f|\,d(\mu\times\nu)<\infty,
\]
则对 a.e. \(x,y\)，相应截面绝对可积，两个迭代积分有限，并且
\[
\int f\,d(\mu\times\nu)
=\int_X\int_Yf(x,y)\,d\nu(y)\,d\mu(x)
=\int_Y\int_Xf(x,y)\,d\mu(x)\,d\nu(y).
\]

## 完整证明骨架

先对 \(|f|\) 使用 Tonelli：
\[
\int_X\left(\int_Y|f(x,y)|\,d\nu\right)d\mu
=\int_{X\times Y}|f|<\infty.
\]
因此内层绝对积分对 a.e. \(x\) 有限，且该内层函数属于 \(L^1(\mu)\)。再对 \(f^+\)、\(f^-\) 分别用 Tonelli，利用两项有限性作差，得到有符号等式。

## 参数积分的组合

若 \(F(t,x)\to F_0(t,x)\) a.e.，且
\[
|F(t,x)|\le G(t,x),\qquad G\in L^1(T\times X),
\]
先用 Fubini 得到 a.e. 参数下的截面支配，再用 DCT：
\[
\int_T\int_XF_n\,d\mu\,d\rho
\to
\int_T\int_XF_0\,d\mu\,d\rho.
\]
正确顺序是“乘积可测性 → 绝对可积性 → Fubini/DCT”，不能把三个假设压缩成一句“可交换”。

## 典型错误

- 每个固定参数的积分存在，却没有 \(\int|F|<\infty\)；
- 把条件收敛的正负部分分别相减；
- 忽略截面只在 a.e. 参数上可积；
- 在非 \(\sigma\)-有限空间使用未说明版本。

遇到换序题，先算 \(\int|f|\)，这是最重要的分流动作。
