# 外微分 \(d\) 及 \(d^2=0\)

## 局部公式

若
\[
\omega=\sum_I f_I\,dx^{i_1}\wedge\cdots\wedge dx^{i_k},
\]
则
\[
d\omega=\sum_I df_I\wedge dx^{i_1}\wedge\cdots\wedge dx^{i_k}.
\]
外微分把 \(k\)-形式变为 \((k+1)\)-形式，满足分次 Leibniz 法则：
\[
d(\omega\wedge\eta)=d\omega\wedge\eta+(-1)^k\omega\wedge d\eta.
\]

## \(d^2=0\)

对函数是混合偏导交换与楔积反对称抵消；对一般形式逐项应用同一机制。这个恒等式意味着
\[
\operatorname{im}d\subset\ker d,
\]
从而可以定义 de Rham 上同调。

## 计算流程

1. 把系数和基楔积分离；
2. 只对系数函数求导；
3. 按固定顺序整理楔积；
4. 删除重复基元；
5. 检查 \(d^2\omega=0\) 作为符号自检。

## 结构启发

判断闭形式先算 \(d\omega\)，判断恰当性不能只看 \(d\omega=0\)，还要考虑区域拓扑。拉回与外微分交换：
\[
d(F^*\omega)=F^*(d\omega),
\]
这是把局部形式性质搬到参数域和证明同伦不变性的关键。
