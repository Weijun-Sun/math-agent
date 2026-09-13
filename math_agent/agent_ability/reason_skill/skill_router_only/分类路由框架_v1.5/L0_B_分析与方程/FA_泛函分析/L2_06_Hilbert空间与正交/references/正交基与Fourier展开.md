# 正交基与Fourier展开

## 板块 1：核心定理与公式闭式
1. **标准正交系/基**：$\{e_n\} \subseteq H$ 标准正交（$\langle e_n, e_m\rangle = \delta_{nm}$）。标准正交基 $\Longleftrightarrow$ 完备标准正交系 $\Longleftrightarrow$ $H = \overline{\mathrm{span}\{e_n\}}$。
2. **Bessel 不等式**：对标准正交系 $\{e_n\}$ 与 $x \in H$，
   $$\sum_n |\langle x, e_n\rangle|^2 \le \|x\|^2$$
   特别地 $\langle x, e_n\rangle \to 0$，且级数 $\sum \langle x, e_n\rangle e_n$ 收敛（系数平方可和）。
3. **Fourier 展开（投影）**：若 $\{e_n\}$ 是标准正交基，则
   $$x = \sum_{n} \langle x, e_n\rangle e_n$$
   部分和 $\sum_{n\le N}\langle x, e_n\rangle e_n$ 是 $x$ 在 $\mathrm{span}\{e_1,\dots,e_N\}$ 上的正交投影。
4. **Parseval 等式**：$\{e_n\}$ 是标准正交基 $\Longleftrightarrow$ 对所有 $x$，
   $$\|x\|^2 = \sum_n |\langle x, e_n\rangle|^2$$
5. **可分性与基的存在**：可分 Hilbert 空间存在可数标准正交基（取可数稠密子集 $\to$ 删线性相关 $\to$ Gram-Schmidt 正交化 $\to$ 完备性由 $\mathrm{span}$ 不变 + 稠密给出）。
6. **Gram-Schmidt 正交化**：$\tilde e_n = x_n - \sum_{k<n}\langle x_n, e_k\rangle e_k$，$e_n = \tilde e_n/\|\tilde e_n\|$，保持张成 $\mathrm{span}\{e_1,\dots,e_n\} = \mathrm{span}\{x_1,\dots,x_n\}$。
7. **经典正交系**：$L^2[0, 2\pi]$ 上 $\{e^{inx}/\sqrt{2\pi}\}_{n\in\mathbb{Z}}$ 是标准正交基；三角函数系 $\{1, \cos nx, \sin nx\}$、Legendre 多项式、Hermite 函数等。

## 板块 2：判定条件与触发特征
- 证明可分 Hilbert 空间存在可数标准正交基（构造：稠密子集 + Gram-Schmidt）；
- Fourier 展开 $x = \sum\langle x, e_n\rangle e_n$ 与 Parseval 等式（范数平方展开）；
- 求某函数/向量在给定正交基下的 Fourier 系数，或判断是否属于给定空间（系数平方可和）；
- 用 Bessel 不等式估计误差、证 $\langle x, e_n\rangle \to 0$；
- 验证某系是否为完备标准正交基（完备性 $\Longleftrightarrow$ 正交补为 $\{0\}$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **基的存在性（构造链）**：
   - **Step 稠密子集**：$H$ 可分 $\Longrightarrow$ 可数稠密子集 $\{x_n\}$；
   - **Step Gram-Schmidt**：删去线性相关项，正交化归一化得标准正交系 $\{e_n\}$；
   - **Step 张成不变**：$\mathrm{span}\{e_n\} = \mathrm{span}\{x_n\}$（正交化保持张成）；
   - **Step 完备性**：$\overline{\mathrm{span}\{e_n\}} = \overline{\mathrm{span}\{x_n\}} = H$（稠密）$\Longrightarrow \{e_n\}$ 是标准正交基。
2. **Fourier 展开收敛（完备性开关）**：
   - **Step 残差正交**：$x - \sum_{n\le N}\langle x, e_n\rangle e_n \perp \mathrm{span}\{e_1,\dots,e_N\}$（正交投影性质）；
   - **Step 完备性**：完备 $\Longrightarrow$ 残差正交于稠密子空间 $\mathrm{span}\{e_n\}$ $\Longrightarrow$ 残差 $= 0$（连续且稠密零）；
   - **Step Parseval**：$\|\sum\langle x,e_n\rangle e_n\|^2 = \sum|\langle x, e_n\rangle|^2$（正交交叉项为 0），取极限 $= \|x\|^2$。
3. **完备性判定**：验证 $\{e_n\}$ 的正交补为 $\{0\}$（若 $\langle x, e_n\rangle = 0$ 对所有 $n$ $\Longrightarrow x = 0$）。

## 板块 4：反例与边界陷阱
- **完备性 $\Longleftrightarrow$ Parseval 等式**：$x = \sum\langle x,e_n\rangle e_n$ 与 $\|x\|^2 = \sum|\langle x,e_n\rangle|^2$ 等价；系数平方可和只给"属于 $H$"，不给"等于 $x$"；
- **Bessel 与 Parseval 的区别**：Bessel 是 $\le$（任何正交系），Parseval 是 $=$（完备正交基）；混用则误判；
- **Gram-Schmidt 保持张成是完备性的关键**：正交化不改变 $\mathrm{span}$，漏掉则"完备基"论证断链；
- **Fourier 展开的收敛论证不能省**：$x - \sum_{n\le N}\langle x,e_n\rangle e_n$ 正交于 span 且完备 $\Longrightarrow$ 残差为 0，这步是展开成立的依据；
- **可分与不可分**：不可分 Hilbert 空间无可数标准正交基；可分性（可数稠密）是构造基的前提。

## 板块 5：经典竞赛范例
**题目**：设 $H$ 为可分无穷维 Hilbert 空间。证明存在标准正交基 $\{e_n\}_{n=1}^\infty$ 使每个 $x \in H$ 有 Fourier 展开 $x = \sum_{n=1}^\infty \langle x, e_n\rangle e_n$ 与 Parseval 等式 $\|x\|^2 = \sum_n |\langle x, e_n\rangle|^2$。
**解析**：
1. $H$ 可分 $\Longrightarrow$ 可数稠密子集 $\{x_n\}$；
2. 从 $\{x_n\}$ 删去线性相关项，用 Gram-Schmidt 正交化归一化得标准正交系 $\{e_n\}$；
3. 正交化保持张成：$\mathrm{span}\{e_n\} = \mathrm{span}\{x_n\}$，取闭包 $H = \overline{\mathrm{span}\{x_n\}} = \overline{\mathrm{span}\{e_n\}}$，$\{e_n\}$ 完备，是基；
4. 对 $x$，令 $s_N = \sum_{n\le N}\langle x, e_n\rangle e_n$。$x - s_N \perp \mathrm{span}\{e_1,\dots,e_N\}$（正交投影性质）；完备性 $\Longrightarrow x - \lim_N s_N \perp \mathrm{span}\{e_n\}$ 且 $\mathrm{span}\{e_n\}$ 稠密 $\Longrightarrow x = \lim_N s_N$；
5. 由正交性 $\|s_N\|^2 = \sum_{n\le N}|\langle x, e_n\rangle|^2$，取极限 $\|x\|^2 = \sum_n |\langle x, e_n\rangle|^2$（Parseval）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
n = sp.Symbol('n', integer=True, positive=True)
# 1) 标准正交基验证：L^2[0,2π] 中 e_n(x)=e^{inx}/sqrt(2π)
#    内积 <e_n, e_m> = δ_nm
m = sp.Symbol('m', integer=True, positive=True)
ip = sp.integrate(sp.exp(sp.I * n * x) * sp.conjugate(sp.exp(sp.I * m * x)), (x, 0, 2 * sp.pi)) / (2 * sp.pi)
# 对具体 n=m=2 与 n=1,m=2 验证归一化与正交性
ip_same = sp.integrate(sp.exp(sp.I * 2 * x) * sp.exp(-sp.I * 2 * x), (x, 0, 2 * sp.pi)) / (2 * sp.pi)
ip_diff = sp.integrate(sp.exp(sp.I * 1 * x) * sp.exp(-sp.I * 2 * x), (x, 0, 2 * sp.pi)) / (2 * sp.pi)
assert sp.simplify(ip_same - 1) == 0          # 归一化 <e2,e2> = 1
assert sp.simplify(ip_diff - 0) == 0          # 正交 <e1,e2> = 0
# 2) Fourier 系数：f(x)=x 在 [0,2π] 上，系数 c_n = <f, e_n>
f = x
c1 = sp.integrate(x * sp.exp(-sp.I * x), (x, 0, 2 * sp.pi)) / sp.sqrt(2 * sp.pi)
c1 = sp.simplify(c1)
print("c_1 =", sp.simplify(c1))
# 3) Parseval 数值验证：f(x)=x，Σ|c_n|^2 = ||f||^2 = ∫x^2 = 8π^3/3
nrm2 = sp.integrate(x**2, (x, 0, 2 * sp.pi))
assert sp.simplify(nrm2 - 8 * sp.pi**3 / 3) == 0
# 前几项 Fourier 系数平方和收敛到 ||f||^2（数值，|c_k|~sqrt(2π)/|k|，尾项≈4π/N）
c = lambda k: complex(sp.integrate(x * sp.exp(-sp.I * k * x), (x, 0, 2 * sp.pi)) / sp.sqrt(2 * sp.pi))
N = 50
S = sum(abs(c(k))**2 for k in range(-N, N + 1))
print("Σ_{|k|<=", N, "}|c_k|^2 ≈", round(S, 4), " ||f||^2 =", round(float(nrm2), 4))
assert abs(S - float(nrm2)) < 0.35            # 尾项≈4π/N≈0.25，部分和逼近 Parseval
print("✅ 标准正交基归一化正交性、Fourier 系数、Parseval 部分和 断言成立")
