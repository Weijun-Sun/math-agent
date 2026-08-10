# Frobenius 分布可积性

## 问题形式

光滑分布 \(\mathcal D\subset TM\) 给每点一个固定维数的子空间。可积意味着每点附近存在子流形，其切空间恰为 \(\mathcal D\)。题目若只给若干向量场，先确认它们处处线性无关，才能定义固定秩分布。

## 判据

Frobenius 定理：
\[
\mathcal D\ \text{可积}
\iff
[X,Y]\in\Gamma(\mathcal D)
\quad\forall X,Y\in\Gamma(\mathcal D).
\]
即分布对 Lie 括号封闭。

## 解题流程

1. 选局部生成场 \(X_1,\ldots,X_r\)；
2. 计算 \([X_i,X_j]\)；
3. 将括号重新表示为 \(X_k\) 的光滑线性组合；
4. 若闭合，调用 Frobenius 得局部坐标
\[
\mathcal D=\operatorname{span}\{\partial_{x^1},\ldots,\partial_{x^r}\};
\]
5. 积分子流形是固定其余坐标的叶片。

一维分布自动可积，因为 \([fX,gX]\) 仍沿 \(X\)；高维时闭合条件才产生真正障碍。

## Pfaff 形式版本

若 \(\mathcal D=\bigcap_\alpha\ker\omega^\alpha\)，可积性等价于由 \(\omega^\alpha\) 生成的微分形式理想对外微分封闭。实际做题可计算
\[
d\omega^\alpha\equiv0\pmod{\omega^1,\ldots,\omega^q}.
\]
这常比逐个找积分叶更快，尤其是接触结构的反例：\(\omega\wedge d\omega\ne0\) 表明二维积分曲面不存在。

## 证明启发

把“找积分曲面”改写为“消除非交换误差”。若括号不闭合，沿两个分布方向交替移动会产生离开分布的方向，这正是不可积性的几何原因。证明存在局部叶片时，目标不是求显式解，而是构造使分布成为坐标平面的坐标。
