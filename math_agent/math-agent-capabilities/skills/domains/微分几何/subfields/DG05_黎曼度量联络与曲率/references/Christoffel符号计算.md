# Christoffel 符号计算

## 第一类与第二类

给定 \(g_{ij}\)，先求逆矩阵 \(g^{ij}\)。第二类 Christoffel 符号为
\[
\Gamma^k_{ij}
=\frac12g^{k\ell}
(\partial_i g_{j\ell}+\partial_j g_{i\ell}-\partial_\ell g_{ij}).
\]
它们不是张量，而是坐标下联络的系数。

## 稳健流程

1. 写 \(G\) 与 \(G^{-1}\)；
2. 列出非零偏导；
3. 利用 \(i,j\) 对称性只算 \(i\le j\)；
4. 保留零项和度量对称性；
5. 用测地线方程或度量相容性检查。

## 对称性捷径

若度量系数不依赖某坐标 \(x^a\)，则 \(\partial_a\) 方向常产生守恒量。对角度量可先使用
\[
\Gamma^k_{ij}=0
\]
的结构判断，再计算少数非零项。正规坐标在一点满足 \(\Gamma^k_{ij}(p)=0\)，但其导数一般不为零。

## 误区

Christoffel 不按张量变换；不能通过在一个坐标中为零断言全局联络平凡。上标 \(k\) 必须由逆度量升指标，不能把下标直接“抄上去”。

## 从第一类符号到第二类符号

先定义
\[
\Gamma_{kij}
=\frac12(\partial_i g_{jk}+\partial_j g_{ik}-\partial_k g_{ij}),
\qquad
\Gamma^k{}_{ij}=g^{k\ell}\Gamma_{\ell ij}.
\]
在复杂度量中先算第一类符号通常更稳：\(\Gamma_{kij}=\Gamma_{kji}\) 先消掉一半工作，再用逆度量升指标。

## 结构化捷径

- **对角度量** \(g=\sum_i h_i^2(dx^i)^2\)：优先记录 \(h_i\) 的偏导；常用非零项形如
  \(\Gamma^i{}_{ij}=\partial_j\log h_i\) 与
  \(\Gamma^i{}_{jj}=-h_j\partial_i h_j/h_i^2\)（\(i\ne j\)）。
- **共形度量** \(g=e^{2u}\bar g\)：若 \(\bar\nabla\) 是背景联络，
  \[
  \nabla_XY=\bar\nabla_XY+X(u)Y+Y(u)X-\bar g(X,Y)\operatorname{grad}_{\bar g}u.
  \]
  用此式比逐项代入更适合后续曲率或调和函数问题。
- **乘积度量** \(g=g_1\oplus g_2\)：混合 Christoffel 为零，联络分解为两因子联络。

## 可执行的检查清单

1. 标出每个 \(g_{ij}\) 依赖的坐标，只对实际出现的坐标求导；
2. 先用 \(\Gamma^k{}_{ij}=\Gamma^k{}_{ji}\) 合并；
3. 用 \(\nabla_i g_{jk}=0\) 检查至少一组分量；
4. 将结果代入测地线方程，检查对称轨道或守恒量；
5. 正规坐标只在指定点令 \(\Gamma(p)=0\)，不能把邻域中的导数也删掉。

## 失败模式

- 忘记对 \(\ell\) 求和，或把一类和二类符号混用；
- 在非坐标标架中仍假设 \([\partial_i,\partial_j]=0\)；此时必须加入结构系数；
- 让计算机代数直接展开而不检查下标对称性，符号约定错误会被放大到整个曲率张量。
