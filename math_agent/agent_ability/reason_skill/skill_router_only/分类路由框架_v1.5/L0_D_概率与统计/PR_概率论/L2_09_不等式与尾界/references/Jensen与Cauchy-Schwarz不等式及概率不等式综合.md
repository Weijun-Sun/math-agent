# Jensen与Cauchy-Schwarz不等式及概率不等式综合

## 板块 1：核心定理与公式闭式
1. **Jensen 不等式**：若 $\varphi$ 为凸函数且 $E[\varphi(X)]<\infty$，则
   $$\varphi\big(E[X]\big) \le E\big[\varphi(X)\big]$$
   若 $\varphi$ 为**凹**函数，不等号反向：$\varphi(E[X]) \ge E[\varphi(X)]$。
2. **Cauchy-Schwarz 不等式**：
   $$\big(E[XY]\big)^2 \le E[X^2]\,E[Y^2]$$
   推论：$|\text{Cov}(X,Y)| \le \sigma_X \sigma_Y$，等号当且仅当 $Y = aX+b$（几乎必然）时取到。
3. **Hölder 不等式**：对 $p,q>1,\ 1/p+1/q=1$，
   $$E|XY| \le \big(E|X|^p\big)^{1/p}\big(E|Y|^q\big)^{1/q}$$
4. **Lyapunov 矩不等式**：对 $0<r\le s$，$\big(E|X|^r\big)^{1/r} \le \big(E|X|^s\big)^{1/s}$。即 $E|X|^r \le \big(E|X|^s\big)^{r/s}$；特别 $E[X^2]\ge (E[X])^2$（方差非负）。
5. **反向 Cauchy-Schwarz（Khinchin 型）**：用于证明相关系数 $\rho\in[-1,1]$。

## 板块 2：判定条件与触发特征
- 题面要求"证明/比较 $E[\varphi(X)]$ 与 $\varphi(E[X])$ 的大小"、含凸函数（$x^2,e^x,-\log x$）；
- 出现"证明 $|\text{Cov}(X,Y)|\le \sigma_x\sigma_y$"、"相关系数有界"、"证明 $E[X^2]\ge(E[X])^2$"；
- 需要证明随机变量的矩不等式（$r$ 阶矩与 $s$ 阶矩比较）、方差-协方差非负性；
- 关键词"Jensen / Cauchy-Schwarz / Hölder / Lyapunov / 相关系数 / 凸函数"。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别凸性**：先判断 $\varphi$ 的凸/凹性（$\varphi''\ge0$ 凸，$\varphi''\le0$ 凹），再确定 Jensen 不等式方向；
2. **Jensen 证明**：凸函数存在支撑线 $\varphi(x)\ge\varphi(c)+\lambda(x-c)$ 对所有 $x$ 成立，代入 $x=X,\ c=E[X]$ 后取期望，利用 $E[X-c]=0$ 得 $\varphi(E[X])\le E[\varphi(X)]$；
3. **Cauchy-Schwarz 证明**：对任意 $t$，$E[(X-tY)^2]\ge0$ 是关于 $t$ 的二次式，判别式 $\le 0$ 即得 $E[XY]^2\le E[X^2]E[Y^2]$；或对非负 $E[(aX+bY)^2]$ 展开；
4. **Lyapunov 证明**：取 $\varphi(x)=|x|^{s/r}$（凸），由 Jensen：$\big(E|X|^r\big)^{s/r}\le E|X|^s$，两边开 $s$ 次方；
5. **应用到协方差**：将 C-S 用于 $X-\mu_X$ 与 $Y-\mu_Y$，得 $|\text{Cov}(X,Y)|\le\sigma_X\sigma_Y$。

## 板块 4：反例与边界陷阱
- **反例（Jensen 方向）**：$X\sim\text{Bernoulli}(1/2)$，$\varphi(x)=-\log x$ 为凹函数。$\varphi(E[X])=\log 2$，$E[\varphi(X)]=\infty$（因 $P(X=0)=1/2$），故 $E[\varphi(X)]\ge\varphi(E[X])$——**凹函数方向恰好相反**，套用凸形式会得错误不等式；
- **陷阱**：Jensen 要求 $X$ 为常数时取等；在 $X$ 退化为单点时成立不能推断一般情形；
- **陷阱**：Cauchy-Schwarz 等号条件"线性相关"常被忽略，题目若问"何时取等"须答"$Y=aX+b$ a.s."；
- **陷阱**：$E[X^2]=(E[X])^2$ 当且仅当 $X$ 退化（方差为 0），不能凭"数字上近似"当作等式；
- **陷阱**：对 $|X|$ 与 $X$ 的矩误用不等式，Hölder/Lyapunov 中必须用绝对值矩。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 为正值随机变量且 $E[X]=1$，证明 $E[\log X] \le 0$ 以及 $E[X^2]\ge 1$。
**破局证明**：
1. $\varphi(x)=\log x$ 为凹函数，Jensen 凹形式：$E[\log X]\le\log E[X]=\log 1=0$；
2. 由 $E[X]=1$，Lyapunov（$r=1,s=2$）给出 $E[X^2]\ge (E[X])^2=1$；
3. 也可由 C-S：$1=E[X]=E[X\cdot 1]\le\sqrt{E[X^2]}$，平方得 $E[X^2]\ge 1$。

**题目**：证明 $|\text{Cov}(X,Y)|\le\sqrt{\text{Var}(X)\,\text{Var}(Y)}$。
**破局证明**：
1. 对 $X_0=X-E[X]$、$Y_0=Y-E[Y]$ 用 C-S：$E[X_0Y_0]^2\le E[X_0^2]E[Y_0^2]$；
2. $E[X_0Y_0]=\text{Cov}(X,Y)$，$E[X_0^2]=\text{Var}(X)$，$E[Y_0^2]=\text{Var}(Y)$；
3. 两边开方即得 $|\text{Cov}(X,Y)|\le\sigma_X\sigma_Y$，等号当且仅当 $Y_0=cX_0$ a.s.。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 验证 C-S: 取 X=U(0,1), Y=X^2, 检查 E[XY]^2 <= E[X^2] E[Y^2]
x = sp.symbols('x')
def moment(k): return sp.integrate(x**k, (x, 0, 1))
E_X  = moment(1)          # 1/2
E_X2 = moment(2)          # 1/3
E_X4 = moment(4)          # 1/5
E_XY = moment(3)          # 1/4 (Y=X^2 => XY=X^3)
assert E_XY**2 <= E_X2 * E_X4, "Cauchy-Schwarz 应成立"
assert sp.simplify(E_X2 - E_X**2) > 0, "Var(X)=E[X^2]-(E[X])^2 应为正"
# Lyapunov: (E|X|^r)^{1/r} <= (E|X|^s)^{1/s} 数值检查 U(0,1)
def L(r): return (moment(r))**(sp.Rational(1, r))
assert float(L(2)) >= float(L(1)), "Lyapunov 矩单调性应成立"
print("C-S:", float(E_XY**2), "<=", float(E_X2*E_X4))
print("Lyapunov: (E X)^(1)=%.4f <= (E X^2)^(1/2)=%.4f" % (float(L(1)), float(L(2))))
print("✅ Jensen/Cauchy-Schwarz/Lyapunov 断言成立")
```
