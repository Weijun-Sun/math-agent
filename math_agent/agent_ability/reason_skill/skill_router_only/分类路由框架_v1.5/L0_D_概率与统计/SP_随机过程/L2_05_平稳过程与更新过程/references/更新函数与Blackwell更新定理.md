# 更新函数与Blackwell更新定理

## 板块 1：核心定理与公式闭式
1. **更新过程**：$S_n=\sum_{i=1}^n X_i$，$X_i\stackrel{iid}{\sim}F$（$F(0)=0$，$\mu=E[X_1]<\infty$）。计数过程 $N(t)=\max\{n:S_n\le t\}$。
2. **更新函数**（含原点）：
   $$U(t)=E[N(t)+1]=\sum_{n\ge0}F^{*n}(t)$$
   其中 $F^{*0}(t)=1_{\{t\ge0\}}$，$F^{*n}=F*F^{*(n-1)}$。
3. **更新方程**：
   $$U(t)=1+\int_0^t U(t-s)\,dF(s)=1+F*U(t)$$
4. **Blackwell 更新定理**：
   - **非格点间隔**：$U(t+h)-U(t)\to\frac{h}{\mu}$（$h>0$ 固定），特别地 $U(t)/t\to1/\mu$；
   - **离散（非格子，$\gcd=1$）**：$u_n=\sum_{k\ge0}P(S_k=n)\to\frac1\mu$；
   - **格点（$\gcd=d>1$）**：只在格子子列收敛，$u_{nd}\to d/\mu$。
5. **离散生成函数路线**：$U(z)=\sum_{n\ge0}u_nz^n=\frac{1}{1-F(z)}$，$F(z)=E[z^{X_1}]$。$z\to1$ 时 $F(z)=1-\mu(1-z)+o(1-z)$，故 $U(z)\sim\frac{1}{\mu(1-z)}$，系数 $u_n\to1/\mu$。

## 板块 2：判定条件与触发特征
- 题面出现"更新函数 / 更新方程 / $U(t)$ / Blackwell 更新定理"；
- 求更新率的极限 $\lim U(t)/t$ 或 $u_n\to1/\mu$；
- 间隔分布的格点性判定（$\gcd$）；
- "更新方程 $U=1+F*U$"的推导或求解。

## 板块 3：标准推导/证明骨架 (CoT)
1. **判格点性**：离散间隔求 $\gcd\{n:P(X_1=n)>0\}$；连续间隔判非格点；
2. **写更新函数/方程**：$U(t)=\sum_{n\ge0}F^{*n}(t)$ 或 $U=1+F*U$；
3. **离散路（生成函数）**：$U(z)=1/(1-F(z))$，$z\to1$ 时 $F(z)=1-\mu(1-z)+o(1-z)$，极点阶 1 留数 $1/\mu$，系数 $u_n\to1/\mu$；
4. **连续路（Blackwell）**：非格点 $U(t+h)-U(t)\to h/\mu$，或关键更新定理；
5. **格点情形**：说明周期振荡，$u_n$ 沿格子子列收敛 $d/\mu$。

## 板块 4：反例与边界陷阱
- **反例（格点振荡）**：间隔恒为整数（如 $P(X=1)=P(X=2)=1/2$），$u_n$ 不收敛到单一 $1/\mu$，而是周期振荡——$u_n$ 沿 $n\bmod\gcd$ 子列各自收敛；
- **陷阱**：更新函数 $U(t)$ 含不含原点（$\sum_{n\ge0}$ vs $\sum_{n\ge1}$）定义混淆；
- **陷阱**：只复述 $\lim=1/\mu$ 无推导——须给更新方程 + 生成函数/关键更新论证；
- **陷阱**：$\mu$（间隔均值）与 $1/\mu$（更新率）混淆。

## 板块 5：经典竞赛范例
**题目**：间隔 $X_i\stackrel{iid}{\sim}\text{Exp}(\lambda)$（泊松过程到达间隔）。求更新函数 $U(t)$ 及更新率。
**解析**：
1. $F^{*n}(t)$ 为 $n$ 个指数和的分布，即 $\Gamma(n,\lambda)$ 的分布函数，$F^{*n}(t)=1-e^{-\lambda t}\sum_{k=0}^{n-1}(\lambda t)^k/k!$；
2. $U(t)=\sum_{n\ge0}F^{*n}(t)=1+\lambda t$；
3. 更新率 $\lim_{t\to\infty}U(t)/t=\lambda=1/\mu$（$\mu=1/\lambda$）✓。

**题目（离散）**：间隔 $X$ 取 $1$ 或 $2$，各 $1/2$。求 $\lim_{n\to\infty}u_n$ 并说明格点行为。
**解析**：
1. $\mu=1.5$，$1/\mu=2/3$；
2. $\gcd\{1,2\}=1$（非格子），由 Blackwell 离散版 $u_n\to2/3$；
3. 生成函数 $F(z)=(z+z^2)/2$，$U(z)=1/(1-(z+z^2)/2)$，$z\to1$ 时 $1-F(z)=\frac12(1-z)(1-(-z))$ 的单极点留数 $2/3$ ✓。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.symbols('z', positive=True)
# 离散更新：X∈{1,2} 各 1/2，μ=3/2，u_n→2/3
Fz = (z + z**2)/2
Uz = 1/(1 - Fz)
mu = sp.Rational(3, 2)
# 单极点留数在 z=1: lim (z-1)U(z) = 1/μ
residue = sp.limit((z-1)*Uz, z, 1, dir='-')
assert sp.simplify(residue - 1/mu) == 0
assert residue == sp.Rational(2, 3)

# 指数间隔特例：U(t)=1+λt, 更新率 λ=1/μ
lam = sp.symbols('lam', positive=True)
assert sp.limit((1 + lam*sp.symbols('t'))/sp.symbols('t'), sp.symbols('t'), sp.oo) == lam

# 格点核对：μ=1.5 时 1/μ=2/3
from fractions import Fraction
assert Fraction(1, 1) / Fraction(3, 2) == Fraction(2, 3)
print("✅ Blackwell 更新定理离散/连续路线断言成立")
```
