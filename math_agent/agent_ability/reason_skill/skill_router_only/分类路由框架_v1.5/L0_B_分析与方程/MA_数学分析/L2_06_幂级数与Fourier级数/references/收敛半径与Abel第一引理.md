# 收敛半径与Abel第一引理

## 板块 1：核心定理与公式闭式
1. **Abel 第一引理**：若 $\sum a_n x_0^n$ 在 $x_0 \ne 0$ 收敛，则对所有 $|x| < |x_0|$，级数绝对收敛，且在任意闭子区间 $[-r, r] \subset (-|x_0|, |x_0|)$ 上一致收敛；若在 $x_0$ 发散，则对所有 $|x| > |x_0|$ 发散。
2. **Cauchy-Hadamard 定理**：收敛半径 $R$ 满足
$$\frac{1}{R} = \limsup_{n \to \infty} \sqrt[n]{|a_n|} \quad \text{或} \quad R = \lim_{n \to \infty} \left|\frac{a_n}{a_{n+1}}\right|$$

## 板块 2：判定条件与触发特征
- 题面要求求幂级数收敛半径/收敛域，或证明端点处收敛性；
- 系数含阶乘、幂、组合数（比值法）或任意系数（根值法）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选公式**：系数简单（含 $n!$、$n^k$、$a^n$）用比值法 $R = \lim |a_n/a_{n+1}|$；一般系数用 Cauchy-Hadamard；
2. **计算极限**：化简比值/根式表达式（Stirling 处理阶乘）；
3. **定收敛域**：$|x| < R$ 绝对收敛，$|x| > R$ 发散；
4. **端点检验**：$x = \pm R$ 代入数项级数用 Leibniz/比较/Dirichlet 判定——端点结论独立于 $R$。

## 板块 4：反例与边界陷阱
- **陷阱**：比值极限不存在时比值法失效，须用 $\limsup \sqrt[n]{|a_n|}$（如 $a_n$ 奇偶项不同）；
- **陷阱**：端点 $x = \pm R$ 的收敛性各不相同且必须单独检验（$\sum x^n/n$：$x=-1$ 收敛、$x=1$ 发散；$\sum x^n/n^2$：两端都收敛）；
- **陷阱**：$\lim |a_n/a_{n+1}|$ 存在时等于 Cauchy-Hadamard 半径，但仅对"最终非零"的系数列有意义。

## 板块 5：经典竞赛范例
**题目**：求 $\sum_{n=1}^{\infty} \frac{x^n}{n 2^n}$ 的收敛域，并求其和函数。
**解析**：
1. 比值法：$R = \lim \left|\frac{a_n}{a_{n+1}}\right| = \lim \frac{(n+1)2^{n+1}}{n 2^n} = 2$；
2. $|x| < 2$ 绝对收敛；$|x| > 2$ 发散；
3. 端点：$x = 2$：$\sum \frac{1}{n}$ 发散；$x = -2$：$\sum \frac{(-1)^n}{n}$ 条件收敛；
4. 收敛域 $[-2, 2)$；
5. 和函数：$\sum \frac{x^n}{n 2^n} = \sum \frac{(x/2)^n}{n} = -\ln\left(1 - \frac{x}{2}\right)$（$|x| < 2$，端点 $-2$ 处 $\ln 2$ 连续延拓）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, n = sp.symbols('x n', positive=True)
# 比值法: R = lim (n+1)2^{n+1}/(n·2^n) = 2
ratio = sp.limit((n + 1) * 2**(n + 1) / (n * 2**n), n, sp.oo)
assert ratio == 2
# 和函数: Σ (x/2)^n/n = -ln(1 - x/2) (数值验证 |x|<2 分支)
S = sp.Sum((x / 2)**n / n, (n, 1, sp.oo))
for xv in [0.3, 1.5]:
    assert abs(float(S.doit().subs(x, xv).evalf(25)) - (-float(sp.log(1 - xv / 2)))) < 1e-9
# 端点: x=-2 处 Σ(-1)^n/n = -ln2 收敛
alt = sp.Sum((-1)**n / n, (n, 1, sp.oo))
assert sp.simplify(alt.doit() + sp.log(2)) == 0
print("✅ 收敛半径验证: R=2, 和函数 -ln(1-x/2), x=-2 端点收敛")
```

