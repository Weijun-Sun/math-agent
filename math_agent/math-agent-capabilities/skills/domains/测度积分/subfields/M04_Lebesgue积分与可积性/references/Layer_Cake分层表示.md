# Layer-Cake 分层表示

## 1. 点态层析恒等式

对 \(f:X\to[0,\infty]\)，逐点有
\[
f(x)=\int_0^\infty\mathbf1_{\{f(x)>t\}}\,dt.
\]
因为 \(\mathbf1_{\{f(x)>t\}}\) 在 \(0\le t<f(x)\) 时为 1，在其余 t 时为 0；若 \(f(x)=\infty\)，右侧为无穷。

## 2. 严格证明

定义
\[
H(x,t)=\mathbf1_{\{(x,t):0\le t<f(x)\}}.
\]
若 f 可测，则集合
\[
\{(x,t):t<f(x)\}
\]
在 \(X\times(0,\infty)\) 上可测，因此 H 非负可测。由 Tonelli：
\[
\int_X f\,d\mu
=\int_X\int_0^\infty H(x,t)\,dt\,d\mu(x)
\]
\[
=\int_0^\infty\int_XH(x,t)\,d\mu(x)\,dt
=\int_0^\infty\mu(\{f>t\})\,dt.
\]

这里不能直接说“交换积分显然合法”：必须指出 H 非负，所以使用 Tonelli，而不是需要 \(H\in L^1\) 的 Fubini。

## 3. \(L^p\) 版本

令 \(g=|f|^p\)：
\[
\int|f|^p\,d\mu
=\int_0^\infty
\mu(\{|f|^p>u\})\,du.
\]
令 \(u=t^p\)，得到
\[
\int|f|^p\,d\mu
=p\int_0^\infty
t^{p-1}\mu(\{|f|>t\})\,dt.
\]

## 4. 加权版本和积分分部

若 \(\Phi:[0,\infty)\to[0,\infty)\) 绝对连续、\(\Phi(0)=0\)，则形式上
\[
\Phi(f(x))
=\int_0^{f(x)}\Phi'(t)\,dt
=\int_0^\infty\Phi'(t)\mathbf1_{\{f>t\}}\,dt.
\]
在非负可测条件下再用 Tonelli：
\[
\int\Phi(f)\,d\mu
=\int_0^\infty\Phi'(t)\mu(\{f>t\})\,dt.
\]
这能处理熵、幂函数和 Orlicz 型估计。

## 5. 典型应用

- 计算非负函数积分；
- 从尾分布推导 \(L^p\)；
- 证明概率变量期望尾积分；
- 估计最大函数和弱型算子；
- 把复杂的空间积分转成一维分布函数积分。

## 6. 失败分支

- 有符号 f 不能直接套用；先对 \(f^+\)、\(f^-\) 或 \(|f|\)；
- 若 \((x,t)\) 可测性没有建立，Tonelli 前提缺失；
- 对一般 \(\Phi\) 需要单调/绝对连续等条件；
- 得到的积分可能为 \(+\infty\)，不能擅自写成有限值。

## 7. 启发

Layer-Cake 的思想是把函数的“高度”拆成水平薄片。看到“尾部、分布函数、\(L^p\)、期望、层析”关键词时，先寻找这条坐标变换。
