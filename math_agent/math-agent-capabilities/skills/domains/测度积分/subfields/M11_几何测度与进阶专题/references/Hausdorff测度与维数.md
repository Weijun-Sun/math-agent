# Hausdorff 测度与维数

## 定义

对 \(s\ge0\)，令
\[
\mathcal H_\delta^s(E)
=\inf\left\{\sum_i(\operatorname{diam}U_i)^s:
E\subset\bigcup_iU_i,\ \operatorname{diam}U_i<\delta\right\},
\]
再令 \(\delta\downarrow0\) 得 \(\mathcal H^s(E)\)。临界指数定义为
\[
\dim_HE=\inf\{s:\mathcal H^s(E)=0\}
=\sup\{s:\mathcal H^s(E)=\infty\}.
\]

## 覆盖上界算法

若尺度 \(r\) 下可用 \(N(r)\) 个集合覆盖 \(E\)，则
\[
\mathcal H_r^s(E)\le N(r)r^s.
\]
若 \(N(r)r^s\to0\)，得到 \(\mathcal H^s(E)=0\)，从而 \(\dim_HE\le s\)。自相似集合中，先计算每一层块数与尺度，再比较指数增长率。

## 下界：质量分布/Frostman

构造概率测度 \(\mu\) 支持在 \(E\) 上，使
\[
\mu(B(x,r))\le Cr^s.
\]
若 \(E\subset\cup_iU_i\)，则
\[
1=\mu(E)\le\sum_i\mu(U_i)
\le C\sum_i(\operatorname{diam}U_i)^s.
\]
对所有覆盖取下确界，得到 \(\mathcal H^s(E)\ge C^{-1}>0\)，因此 \(\dim_HE\ge s\)。

## 自相似与 Moran 方程

若迭代系统有缩放比 \(r_i\)，并满足开集/分离条件，临界维数通常由
\[
\sum_i r_i^s=1
\]
确定。没有分离条件时，覆盖重叠会让方程只给上界；不能把“相似副本数”机械代入。

## 映射和维数

Lipschitz 映射 \(F\) 满足
\[
\dim_HF(E)\le\dim_HE;
\]
双 Lipschitz 映射保持维数。证明用
\(\operatorname{diam}F(U)\le L\operatorname{diam}U\) 逐个推送覆盖。

## 解题闭环

先做覆盖上界，再构造质量分布下界；若只有一侧，不要声称维数已确定。检查重叠、边界和测度是否集中在极小区域，避免把盒维数、Hausdorff 维数和相似维数混为一谈。
