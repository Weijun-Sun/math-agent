# Tonelli 定理：非负函数的无条件换序

## 定理

若 \(f:X\times Y\to[0,\infty]\) 可测，且 \(\mu,\nu\) 为 \(\sigma\)-有限测度，则
\[
\int_{X\times Y}f\,d(\mu\times\nu)
=\int_X\left(\int_Yf(x,y)\,d\nu(y)\right)d\mu(x)
=\int_Y\left(\int_Xf(x,y)\,d\mu(x)\right)d\nu(y).
\]
三者可同时取 \(+\infty\)。

## 证明主线

对指标函数 \(\mathbf1_{A\times B}\) 直接验证；对有限非负简单函数用线性性；对任意非负可测 \(f\) 取简单函数 \(s_n\uparrow f\)。内层积分满足
\[
\int_Ys_n(x,y)\,d\nu(y)\uparrow\int_Yf(x,y)\,d\nu(y),
\]
外层再用 MCT。整个证明只使用非负递增极限，所以不会产生 \(\infty-\infty\)。

## 级数和期望的统一视角

把 \(\mathbb N\) 赋予计数测度，令 \(F(x,k)=f_k(x)\)，则
\[
\int_X\sum_kf_k\,d\mu
=\int_{X\times\mathbb N}F\,d(\mu\times\#)
=\sum_k\int_Xf_k\,d\mu.
\]
非负随机变量的期望换序、非负核积分和参数积分都是同一个定理。

## 使用流程

1. 先证明 \(f\) 在乘积 \(\sigma\)-代数上可测；
2. 看到 \(f\ge0\) 就优先用 Tonelli，不必先证明有限；
3. 先计算容易的一侧截面；
4. 若结果为无穷，保留 \(+\infty\) 而不是强行化简。

## 越界警告

可变号函数不能仅凭“两个截面都能积分”使用 Tonelli。必须改用 Fubini 的绝对可积条件，或分别证明正负部分至少一项有限；否则可能出现未定义的 \(\infty-\infty\)。
