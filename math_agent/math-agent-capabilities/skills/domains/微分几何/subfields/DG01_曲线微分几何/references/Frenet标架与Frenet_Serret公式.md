# Frenet 标架与 Frenet–Serret 公式

## 构造

在弧长参数 \(s\) 下，且 \(\kappa=\|T'\|>0\)：
\[
T=\gamma',\qquad N=\frac{T'}{\|T'\|},\qquad B=T\times N.
\]
\((T,N,B)\) 是正交右手标架。任意参数下先取 \(T=\gamma'/\|\gamma'\|\)，再用 \(d/ds=\|\gamma'\|^{-1}d/dt\)。

## Frenet–Serret 方程

\[
\boxed{
T'=\kappa N,\qquad
N'=-\kappa T+\tau B,\qquad
B'=-\tau N
}
\]
撇号表示对弧长求导。矩阵形式为
\[
\frac d{ds}\begin{pmatrix}T\\N\\B\end{pmatrix}
=
\begin{pmatrix}
0&\kappa&0\\-\kappa&0&\tau\\0&-\tau&0
\end{pmatrix}
\begin{pmatrix}T\\N\\B\end{pmatrix}.
\]
系数矩阵反对称，所以若初始标架正交，沿曲线始终正交。

## 推导策略

1. \(T\cdot T=1\Rightarrow T'\perp T\)，定义 \(T'=\kappa N\)。
2. 对 \(T\cdot N=0\) 求导，得到 \(N'\) 的 \(T\)-分量为 \(-\kappa\)。
3. \(N'\perp N\)，剩余分量只能沿 \(B\)，定义其系数为 \(\tau\)。
4. 对 \(B=T\times N\) 求导，得到 \(B'=-\tau N\)。

## 任意参数的转换

若题目给 \(\gamma(t)\)，先计算 \(v=\|\gamma'(t)\|\)。所有 Frenet 导数都要用
\[
\frac d{ds}=\frac1v\frac d{dt}.
\]
直接写 \(T_t=\kappa N\) 是常见错误；正确的是 \(T_t=v\kappa N\)。

## 几何读法

\(T\) 是运动方向，\(N\) 是切向弯曲方向，\(B\) 是密切平面的法向，\(\kappa^{-1}\) 是曲率半径，\(\tau\) 是密切平面旋转速率。若 \(\tau=0\)，\(B\) 固定；若 \(\kappa=0\)，\(N,B\) 不由 Frenet 规则定义。

## 证明与构造

证明某向量场 \(D\) 固定时，直接展开 \(D'\) 并代入三条方程。给定 \(\kappa,\tau\) 构造曲线时，把方程看作正交矩阵值 ODE，先解标架，再积分 \(\gamma'=T\)。

## 符号约定

若教材定义 \(B=N\times T\)，则 \(B\) 和 \(\tau\) 的符号会改变。解答开头写明 \(B=T\times N\) 即可避免“答案差一个负号”的伪矛盾；\(\kappa\) 始终取非负几何曲率。
