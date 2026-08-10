# 总曲率、Fenchel 定理与旋转指标

## 总曲率

对分段 \(C^2\) 正则曲线，
\[
\mathcal K(\gamma)=\int_\gamma\kappa\,ds
=\int_I\kappa(t)\|\gamma'(t)\|\,dt.
\]
角点若被纳入总转角，需要另加切向量跳变的外角；若题目只定义光滑段积分，则不要擅自加入。整体缩放 \(\gamma\mapsto R\gamma\) 不改变 \(ds\,\kappa\)，所以总曲率是尺度不变量。

## Fenchel 下界的核心思想

闭合正则空间曲线满足
\[
\int_\gamma\kappa\,ds\ge2\pi.
\]
弧长参数下 \(T(s)\in S^2\)，且
\[
\operatorname{Length}(T)=\int\|T'(s)\|ds=\int\kappa\,ds.
\]
因此把三维曲线问题转为单位球面闭曲线长度问题。球面闭曲线长度至少为 \(2\pi\)，即得下界。等号分析要追踪球面上的大圆条件，通常迫使原曲线为平面凸型。

## 平面旋转指标

选定平面定向并写
\[
T(s)=(\cos\theta(s),\sin\theta(s)),\qquad
\kappa_{\rm sgn}=\theta'(s).
\]
闭合正则平面曲线的
\[
\operatorname{ind}(T)=\frac{\theta(L)-\theta(0)}{2\pi}\in\mathbb Z.
\]
简单闭曲线的指标按方向为 \(\pm1\)，自交曲线可能有更高整数。若曲率符号改变，\(\theta\) 仍可连续提升，但不能把 \(\int|\theta'|\) 与 \(\Delta\theta\) 混为一谈。

## 解题路由

1. 先检查闭合性 \(\gamma(0)=\gamma(L)\) 和切向量拼接。
2. 只问下界：构造切向量球面像，计算其长度。
3. 只问平面转角：选择连续切向角 \(\theta\)，使用 \(\Delta\theta/(2\pi)\)。
4. 只问凸闭曲线的总曲率：利用切向量连续覆盖单位圆一次，直接积分 \(d\theta\)。
5. 问等号：追踪球面等长条件，并补上嵌入/凸性假设。

## 区分总曲率与有向总转角

\(\int\kappa\,ds\ge0\) 不区分方向；平面有向积分
\[
\int\kappa_{\rm sgn}ds=2\pi\,\operatorname{ind}(T)
\]
可因反向绕行或自交而抵消。题目出现“旋转次数/转角”时必须使用有向曲率，出现“总曲率”时使用绝对曲率。

## 假设检查

非闭曲线不能直接使用 Fenchel 下界；仅有闭合参数区间而无切向量连续拼接，可能存在角点。凸性应说明严格凸、弱凸还是带自交；等号结论依赖正则性和嵌入条件。
