# Cartan 结构方程与活动标架

## 活动标架

取局部正交标架 \(\{e_i\}\) 及对偶余标架 \(\{\theta^i\}\)。定义联络 1-形式 \(\omega^i{}_j\)：
\[
\nabla e_j=\omega^i{}_j e_i,\qquad
\omega_{ij}=-\omega_{ji}.
\]

## 两条结构方程

无挠时 Cartan 第一结构方程：
\[
d\theta^i+\omega^i{}_j\wedge\theta^j=0.
\]
曲率 2-形式：
\[
\Omega^i{}_j=d\omega^i{}_j+\omega^i{}_k\wedge\omega^k{}_j.
\]
这是第二结构方程。

## 计算流程

1. 选适应对称性的正交标架；
2. 用第一方程解 \(\omega^i{}_j\)；
3. 代入第二方程求 \(\Omega^i{}_j\)；
4. 从 \(\Omega\) 读出 Riemann 分量、截面曲率和 Ricci 缩并；
5. 用 \(\omega_{ij}=-\omega_{ji}\) 检查。

## 高难题优势

球面、双曲空间、旋转对称度量和左不变度量中，活动标架能把大量 Christoffel 指标压缩成少数结构常数。结构方程还把无挠性、曲率和 Bianchi 恒等式统一在外微分语言中。

## 选标架的原则

不要先随意正交化再计算。应让余标架直接吸收度量系数。例如
\[
g=dr^2+\phi(r)^2g_{S^{n-1}}
\]
可取 \(\theta^0=dr,\ \theta^\alpha=\phi\,\bar\theta^\alpha\)。这样 \(d\theta^\alpha\) 中只出现 \(\phi'/\phi\)，径向与球面方向自动分离。对左不变度量，则让 \(e_i\) 来自 Lie 代数基，结构常数代替坐标偏导。

## 从结构方程读出曲率

若
\[
\Omega^i{}_j=\frac12R^i{}_{jkl}\,\theta^k\wedge\theta^l,
\]
则对正交标架
\[
K(e_k,e_l)=\langle R(e_k,e_l)e_l,e_k\rangle
\]
可由 \(\Omega^i{}_j(e_k,e_l)\) 直接读出。计算时要注意二形式展开的 \(1/2\) 与楔积反对称，不能把系数当成 \(R^i{}_{jkl}\) 而漏掉排列因子。

## 带挠扩展

一般联络的第一结构方程是
\[
d\theta^i+\omega^i{}_j\wedge\theta^j=T^i,
\]
其中 \(T^i\) 是挠率二形式。题目若只说“联络”而未说 Levi–Civita，必须先检查 \(T^i\) 是否为零；否则直接写右端为零会把问题改成另一个联络。

## 二阶结构方程与 Bianchi

对曲率二形式取外协变导数：
\[
D\Omega^i{}_j=0.
\]
这就是第二 Bianchi；对第一结构方程取 \(d\) 则得到包含 \(DT^i\) 的第一 Bianchi。活动标架方法的价值不只是少算指标，而是把“无挠—曲率—守恒”变成同一套外微分运算。

## 计算检查

- 检查 \(\omega_{ij}=-\omega_{ji}\)；
- 检查 \(\Omega_{ij}=-\Omega_{ji}\)；
- 对常曲率模型，\(\Omega^i{}_j=K\,\theta^i\wedge\theta^j\)（按约定可能差一个负号）；
- 用 \(d^2\theta^i=0\) 和 \(D\Omega=0\) 做低成本一致性校验；
- 若最终出现未消去的坐标依赖，先确认标架是否真的正交以及 \(\bar\omega^\alpha{}_\beta\) 的符号约定。
