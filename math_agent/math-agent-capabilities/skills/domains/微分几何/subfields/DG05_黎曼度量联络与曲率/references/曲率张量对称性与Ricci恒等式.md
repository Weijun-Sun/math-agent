# 曲率张量对称性与 Ricci 恒等式

## Riemann 张量对称性

降指标后满足
\[
R_{ijkl}=-R_{jikl},\qquad
R_{ijkl}=-R_{ijlk},\qquad
R_{ijkl}=R_{klij},
\]
以及第一 Bianchi 循环恒等式。它们大幅减少独立分量。

## Ricci 恒等式

对 1-形式 \(\eta\)，二阶协变导数交换产生
\[
\eta_{i;jk}-\eta_{i;kj}
=R_{jkil}\eta_l
\]
（指标顺序和符号依约定调整）。对函数，二阶协变导数对称；对向量/形式，曲率正是非交换误差。

## 解题流程

1. 先固定曲率符号和指标约定；
2. 用反对称性消去重复项；
3. 用交换对称性把指标排列到标准位置；
4. 用 Bianchi 完成剩余关系；
5. 需要时缩并得到 Ricci。

## 高难题启发

遇到“证明某二阶导数恒等式”，不要从坐标二阶偏导开始；先写协变导数交换公式，曲率项会自动出现。遇到分量计数，先使用对称性再计算。

## 对称性的来源

- \(R(X,Y)=-R(Y,X)\) 来自曲率定义对 \(X,Y\) 的反对称；
- \(R_{ijkl}=-R_{ijlk}\) 来自度量相容；
- \(R_{ijkl}=R_{klij}\) 可由前两条、第一 Bianchi 和无挠性推出；
- 第一 Bianchi 是三项循环和为零，而非任意三个指标的普通对称。

因此计算独立分量时，先把指标对看成 \(\Lambda^2T_pM\) 的元素，再利用对称的双线性形式。高维分量计数应基于这个观点，不能只靠枚举。

## Ricci 恒等式的张量版本

对向量场 \(V\)：
\[
(\nabla_i\nabla_j-\nabla_j\nabla_i)V^k
=R^k{}_{\ell ij}V^\ell.
\]
对一形式 \(\eta\)：
\[
(\nabla_i\nabla_j-\nabla_j\nabla_i)\eta_k
=-R^\ell{}_{kij}\eta_\ell.
\]
对一般张量，每个上指标贡献一个正号的曲率作用，每个下指标贡献一个负号的曲率作用。题面出现 Hessian、梯度、散度或 Laplacian 的交换时，先判断对象的指标类型，再写符号。

## 与 Bochner/Weitzenböck 的连接

把 Ricci 恒等式对一形式或向量再做一次缩并，会产生
\[
\nabla^*\nabla\omega+\operatorname{Ric}^\sharp(\omega)
\]
这样的 Weitzenböck 分解。故“调和形式 + Ricci 非负”类题目，核心不是逐坐标证明，而是：

1. 用交换公式把 Hodge Laplacian 改写为粗 Laplacian 加 Ricci；
2. 对紧致流形积分；
3. 利用每项非负性得到平行性或消失性。

## 符号与验证

若题目给出 \(\eta_{i,jk}\) 的定义，先确认“先 \(j\) 后 \(k\)”还是相反；二阶协变导数的记号在不同教材中经常反序。最稳妥的验证是在正规坐标点把 \(\Gamma=0\) 代入，但保留 \(\partial\Gamma\)，直接与曲率坐标公式比较。
