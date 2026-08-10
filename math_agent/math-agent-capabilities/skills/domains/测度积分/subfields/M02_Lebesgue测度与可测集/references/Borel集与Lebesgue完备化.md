# Borel 集与 Lebesgue 完备化

## 1. 两个 σ-代数不要混淆

\[
\mathcal B(\mathbb R^n)=\sigma(\text{开集})
\]
是 Borel σ-代数；Lebesgue σ-代数 \(\mathcal L\) 是在 \(\mathcal B\) 中加入所有 Borel 零测集的任意子集后得到的完备化：
\[
\mathcal L
=\{B\triangle N:B\in\mathcal B,\ N\subseteq Z,\ Z\in\mathcal B,\ m(Z)=0\}.
\]

因此
\[
\mathcal B\subseteq\mathcal L,
\]
但通常严格包含。

## 2. 为什么完备化保留测度

若 \(N\subseteq Z\) 且 \(m(Z)=0\)，则 \(N\) 可测且 \(m(N)=0\)。对
\[
E=B\triangle N
\]
有
\[
m(E)=m(B),
\]
因为 \(E\triangle B\subseteq Z\)。这说明在“几乎处处”语句中，可忽略的差异正是完备化加入的零测扰动。

## 3. 证明任意 Lebesgue 集具有 Borel 代表

常用路线：

1. 外正则性给出开集 \(G_k\supset E\)，满足
\[
m(G_k\setminus E)<2^{-k};
\]
2. 令
\[
G=\bigcap_{k=1}^{\infty}G_k,
\]
则 \(G\) 是 \(G_\delta\) 集，且 \(m(G\setminus E)=0\)；
3. 对 \(E^c\) 重复构造，得到 \(F_\sigma\) 集 \(F\subset E\)，且 \(m(E\setminus F)=0\)；
4. 于是 \(E\) 与 Borel 集只差一个零测集。

若 \(m(E)=\infty\)，先在有限测度块 \(E\cap[-k,k]^n\) 上做构造，再取可数并。

## 4. 与可测函数的关系

若 \(f\) Lebesgue 可测，通常可以构造一个 Borel 函数 \(g\) 使
\[
f=g\quad\text{a.e.}
\]
构造思路是先对有理阈值的水平集选 Borel 代表，再用有理逼近恢复函数。这个结论不是“f 本身 Borel”，而是“存在 Borel 版本”。

## 5. 典型错误

- 把“Lebesgue 集是 Borel 集的完备化”写成两者相等；
- 只证明 \(E\subseteq G\) 而没证明差集零测；
- 用一个开集逼近就断言存在 \(G_\delta\) 代表，缺少可数交步骤；
- 在未完备的 Borel 测度空间中直接使用零测子集可测。

## 6. 启发

遇到 a.e. 结论，主动寻找 Borel 代表和零测误差；这能把不可操作的任意 Lebesgue 集，转成拓扑结构良好的 Borel 集加一个可忽略扰动。
