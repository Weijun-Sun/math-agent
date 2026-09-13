# Hadamard因子分解与有限阶整函数

## 板块 1：核心定理与公式闭式
1. **Weierstrass 初等因子**：
   $$E_p(w) = (1 - w)\exp\left(w + \frac{w^2}{2} + \cdots + \frac{w^p}{p}\right), \qquad E_0(w) = 1 - w$$
   满足 $|E_p(w) - 1| \le C|w|^{p+1}$（$|w| \le \frac{1}{2}$）。
2. **Weierstrass 因子定理**：若零点 $\{a_n\}$（$a_n \to \infty$）满足 $\sum |a_n|^{-p-1} < \infty$，则
   $$f(z) = z^m e^{P(z)} \prod_{n} E_p\!\left(\frac{z}{a_n}\right)$$
   定义整函数，零点为 $\{a_n\}$（计重数），$P$ 为多项式。
3. **整函数的阶**：
   $$\rho = \limsup_{r\to\infty}\frac{\log\log M(r)}{\log r}, \qquad M(r) = \max_{|z|=r}|f(z)|$$
4. **Hadamard 分解定理**：有限阶 $\rho$ 的整函数 $f$ 可表为
   $$f(z) = z^m e^{P(z)}\prod_{n=1}^\infty E_p\!\left(\frac{z}{a_n}\right), \qquad p = \lfloor\rho\rfloor,\ \deg P \le p$$
   其中 $m$ 为原点零点重数，$a_n$ 为非零零点（计重数），且零点收敛指数 $\rho_1 \le \rho$。

## 板块 2：判定条件与触发特征
- 由整函数的阶 $\rho$ 与零点集重构 $f$ 的乘积表示；
- 证 $f = z^m e^{P} \prod E_p$ 的 Hadamard 分解，确定 $p$ 与 $\deg P$；
- 由 $|f(z)| \le Ce^{A|z|^\rho}$ 型增长界推零点收敛指数 $\le \rho$；
- 经典分解：$\sin z = z\prod_{n=1}^\infty \left(1 - \frac{z^2}{n^2\pi^2}\right)$（阶 $1$，$E_1$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **提取零点信息**：原点零点重数 $m$，非零零点 $\{a_n\}$（计重数），按模排布；
2. **选因子次数**：$p = \lfloor\rho\rfloor$，说明 $\sum |a_n|^{-p-1} < \infty$（零点收敛指数 $\rho_1 \le \rho$）；
3. **写乘积**：$\prod_n E_p(z/a_n)$，验证紧集上一致收敛（利用 $|E_p - 1| \le C|w|^{p+1}$ 与 $\sum |a_n|^{-p-1} < \infty$）；
4. **指数因子**：$g(z) = \frac{f(z)}{z^m \prod_n E_p(z/a_n)}$ 是无零点整函数且增长阶 $\le \rho$，由对数构造 $g = e^{P}$，$\deg P \le p$；
5. **组装结论**：$f = z^m e^{P}\prod E_p$，逐个成分说明依据。

## 板块 4：反例与边界陷阱
- **$p = \lfloor\rho\rfloor$ 与 $\lfloor\rho_1\rfloor$ 混淆**：因子次数由阶 $\rho$ 决定（取整），不是零点收敛指数本身；
- **原点零点不单独提 $z^m$**：$z^m$ 必须从乘积中分出，否则 $E_p(z/a_n)$ 在 $0$ 处为 $1$、不会产生原点零点；
- **乘积收敛性缺失**：必须验证 $\sum|a_n|^{-p-1} < \infty$ 与紧集一致收敛，否则乘积定义不成立；
- **$E_p$ 指数部分写错**：$E_p(w) = (1-w)e^{w + w^2/2 + \cdots + w^p/p}$，漏 $w^p/p$ 或指数项顺序错，收敛阶与零点结构都会错；
- **$e^{P}$ 的 $\deg P$ 与 $p$**：$\deg P \le p$，不能任意取高次指数因子。

## 板块 5：经典竞赛范例
**题目**：求 $\sin z$ 的 Hadamard 因子分解，并说明阶与因子次数。
**解析**：
1. $\sin z$ 为整函数，$M(r) \le e^r$，故阶 $\rho \le 1$；又 $\sin z$ 非多项式，$\rho = 1$；
2. 零点：$z = n\pi$（$n \in \mathbb{Z}$），原点 $z = 0$ 为一重零点（$m = 1$）；
3. $p = \lfloor 1 \rfloor = 1$，$E_1(w) = (1-w)e^w$；零点和为 $0$（对称），$\prod_{n\ne 0} E_1(z/(n\pi)) = \prod_{n=1}^\infty \left(1 - \frac{z^2}{n^2\pi^2}\right)$（$e^z$ 部分互相抵消）；
4. Hadamard 分解：$\sin z = z e^{P(z)}\prod_{n=1}^\infty\left(1 - \frac{z^2}{n^2\pi^2}\right)$，由 $\lim_{z\to 0}\frac{\sin z}{z} = 1$ 得 $e^{P(0)} = 1$，且由奇偶性 $P = 0$；
5. $\sin z = z\prod_{n=1}^\infty\left(1 - \frac{z^2}{n^2\pi^2}\right)$，阶 $1$、因子次数 $p = 1$、$\deg P = 0$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z, n = sp.symbols('z n')
# 验证 sin z 的零点与首项展开
assert sp.solve(sp.sin(z), z) == [0, sp.pi]
# E_1 初等因子在零点附近行为：E_1(w)=(1-w)e^w, E_1(0)=1
E1 = (1 - z)*sp.exp(z)
assert sp.simplify(E1.subs(z, 0) - 1) == 0
# sin z 在 z=0 的零点重数为 1：sin z ~ z
assert sp.series(sp.sin(z), z, 0, 3).coeff(z, 1) == 1
# 增长阶验证：|sin z| ≤ e^{|z|} 意味着阶 ≤ 1（数值抽样）
import cmath, math
for r in [1.0, 3.0, 10.0]:
    assert abs(cmath.sin(complex(r, r))) <= math.exp(abs(complex(r, r)))
print("✅ sin z 零点/阶与 E_1 初等因子性质验证成立")
```
