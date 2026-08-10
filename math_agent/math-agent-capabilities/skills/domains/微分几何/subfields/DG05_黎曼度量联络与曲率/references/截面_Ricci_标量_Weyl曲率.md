# 截面、Ricci、标量与 Weyl 曲率

## 截面曲率

对二维切平面 \(\sigma=\operatorname{span}\{X,Y\}\)，
\[
K(\sigma)=
\frac{\langle R(X,Y)Y,X\rangle}
\{\|X\|^2\|Y\|^2-\langle X,Y\rangle^2\}.
\]
它与选取的基无关，只依赖二维平面。

## Ricci 与标量

取正交基 \(\{e_i\}\)：
\[
\operatorname{Ric}(X,Y)=\sum_i\langle R(e_i,X)Y,e_i\rangle,
\qquad
S=\sum_i\operatorname{Ric}(e_i,e_i).
\]
Ricci 是 Riemann 的缩并，标量是 Ricci 再取迹。

## Weyl 与 Einstein

维数 \(n\ge4\) 时，Weyl 张量是去除 Ricci/标量迹部分后的共形曲率。\(W=0\) 表示局部共形平坦的必要曲率条件。Einstein 条件
\[
\operatorname{Ric}=\lambda g
\]
要求 \(\lambda\) 在连通流形上为常数（维数大于 2）。

## 解题路线

1. 先选正交基，避免逆度量混乱；
2. 由 \(R\) 缩并求 Ricci、标量；
3. 若问截面曲率，只保留对应二维平面；
4. 若问 Einstein，比较 Ricci 与 \(g\) 的所有分量/特征值；
5. 若问共形性质，分解 Riemann 张量的迹部分与 Weyl 部分。

常曲率 \(K\) 的 \(n\) 维空间满足
\[
\operatorname{Ric}=(n-1)Kg,\qquad S=n(n-1)K.
\]

## 截面曲率的计算策略

若 \(X,Y\) 不正交，先用 Gram 行列式
\[
\det\begin{pmatrix}g(X,X)&g(X,Y)\\g(Y,X)&g(Y,Y)\end{pmatrix}
\]
作分母；不要先随意把 \(X,Y\) 单位化而改变题目中的张量组合。若度量有对称性，先把平面分成径向、切向、混合三类；许多高维问题只需分别算这三种代表。

Ricci 也可由截面曲率读取：对单位向量 \(X\)，
\[
\operatorname{Ric}(X,X)=\sum_{i\perp X}K(X,e_i).
\]
这在 warped product、乘积流形和比较几何中比直接缩并 Riemann 分量更有启发性。

## Weyl 分解与维数边界

对 \(n\ge4\)，令
\[
\operatorname{Ric}_0=\operatorname{Ric}-\frac Sn g.
\]
Riemann 张量可分解为
\[
R=W+\frac1{n-2}\,g\owedge\operatorname{Ric}_0
\;+\frac{S}{2n(n-1)}\,g\owedge g,
\]
其中 \(\owedge\) 是 Kulkarni–Nomizu 乘积。故：

- Einstein 只消去 \(\operatorname{Ric}_0\)，不必使 \(W=0\)；
- \(W=0\) 只说明共形曲率部分消失，仍可能有非零 Ricci；
- \(n=3\) 时 Weyl 恒为零，Riemann 完全由 Ricci 决定；
- \(n=2\) 时 Riemann 完全由一个标量高斯曲率决定。

## Einstein 与乘积度量

若 \(M_1,M_2\) 维数分别为 \(m,n\)，乘积度量的 Ricci 按因子分解。对缩放 \(g_2^\lambda=\lambda g_2\)，其截面曲率和 Ricci 的标量系数按 \(1/\lambda\) 缩放。要判断是否 Einstein：

1. 分别写出两因子的 Ricci；
2. 把第二因子按缩放后的度量重新表达；
3. 比较两个块上的 Einstein 常数；
4. 还要检查混合块 Ricci 自动为零。

这条“比较块系数”的方法比写出所有坐标分量可靠，尤其适合双曲/球面因子的产品题。

## Bochner 型全局入口

当题目给出紧致性、调和一形式或 Ricci 非负时，目标通常不是计算曲率，而是把 Weitzenböck 公式积分：
\[
\frac12\Delta|\omega|^2
=|\nabla\omega|^2+\langle\Delta_d\omega,\omega\rangle
+\operatorname{Ric}(\omega^\sharp,\omega^\sharp).
\]
对调和形式积分后，非负项迫使 \(\nabla\omega=0\)，若某点 Ricci 正定则进一步迫使 \(\omega=0\)。这提供从曲率到 Betti 数/拓扑的桥梁。

## 常见逻辑错误

- \(S\) 为常数不推出 Einstein；
- Ricci 非负不等于所有截面曲率非负；
- 二维的高斯曲率公式不能直接当作高维截面曲率；
- \(W=0\) 在局部还需要维数和正则性条件才能转成共形平坦的坐标结论。
