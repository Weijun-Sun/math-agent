# 单调收敛定理（Monotone Convergence Theorem, MCT）

## 1. 识别信号与结论边界

看到非负可测函数列满足
\[
0\le f_1\le f_2\le\cdots,\qquad f_n(x)\uparrow f(x)
\]
（逐点或几乎处处）时，优先走 MCT：
\[
\int_X f_n\,d\mu \uparrow \int_X f\,d\mu.
\]
两边允许取 \(+\infty\)。MCT 的强处在于它不需要有限测度空间，也不需要先找到一个统一的 \(L^1\) 支配函数。

“单调”必须是函数的点态单调，而不是数列 \(\int f_n\) 单调；“非负”也不能省略。若函数有符号，先考虑正负部分、平移或截断，不能直接把 MCT 套在 \(f_n\) 上。

## 2. 证明骨架（从积分定义出发）

记 \(I_n=\int f_n\)。单调性给出 \(I_n\uparrow L\le\int f\)。关键是证 \(L\ge\int f\)。

取任意非负简单函数
\[
\varphi=\sum_{j=1}^m a_j\mathbf 1_{A_j},\qquad 0\le\varphi\le f,
\]
和 \(0<c<1\)。定义
\[
A_n=\{x:f_n(x)\ge c\varphi(x)\}.
\]
由于 \(f_n(x)\uparrow f(x)\) 且 \(\varphi(x)\le f(x)\)，在 \(f(x)>0\) 的点上最终会有 \(f_n\ge c\varphi\)；因此 \(A_n\uparrow X\)（忽略零测集和 \(\varphi=0\) 的点）。于是
\[
\int f_n\ge\int_{A_n}f_n\ge c\int_{A_n}\varphi.
\]
简单函数的积分对递增集合连续：
\[
\int_{A_n}\varphi=\sum_j a_j\mu(A_n\cap A_j)
\uparrow\sum_j a_j\mu(A_j)=\int\varphi.
\]
令 \(n\to\infty\)，得 \(L\ge c\int\varphi\)。再令 \(c\uparrow1\)，并对所有 \(\varphi\le f\) 取上确界，利用 Lebesgue 积分定义：
\[
L\ge\sup_{0\le\varphi\le f,\ \varphi\text{ 简单}}\int\varphi=\int f.
\]
故 \(L=\int f\)。

若只在 a.e. 集合上单调，先删去零测异常集；积分不受影响。

## 3. 立即可派生的三种用法

### 3.1 截断与有限化

对任意 \(f\ge0\)，
\[
f^{(N)}=\min(f,N)\mathbf1_{E_N},\qquad E_N\uparrow X
\]
只要 \(f^{(N)}\uparrow f\)，就有 \(\int f^{(N)}\uparrow\int f\)。常见的双截断是
\[
f_N=\min(f,N)\mathbf1_{\{|x|\le N\}}.
\]
它把无限值、无穷区域同时压到有限问题，是证明一般结论和构造逼近序列的默认工具。

### 3.2 非负级数逐项积分

若 \(u_k\ge0\) 可测，令 \(S_N=\sum_{k=1}^Nu_k\)。则 \(S_N\uparrow S=\sum_{k\ge1}u_k\)，从而
\[
\int S=\lim_N\int S_N=\lim_N\sum_{k=1}^N\int u_k
=\sum_{k=1}^\infty\int u_k.
\]
不要求右端有限；这其实是 MCT 在“离散指标空间”上的 Tonelli 形式。

### 3.3 交换两个极限

若 \(f_{n,m}\ge0\)，可先对 \(m\) 取递增极限再对 \(n\) 取极限。能否交换次序，取决于是否能把两次过程都表示成递增网列；若没有二重单调性，不要臆断
\(\lim_n\lim_m\int f_{n,m}=\lim_m\lim_n\int f_{n,m}\)。

## 4. 题目规划模板（但不是机械套用）

1. 写清楚收敛类型：\(f_n\uparrow f\) 是处处还是 a.e.。
2. 检查 \(f_n\ge0\)；若不满足，尝试 \(f_n+C\)（只有在能找到同一个可积或有限的 \(C\) 时才安全）或拆 \(f_n^\pm\)。
3. 若极限函数写成 \(\sup_n f_n\)、无穷和或截断极限，直接构造递增部分和/截断列。
4. 先得到 \(\lim\int f_n\le\int f\) 的显然方向，再用简单函数下逼近完成反向不等式。
5. 若题目要求 \(L^1\) 收敛，MCT 本身不够；改用 DCT、Scheffé，或对 \(|f_n-f|\) 另造单调列。

## 5. 常见失败与迁移

- **有符号列**：例如 \(f_n=(-1)^n g\) 没有单调性；应先判断绝对收敛或用 DCT。
- **只有积分单调**：积分数值单调不推出函数列点态单调。
- **上升到不可测极限**：可测函数的点态上确界可测，但必须明确写出。
- **有限测度误用**：MCT 不依赖 \(\mu(X)<\infty\)，不要额外添加无用条件。
- **想证明等式却只有 Fatou 条件**：MCT 给等式是因为有真实的单调逼近；若单调性缺失，转向 Fatou 只能得到不等式。

## 6. 可迁移的解题洞见

MCT 的本质是“把目标函数从下方逐步揭露”。看到难以处理的非负对象 \(f\)，问：

- 能否用有限和、有限支集或幅值截断构造 \(f_N\uparrow f\)？
- 能否把二维/参数问题改写成对一个指标的递增部分和？
- 能否先证明简单函数或紧支集情形，再用 MCT 放开限制？

这类改写通常比直接估计极限误差更稳健，也是从初等积分过渡到测度论证明的核心策略。
