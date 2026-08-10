# Morse 理论：临界点与 Morse 不等式

## 临界点与指数

光滑函数 \(f:M\to\mathbb R\) 的临界点满足 \(df_p=0\)。若 Hessian 在切空间上非退化，则为 Morse 临界点。Morse 指数 \(\lambda(p)\) 是 Hessian 负特征值个数。

Morse 引理给出局部坐标
\[
f=f(p)-x_1^2-\cdots-x_\lambda^2
+x_{\lambda+1}^2+\cdots+x_n^2.
\]
这说明临界点附近拓扑变化只由指数决定。

## Morse 复形与不等式

对适当的 Morse 函数，令 \(m_i\) 为指数 \(i\) 临界点数，\(b_i\) 为 Betti 数，则
\[
m_i\ge b_i,\qquad
\sum_i(-1)^im_i=\chi(M).
\]
更强的 Morse 不等式来自由梯度流线构造的 Morse 复形，其同调等于流形同调。

## 解题流程

1. 解 \(df=0\) 找临界点；
2. 写 Hessian，判定非退化；
3. 数负特征值确定指数；
4. 用指数分配胞腔/处理拓扑变化；
5. 用 Betti 数和 Euler 示性数做一致性检查。

## 高难题启发

如果直接计算全局同调困难，先寻找一个“好函数”并控制临界点。若题目问拓扑下界，临界点数通常比直接构造链复形容易。非紧流形需检查 proper/Morse exhaustion 条件；退化临界点不能直接套 Morse 引理。
