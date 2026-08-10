# \(F_\sigma\) 与 \(G_\delta\) 逼近

## 1. 目标形态

对 Lebesgue 可测集 \(E\subseteq\mathbb R^n\)，典型结论是存在
\[
F\subseteq E\subseteq G,
\]
其中 \(F\) 是 \(F_\sigma\) 集、\(G\) 是 \(G_\delta\) 集，并且在有限测度情形
\[
m(G\setminus F)=0.
\]
更常见的 \(\varepsilon\)-版本是分别构造
\[
m(G\setminus E)<\varepsilon,\qquad
m(E\setminus F)<\varepsilon.
\]

## 2. 外部 \(G_\delta\) 构造

由外正则性，对每个 \(k\) 选开集 \(G_k\supset E\) 满足
\[
m(G_k\setminus E)<2^{-k}\varepsilon.
\]
令
\[
G=\bigcap_{k=1}^{\infty}G_k.
\]
则 \(G\) 是 \(G_\delta\)，且
\[
E\subseteq G,\qquad
G\setminus E\subseteq G_k\setminus E,
\]
从而 \(m(G\setminus E)\le2^{-k}\varepsilon\) 对每个 \(k\) 成立，只能推出零测。

## 3. 内部 \(F_\sigma\) 构造

对 \(E^c\) 做外部 \(G_\delta\) 逼近，得到 \(H\supset E^c\) 且 \(m(H\setminus E^c)=0\)。令
\[
F=H^c.
\]
则 \(F\) 是 \(F_\sigma\)（因为 \(H\) 是 \(G_\delta\)），并且
\[
F\subset E,\qquad m(E\setminus F)=0.
\]

另一条更直观的路线是在有限测度的有界截断上用紧集逼近，再将紧集作可数并。

## 4. 无限测度的局部化

若 \(m(E)=\infty\)，不能直接写
\[
m(G\setminus E)=m(G)-m(E).
\]
先令
\[
E_k=E\cap[-k,k]^n,
\]
在每个有限测度块上构造 \(F_k,G_k\)，再令
\[
F=\bigcup_kF_k,\qquad G=\bigcap_j\bigcup_{k\ge j}G_k
\]
或采用逐块误差 \(2^{-k}\varepsilon\) 的拼接，避免无限差值。

## 5. 为什么这对积分题有用

Borel/Fσ/Gδ 集具有更好的拓扑结构，可以先在闭集、开集或紧集上证明性质，再用零测差异和测度连续性推广到一般 Lebesgue 集。正则性、简单函数逼近和几乎处处代表都依赖这一思想。

## 6. 易错点

- \(F_\sigma\) 是闭集的可数并，\(G_\delta\) 是开集的可数交，方向不要反；
- 只构造一列开集不能自动得到零测差，需要误差可求和；
- 无限测度时必须局部化；
- \(F\subset E\subset G\) 不代表 \(m(G\setminus F)=0\)，还需分别证明两侧差集。
