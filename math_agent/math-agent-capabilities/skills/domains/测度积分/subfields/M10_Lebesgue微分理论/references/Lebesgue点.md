# Lebesgue 点

## 定义

对 \(f\in L^1_{\mathrm{loc}}(\mathbb R^n)\)，点 \(x\) 称为 Lebesgue 点，若
\[
\lim_{r\downarrow0}\frac1{|B(x,r)|}
\int_{B(x,r)}|f(y)-f(x)|\,dy=0.
\]
这比单纯的平均值
\[
\frac1{|B(x,r)|}\int_{B(x,r)}f(y)\,dy\to f(x)
\]
更强，因为它排除了正负振荡的偶然抵消。

## 连续点为何是 Lebesgue 点

若 \(f\) 在 \(x\) 连续，则给定 \(\varepsilon>0\)，存在 \(\delta>0\)，使
\(|y-x|<\delta\) 时 \(|f(y)-f(x)|<\varepsilon\)。当 \(r<\delta\) 时，
\[
\frac1{|B(x,r)|}\int_{B(x,r)}|f(y)-f(x)|\,dy\le\varepsilon.
\]
一般 \(L^1_{\rm loc}\) 函数没有逐点连续性，只能用 \(L^1\) 逼近和最大函数。

## 平均绝对振荡证明套路

选连续/光滑 \(g\) 逼近 \(f\)，写
\[
\operatorname{Avg}_{B(x,r)}|f-f(x)|
\le \operatorname{Avg}_{B(x,r)}|f-g|
 +\operatorname{Avg}_{B(x,r)}|g-g(x)|
 +|g(x)-f(x)|.
\]
中间项在连续点随 \(r\to0\) 消失；第一项和第三项由 \(f-g\) 的 \(L^1\) 小性控制。第一项的点态最大值由
\[
M(f-g)(x)=\sup_{r>0}\operatorname{Avg}_{B(x,r)}|f-g|
\]
控制。

## 高难题中的测度闭合

若
\[
\|f-g\|_{L^1(K)}<\eta,
\]
最大函数弱型估计给出
\[
|\{x\in K:M(f-g)(x)>\alpha\}|
\le \frac{C_n}{\alpha}\eta.
\]
先选 \(\eta\) 小，使坏点集合小；再在好点上令 \(r\to0\)。对一列 \(g_j\to f\) 取可数并，就能把“任意小坏集”升级为“坏点集合为零”。

## 代表元与边界

结论是 a.e.，不是每一点。跳跃点可能不是 Lebesgue 点，却通常只构成零测集；在零测集上修改代表元也不影响定理。证明中必须区分 \(f(x)\) 的代表值和 \(L^1\) 等价类。
