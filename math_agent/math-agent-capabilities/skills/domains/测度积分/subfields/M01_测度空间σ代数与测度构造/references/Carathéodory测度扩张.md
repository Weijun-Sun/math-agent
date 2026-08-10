# Carathéodory 测度扩张：从外测度恢复可加性

## 1. 核心问题

外测度 \(\mu^*\) 定义在 \(2^X\) 上，具有单调性和可数次可加的次可加性，但一般不满足
\[
\mu^*(A\cup B)=\mu^*(A)+\mu^*(B).
\]
Carathéodory 的想法不是强迫所有集合可测，而是寻找那些能把任意测试集合 \(B\) 精确切开的集合 \(E\)。

## 2. 可测性判定

\[
E\in\mathcal M
\Longleftrightarrow
\mu^*(B)=\mu^*(B\cap E)+\mu^*(B\setminus E)
\quad\forall B\subseteq X.
\]

次可加性总能给出“\(\le\)”：
\[
\mu^*(B)\le\mu^*(B\cap E)+\mu^*(B\setminus E).
\]
真正需要证明的是反向不等式。题目若只检查某几个 \(B\)，还不能得出 Carathéodory 可测性；量词“所有 \(B\subseteq X\)”是关键。

## 3. 为什么可测集构成 σ-代数

### 补集

\(B\cap E^c=B\setminus E\)，分割等式对 \(E\) 和 \(E^c\) 完全对称。

### 有限交

若 \(E,F\in\mathcal M\)，先用 \(E\) 把 \(B\) 分成 \(B\cap E\) 与 \(B\setminus E\)，再在两块上使用 \(F\) 的分割等式，得到 \(E\cap F\) 也可测。

### 可数并

先对有限不交化
\[
C_1=E_1,\qquad
C_n=E_n\setminus\bigcup_{k<n}E_k
\]
应用有限可加性，再对剩余尾部使用外测度次可加性。令有限并的个数趋于无穷，得到可数并可测。这个“先有限、后取极限”的结构是证明中最容易被省略、却最关键的一步。

## 4. 测度可数可加性

对两两不交的可测集 \(E_n\)，反复使用分割等式得到
\[
\mu^*\left(\bigcup_{n=1}^N E_n\right)
=\sum_{n=1}^N\mu^*(E_n).
\]
再由外测度的次可加性控制尾部，并令 \(N\to\infty\)，得到
\[
\mu\left(\bigcup_{n=1}^\infty E_n\right)
=\sum_{n=1}^\infty\mu(E_n).
\]

## 5. 与 Lebesgue 测度的关系

通常先在区间、矩形或半环上给出长度/体积，再通过覆盖构造外测度。Carathéodory 可测集至少包含 Borel 集，并在加入所有零测集后形成 Lebesgue 完备化。证明平移不变、正则性等性质时，常见路线是：

\[
\text{简单集合不变}
\Rightarrow
\text{覆盖外测度不变}
\Rightarrow
\text{Carathéodory 可测集保持}.
\]

## 6. 常见错误

- 把外测度的次可加写成可加；
- 只对 \(B=X\) 检查分割等式；
- 证明了有限并却没有处理可数并；
- 省略零测子集的完备化，错误地说“所有 Lebesgue 集都是 Borel 集”；
- 在无限值处做非法减法。

## 7. 启发

Carathéodory 判定可看作一个“切割测试”：一个集合可测，当且仅当它对任何测试对象都不产生额外的覆盖损失。这个视角有助于处理新型外测度，而不是死记 Lebesgue 测度的结论。
