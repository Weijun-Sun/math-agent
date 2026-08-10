# Fatou 引理：下半连续性、缺陷质量与反例构造

## 1. 定理与正确的使用边界

若 \(f_n\ge0\) 可测，则
\[
\int_X\liminf_{n\to\infty}f_n\,d\mu
\le
\liminf_{n\to\infty}\int_Xf_n\,d\mu.
\]
这是一条**不等式定理**，不是无条件的极限交换定理。题目只给非负性与 a.e. 收敛时，优先检查目标是否本来就只是下界、下半连续性或“至少保留多少积分质量”。

如果题目要求
\(\int f_n\to\int f\)，必须额外找到单调性、支配函数、统一可积性、总质量守恒等信息。把 Fatou 的不等式擅自写成等式，是测度积分证明中最常见的错误。

## 2. 标准证明：尾部下确界 + MCT

令
\[
g_k(x)=\inf_{n\ge k}f_n(x).
\]
因为 \(g_k\le g_{k+1}\)，且
\[
g_k(x)\uparrow\liminf_{n\to\infty}f_n(x),
\]
可对 \(g_k\) 用 MCT：
\[
\int\liminf f_n=\lim_{k\to\infty}\int g_k.
\]
对每个 \(n\ge k\)，有 \(g_k\le f_n\)，故
\[
\int g_k\le\inf_{n\ge k}\int f_n.
\]
令 \(k\to\infty\)，得到
\[
\int\liminf f_n
\le\lim_{k\to\infty}\inf_{n\ge k}\int f_n
=\liminf_n\int f_n.
\]
这里每一步的作用必须说清：\(g_k\) 是为了制造单调列，\(g_k\le f_n\) 是为了把函数比较传递到积分。

## 3. 反向 Fatou 与夹逼技巧

若存在可积 \(g\) 满足 \(f_n\le g\) a.e.，则 \(g-f_n\ge0\)。对其使用 Fatou：
\[
\int\bigl(g-\limsup f_n\bigr)
\le\liminf_n\int(g-f_n)
=\int g-\limsup_n\int f_n.
\]
整理得
\[
\limsup_n\int f_n\le\int\limsup_n f_n.
\]
若同时有 \(f_n\to f\) a.e. 且 \(g\) 支配 \(f_n\)，则 \(\liminf f_n=\limsup f_n=f\)，Fatou 与反向 Fatou 正好夹出积分收敛；这就是 DCT 的证明核心。

更一般地，若存在 \(h\in L^1\) 使 \(f_n\ge-h\)，可以对 \(f_n+h\ge0\) 使用 Fatou，再减去 \(\int h\)。因此“统一下界”也能产生半连续性，但不能自动给出上界方向。

## 4. 如何构造严格不等的反例

反例的设计目标是：函数在每个固定点最终消失，但积分质量集中在越来越小的集合上。

典型结构：
\[
f_n=a_n\mathbf1_{E_n},\qquad a_n\to\infty,\quad\mu(E_n)\to0,\quad a_n\mu(E_n)\to c>0.
\]
若每个点只落入有限多个 \(E_n\)，则 \(f_n\to0\) a.e.，但 \(\int f_n\to c\)，于是
\[
\int\liminf f_n=0<c=\liminf\int f_n.
\]
检查 a.e. 收敛时不能只看 \(\mu(E_n)\to0\)：要证明 \(\limsup E_n\) 为零测集，常用 \(\sum\mu(E_n)<\infty\) 与 Borel–Cantelli 第一引理，或直接利用集合互不相交。

若要展示“平方可和并不够”，选择 \(\mu(E_n)\) 使 \(\sum\mu(E_n)^2<\infty\) 但 \(\sum\mu(E_n)=\infty\)，再让集合在空间中反复绕行；这说明 Fatou 关注的是点态下极限与积分质量的关系，而不是某个任意的数值级数条件。

## 5. 证明题路由

### 目标是下界

直接写 \(g_k=\inf_{n\ge k}f_n\)，走 MCT。不要引入不必要的支配函数。

### 目标是积分收敛

先用 Fatou 得到
\[
\int f\le\liminf\int f_n.
\]
然后寻找另一条上界路线：支配函数给反向 Fatou；总质量相等给 Scheffé；尾部统一小给 Vitali。

### 目标是极限与积分交换

若函数可变号，先检查正负部分是否分别可控。直接对 \(f_n\) 用 Fatou 是非法的；应对 \(f_n+C\)、\(f_n^+\)、\(f_n^-\) 或 \(g\pm f_n\) 使用非负版本。

## 6. 深层启发

Fatou 可以理解为积分泛函的下半连续性：弱的收敛信息只能保证“极限后的质量不超过极限前的下极限”。失败时的缺口就是“逃逸质量”或“集中质量”。

遇到一个新问题，问两个问题：

1. 哪部分质量在极限中可被逐点观察到？
2. 哪部分质量可能跑到越来越小的集合、无穷远或振荡尺度？

第二问若没有额外排除机制，就应优先寻找反例，而不是强行证明等式。
