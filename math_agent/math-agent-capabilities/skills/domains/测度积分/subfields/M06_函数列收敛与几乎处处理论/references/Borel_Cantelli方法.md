# Borel–Cantelli 方法

## 第一引理

若
\[
\sum_n\mu(E_n)<\infty,
\]
则
\[
\mu(\limsup E_n)=0,\qquad
\limsup E_n=\bigcap_m\bigcup_{n\ge m}E_n.
\]
证明令 \(F_m=\cup_{n\ge m}E_n\)，则
\(\mu(F_m)\le\sum_{n\ge m}\mu(E_n)\to0\)，再用测度连续性。

## 函数列中的使用

若能选子列满足
\[
\mu(\{|f_{n_k}-f|>2^{-k}\})\le2^{-k},
\]
则坏集合测度可和，Borel–Cantelli 立即给出 a.e. 收敛。这是依测度收敛子列原理的核心算法。

## 第二引理的边界

独立性和 \(\sum\mu(E_n)=\infty\) 才能推出 \(\mu(\limsup E_n)=1\)。没有独立性不能使用第二引理；\(\sum\mu(E_n)^2<\infty\) 也不能替代 \(\sum\mu(E_n)<\infty\)。

## 启发

把“坏事件的总成本有限”转成“几乎每点最终不再坏”。遇到收敛题，先设计可和的误差阈值，而不是盲目追求统一估计。

## 与 limsup 集的连接

\[
\limsup E_n=\{x:x\in E_n\text{ infinitely often}\}.
\]
若函数误差事件取为 \(E_n(\varepsilon)=\{|f_n-f|>\varepsilon\}\)，则
\[
\mu(\limsup_nE_n(\varepsilon))=0
\]
表示几乎每个点最终满足 \(|f_n-f|\le\varepsilon\)。再对 \(\varepsilon=1/k\) 取可数交，得到 a.e. 收敛。这是把“固定精度最终成立”拼成“误差趋于零”的关键。

## 与概率/测度题的迁移

不要把独立性、概率归一化等概率语言强行带入一般测度空间；第一 Borel–Cantelli 只需要可数可加性和尾和估计。若题目要求反向结论，必须显式检查独立性或准独立性。

