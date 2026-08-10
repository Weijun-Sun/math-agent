# \(\limsup,\liminf\) 与极限可测性

## 1. 结构公式

对函数列 \(f_n\)，定义
\[
\limsup_{n\to\infty}f_n
=\inf_{k\ge1}\sup_{n\ge k}f_n,
\]
\[
\liminf_{n\to\infty}f_n
=\sup_{k\ge1}\inf_{n\ge k}f_n.
\]

若每个 \(f_n\) 可测，先由 `sup_inf可测性.md` 得到
\[
g_k=\sup_{n\ge k}f_n,\qquad
h_k=\inf_{n\ge k}f_n
\]
可测，再对 \(k\) 取 \(\inf\) 或 \(\sup\)，得到上下极限可测。

## 2. 极限存在时

若 \(f_n(x)\) 对某点 \(x\) 收敛，则
\[
\liminf f_n(x)=\limsup f_n(x)=\lim f_n(x).
\]
在全空间上可把不存在极限的点定义为 \(0\) 或扩展值，从而仍得到可测的极限版本。题目若只要求 a.e. 收敛，应先删去零测异常集。

## 3. 用于事件和集合列

对集合 \(E_n\)，
\[
\limsup E_n=\bigcap_k\bigcup_{n\ge k}E_n
\]
表示属于无穷多个 \(E_n\)；而
\[
\liminf E_n=\bigcup_k\bigcap_{n\ge k}E_n
\]
表示从某个时刻起一直属于 \(E_n\)。指标函数满足相应的 limsup/liminf 关系，这为 Borel-Cantelli 型论证提供入口。

## 4. 证明流程

1. 不要直接处理“极限集合”；先写 \(\limsup/\liminf\) 的可数 \(\sup/\inf\) 公式；
2. 使用水平集判定；
3. 若目标是普通极限，先证明上下极限相等；
4. 若还需积分，先判断是否满足单调性、支配条件或 Fatou 的非负条件。

## 5. 反例与边界

- 点态极限可能不存在，但上下极限始终有定义（扩展值意义下）；
- a.e. 收敛不意味着处处收敛；
- 可测性不自动给出积分收敛；
- \(\limsup(f_n+g_n)\) 通常不能等于 \(\limsup f_n+\limsup g_n\)。

## 6. 启发

面对函数列极限，先把它拆成“尾部上界的下降极限”和“尾部下界的上升极限”。这一步同时解决可测性、事件极限和后续 Fatou/MCT 的接口。
