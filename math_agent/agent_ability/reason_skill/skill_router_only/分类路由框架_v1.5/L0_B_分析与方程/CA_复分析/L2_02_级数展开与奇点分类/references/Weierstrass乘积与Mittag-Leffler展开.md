# Weierstrass乘积与Mittag-Leffler展开

## 板块 1：核心定理与公式闭式
1. **Weierstrass 初等因子**：
   $$E_p(w) = (1-w) \exp\left(w + \frac{w^2}{2} + \cdots + \frac{w^p}{p}\right)$$
   满足 $E_p$ 在 $w=1$ 有唯一零点（一阶），且 $|E_p(w)-1| \le C |w|^{p+1}$（$|w|\le 1/2$），保证乘积的收敛性。
2. **Weierstrass 乘积定理**：设 $\{a_n\}$ 是趋于 $\infty$ 的复数序列（$a_n\ne 0$），$p$ 使 $\sum_n (r/|a_n|)^{p+1} < \infty$（$r>0$ 任意固定），则
   $$f(z) = z^m e^{g(z)} \prod_{n} E_p\left(\frac{z}{a_n}\right)$$
   是以 $\{a_n\}$（连同 $0$ 的重数 $m$）为零点的整函数，$g$ 为任意整函数。
3. **常见整函数乘积**：
   $$\sin z = z\prod_{n=1}^\infty \left(1 - \frac{z^2}{n^2\pi^2}\right), \qquad \frac{\sin \pi z}{\pi z} = \prod_{n=1}^\infty\left(1 - \frac{z^2}{n^2}\right)$$
4. **Mittag-Leffler 定理**：设 $\{b_n\}$ 是趋于 $\infty$ 的极点列，$P_n\left(\frac{1}{z-b_n}\right)$ 是给定主部，则存在亚纯函数以 $\{b_n\}$ 为极点、主部恰为 $P_n$：
   $$f(z) = \sum_n \left[P_n\left(\frac{1}{z-b_n}\right) - Q_n(z)\right]$$
   其中 $Q_n$ 是修正多项式（$P_n$ 的 Taylor 展开截断），使余项在紧集上收敛（修正项是收敛的生命线）。
5. **常用例子**：极点在 $n$、留数 $n$ 的亚纯函数
   $$f(z) = \sum_{n=-\infty}^\infty \left(\frac{n}{z-n} + 1 + \frac{z}{n}\right) \quad (n=0 \text{ 项理解为 } \frac{0}{z} \text{ 的极限} \to 0)$$
   这里 $+1+\frac{z}{n}$ 是必要的收敛修正。

## 板块 2：判定条件与触发特征
- 要求构造以给定点列为零点集的整函数（Weierstrass 乘积）；
- 要求构造以给定点列为极点且主部/留数给定的亚纯函数（Mittag-Leffler）；
- 由零点集与增长阶重构整函数（Hadamard 分解——Weierstrass 乘积 + $e^P$，$\deg P \le \lfloor \rho \rfloor$）；
- 验证构造的级数/乘积是否收敛。

## 板块 3：标准推导/证明骨架 (CoT)
1. **Weierstrass 乘积**：
   ① 列出零点 $a_n$（含重数，零点 $0$ 用 $z^m$ 提出）；② 选 $p$ 使 $\sum 1/|a_n|^{p+1}$ 收敛；③ 写 $f = z^m e^{g(z)}\prod E_p(z/a_n)$；④ 验证收敛性（用 $|E_p(w)-1|\le C|w|^{p+1}$）。
2. **Mittag-Leffler 展开**：
   ① 列出极点 $b_n$ 与主部 $P_n$；② 对每个 $P_n$ 做 Taylor 截断得到修正多项式 $Q_n$，使 $P_n - Q_n = O(1/n^2)$；③ 写 $f = \sum_n [P_n - Q_n]$；④ 验证紧集上一致收敛（逐项界 $\sum 1/n^2 < \infty$）。

## 板块 4：反例与边界陷阱
- **漏修正项必发散**：$\sum \frac{n}{z-n}$ 发散，必须加 $\sum \left(1 + \frac{z}{n}\right)$ 修正才收敛——修正项是收敛的生命线；
- **$E_p$ 的 $p$ 选太小**：$\sum 1/|a_n|^{p+1}$ 必须收敛，$p$ 不够大则乘积发散；
- **零点与极点混淆符号**：Weierstrass 处理零点（$E_p$ 在 $a_n$ 为 0），Mittag-Leffler 处理极点（主部在 $b_n$ 有奇异性），两者方向相反。

## 板块 5：经典竞赛范例
**题目**：求 $\sin z$ 的 Weierstrass 乘积分解。
**解析**：
1. $\sin z$ 的零点为 $z = n\pi$（$n\in\mathbb{Z}$），其中 $z=0$ 是一阶零点，其余 $\pm n\pi$ 各一阶；
2. 提出 $z$：$\sin z = z\prod_{n=1}^\infty \left(1 - \frac{z^2}{n^2\pi^2}\right)$（把 $\pm n\pi$ 配对，$E_1(w) = (1-w)e^w$ 退化为 $1 - z^2/(n\pi)^2$，因 $p=1$ 够用且 $e^{z/n\pi}\cdot e^{-z/n\pi}$ 抵消）；
3. 该乘积在任意紧集上一致收敛（$\sum 1/n^2$ 收敛），故给出 $\sin z$ 的整函数乘积分解。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
n = sp.symbols('n', positive=True)
# 验证 sin z 乘积分解前几项与幂级数一致
prod = z * sp.product(1 - z**2/(sp.pi**2*n**2), (n, 1, 5))
series_sin = sp.series(sp.sin(z), z, 0, 5).removeO()
series_prod = sp.series(prod, z, 0, 5).removeO()
assert sp.simplify(series_sin - series_prod) == 0
print("✅ sin z 的 Weierstrass 乘积前几项与幂级数一致")
```
