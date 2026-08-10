# Bianchi 恒等式：从曲率定义到守恒型约束

## 先统一约定

本卡采用
\[
R(X,Y)Z=\nabla_X\nabla_YZ-\nabla_Y\nabla_XZ-\nabla_{[X,Y]}Z .
\]
若题目采用相反号的曲率定义，所有含 \(R\) 的公式整体变号，但“等于零”的恒等式不变。做计算题时先把题目的 \(R\) 约定写在答案开头；不要把不同教材的指标排列直接拼接。

## 第一 Bianchi 恒等式（代数/循环恒等式）

对无挠联络，
\[
R(X,Y)Z+R(Y,Z)X+R(Z,X)Y=0.
\]
降指标后是
\[
R_{ijkl}+R_{jkil}+R_{kijl}=0
\]
（具体指标位置随 \(R_{ijkl}=g(R(\partial_i,\partial_j)\partial_k,\partial_l)\) 的约定调整）。

### 为什么成立

把 \(R\) 的定义展开，所有二阶导数项按 Jacobi 恒等式
\[
[X,[Y,Z]]+[Y,[Z,X]]+[Z,[X,Y]]=0
\]
成组抵消；剩下的挠率项在无挠条件
\(T(X,Y)=\nabla_XY-\nabla_YX-[X,Y]=0\)
下消失。这个证明比坐标硬展开更稳健，也解释了为什么第一 Bianchi 是“无挠”的曲率约束。

## 第二 Bianchi 恒等式（微分 Bianchi）

\[
(\nabla_XR)(Y,Z)+(\nabla_YR)(Z,X)+(\nabla_ZR)(X,Y)=0.
\]
坐标形式可写成
\[
\nabla_aR_{bcde}+\nabla_bR_{cade}+\nabla_cR_{abde}=0.
\]
活动标架中，若 \(\Omega^i{}_j\) 是曲率二形式，则
\[
D\Omega^i{}_j
=d\Omega^i{}_j+\omega^i{}_k\wedge\Omega^k{}_j
-\Omega^i{}_k\wedge\omega^k{}_j=0.
\]
它是结构方程 \( \Omega=d\omega+\omega\wedge\omega \) 再取外协变导数后的自动结果。

## 缩并 Bianchi 与 Einstein 张量

第二 Bianchi 先对合适的一对指标缩并，再利用 \(R\) 的对称性，得到
\[
\nabla^i\operatorname{Ric}_{ij}=\frac12\nabla_jS,
\qquad
\nabla^i\left(\operatorname{Ric}_{ij}-\frac12Sg_{ij}\right)=0.
\]
因此 Einstein 张量
\[
G_{ij}=\operatorname{Ric}_{ij}-\tfrac12Sg_{ij}
\]
自动无散。遇到“证明某个张量守恒”“说明方程的约束传播”时，优先寻找缩并第二 Bianchi，而不是逐分量求导。

## 解题路由

1. 判断目标是代数循环、协变导数循环，还是缩并后的散度公式。
2. 证明型题优先用 \(R\) 的无坐标定义；只有题目要求分量时才切换到坐标。
3. 计算第一 Bianchi 时先利用
   \(R_{ijkl}=-R_{jikl}\)、\(R_{ijkl}=-R_{ijlk}\)、\(R_{ijkl}=R_{klij}\)
   消去重复分量，再用循环关系。
4. 计算第二 Bianchi 时把 \(\nabla R\) 看成三指标循环，而不是把所有 Christoffel 导数展开。
5. 需要标量结论时明确写出缩并的指标；不能凭“取迹”跳过缩并位置。
6. 若在活动标架中工作，先写 \(d\theta^i+\omega^i{}_j\wedge\theta^j=0\)，再用 \(D\Omega=0\)。

## 高难题启发与失败保护

- “Ricci 是常数/Einstein”并不意味着 \(R\) 平行；应使用第二 Bianchi 判断标量曲率或 Einstein 常数的局部常数性。
- 在维数 \(2,3\) 中 Weyl 张量恒等于零，曲率信息被 Ricci 约束；不要套用 \(n\ge4\) 的 Weyl 分解而漏掉低维退化。
- 非 Levi–Civita 联络若有挠率，第一 Bianchi 会多出 \(\nabla T\) 与 \(T*T\) 项；看到“仿射联络”不能默认无挠。
- 符号检查的低成本办法：对常截面曲率模型代入，第一、第二 Bianchi 必须恒等成立；对欧氏空间则所有项均为零。
