# LOTUS定理与期望方差计算

## 板块 1：核心定理与公式闭式
1. **期望定义**：离散 $E[X] = \sum_i x_i p(x_i)$；连续 $E[X] = \int_{-\infty}^{\infty} x f_X(x) dx$。
2. **LOTUS 定理（Law of the Unconscious Statistician）**：求函数期望时**不需要**先求 $g(X)$ 的分布：
   $$E[g(X)] = \sum_i g(x_i) p(x_i) \quad(\text{离散}), \qquad E[g(X)] = \int_{-\infty}^{\infty} g(x) f_X(x) dx \quad(\text{连续})$$
   同理 $E[g(X,Y)] = \iint g(x,y) f_{X,Y}(x,y) dx\,dy$。
3. **方差公式**：
   $$\mathrm{Var}(X) = E[(X-E[X])^2] = E[X^2] - (E[X])^2$$
4. **线性变换**：$E[aX+b]=aE[X]+b$，$\mathrm{Var}(aX+b)=a^2 \mathrm{Var}(X)$，$\mathrm{SD}(aX+b)=|a|\,\mathrm{SD}(X)$。
5. **标准化变量**：$Z = \dfrac{X-\mu}{\sigma}$ 满足 $E[Z]=0,\ \mathrm{Var}(Z)=1$。
6. **Jensen 不等式**：$g$ 凸时 $E[g(X)] \ge g(E[X])$；$g$ 凹时反向。

## 板块 2：判定条件与触发特征
- 题面要求"求 $E[g(X)]$ / 求 $E[X^2]$ / 求方差"且 $X$ 分布已知；
- 需要先算 $E[X^2]$ 才能得方差（题面给 $E[X]$ 与 $E[X^2]$）；
- 线性变换 $Y=aX+b$ 的均值方差、标准化变量题型。

## 板块 3：标准推导/证明骨架 (CoT)
1. **确认随机变量类型**：离散用求和、连续用积分，并核实概率函数/密度函数在整个支撑上积分为 1；
2. **用 LOTUS 直接算** $E[g(X)] = \int g(x) f_X(x) dx$，不要先求 $g(X)$ 的密度（那会更繁琐）；
3. **求方差三步**：先求 $E[X]$，再求 $E[X^2]=\int x^2 f_X(x)dx$，最后 $\mathrm{Var}(X)=E[X^2]-(E[X])^2$；
4. **线性变换代入**：$E[aX+b]=aE[X]+b$，$\mathrm{Var}(aX+b)=a^2\mathrm{Var}(X)$，注意平方；
5. **回代化简**得到闭式，必要时验证与分布表/已知公式一致。

## 板块 4：反例与边界陷阱
- **反例**：$E[X^2] \neq (E[X])^2$。例如 $X$ 取 $0,1$ 各半，$E[X]=\frac12$，$(E[X])^2=\frac14$，而 $E[X^2]=\frac12$，故 $\mathrm{Var}(X)=\frac14$。
- **陷阱**：$\mathrm{Var}(aX+b)=a^2\mathrm{Var}(X)$ 中 $b$ 完全消失、$a$ 要平方，常被误写成 $a\mathrm{Var}(X)$；
- **陷阱**：期望可能不存在（Cauchy 分布 $\int |x| f dx = \infty$），求方差前必须先确认 $E[X^2]< \infty$；
- **陷阱**：LOTUS 中误用 $E[g(X)]=g(E[X])$，除线性函数外均不成立（Jensen 只给不等式方向）。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 在 $[0,2]$ 上服从均匀分布，求 $E[X^2]$ 与 $\mathrm{Var}(X)$。
**破局证明**：
1. 密度 $f_X(x)=\frac12,\ 0\le x\le 2$；$E[X]=\int_0^2 x\cdot\frac12 dx = 1$；
2. LOTUS：$E[X^2]=\int_0^2 x^2\cdot\frac12 dx = \frac{1}{2}\cdot\frac{x^3}{3}\big|_0^2 = \frac{8}{6}=\frac43$；
3. $\mathrm{Var}(X)=\frac43-1^2=\frac13$。

**题目**：$X$ 服从参数 $\lambda$ 的 Poisson 分布 $P(X=k)=e^{-\lambda}\lambda^k/k!$，求 $\mathrm{Var}(X)$。
**破局证明**：
1. $E[X]=\lambda$（已知）；
2. LOTUS 二阶矩：$E[X^2]=\sum_{k\ge0} k^2 e^{-\lambda}\frac{\lambda^k}{k!} = \lambda + \lambda^2$（利用 $k^2=k(k-1)+k$ 及 $\sum_{k\ge2} e^{-\lambda}\lambda^{k-2}/(k-2)! = 1$）；
3. $\mathrm{Var}(X)=(\lambda+\lambda^2)-\lambda^2=\lambda$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.symbols('x')
# 均匀分布 U[0,2]: E[X]=1, E[X^2]=4/3, Var=1/3
EX = sp.integrate(x * sp.Rational(1, 2), (x, 0, 2))
EX2 = sp.integrate(x**2 * sp.Rational(1, 2), (x, 0, 2))
assert EX == 1
assert EX2 == sp.Rational(4, 3)
assert EX2 - EX**2 == sp.Rational(1, 3)
# Poisson(lambda) 数值验证 Var=lambda (sum k^2*exp(-lam) lam^k/k! = lam+lam^2)
lamv = 3.0
EX2p = sum(k**2 * sp.exp(-lamv) * lamv**k / sp.factorial(k) for k in range(0, 1000))
assert abs(EX2p - (lamv + lamv**2)) < 1e-9
print("✅ 均匀分布与 Poisson 方差断言成立")
```
