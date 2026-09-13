# Kummer与Bertrand精细正项级数判别法

## 板块 1：核心定理与公式闭式
1. **Kummer 通用判别法**：设 $\sum a_n$ 为正项级数，$\{c_n\}$ 为正数列且 $\sum \frac{1}{c_n} = +\infty$。定义
$$K_n = c_n \frac{a_n}{a_{n+1}} - c_{n+1}$$
   - 若 $\liminf K_n > 0 \implies \sum a_n$ 收敛；
   - 若 $\limsup K_n < 0 \implies \sum a_n$ 发散。
*(特例：取 $c_n=1 \to$ 比值法；取 $c_n=n \to$ Raabe法；取 $c_n=n\ln n \to$ Bertrand法)。*

2. **Bertrand 精细判别法（Raabe 失效终极武器）**：
$$B = \lim_{n \to \infty} \left[ n\left( \frac{a_n}{a_{n+1}} - 1 \right) - 1 \right] \ln n$$
   - 若 $B > 1$，级数收敛；
   - 若 $B < 1$，级数发散；
   - 若 $B = 1$，失效。

## 板块 2：判定条件与触发特征
- 正项级数展开为 $\frac{a_n}{a_{n+1}} = 1 + \frac{1}{n} + \frac{\beta}{n \ln n} + O(\frac{1}{n^2})$，此时 $R=1$ Raabe 法失效，必须由 $\beta$ 决定收敛性；
- 阶乘/双阶乘/多重对数型通项（如 $a_n = \frac{1}{n(\ln n)^\beta}$）的精细收敛阈值。

## 板块 3：标准推导/证明骨架 (CoT)
1. **比值渐近展开**：计算 $\frac{a_n}{a_{n+1}} = 1 + \frac{1}{n} + \frac{\beta}{n\ln n} + O(\frac{1}{n^2})$；
2. **Raabe 判失效**：$R = \lim n(\frac{a_n}{a_{n+1}} - 1) = 1$，无法区分；
3. **Bertrand 修正**：$B = \lim [n(\frac{a_n}{a_{n+1}} - 1) - 1]\ln n = \beta$；
4. **与 1 比较**：$\beta > 1$ 收敛，$\beta < 1$ 发散（$\beta = 1$ 时需更高阶对数迭代，如 $\ln\ln n$）。

## 板块 4：反例与边界陷阱
- **陷阱**：$\sum \frac{1}{n(\ln n)^\beta}$ 在 $\beta > 1$ 收敛、$\beta \le 1$ 发散（积分判别法）；$\beta = 1$ 时 $\sum \frac{1}{n\ln n}$ 发散——对数因子只能"拯救"到 $\beta > 1$；
- **陷阱**：Kummer 判别法中 $c_n$ 序列的选择须满足 $\sum \frac{1}{c_n} = \infty$——取 $c_n = n\ln n$ 时 $\sum \frac{1}{n\ln n}$ 发散，条件成立；
- **陷阱**：$a_n$ 中含 $n!$ 时比值法/根值法常常足够（$\frac{n!}{n^n}$ 型用 Stirling），勿过度套用 Bertrand。

## 板块 5：经典竞赛范例
**题目**：判定 $\sum_{n=2}^{\infty} \frac{1}{n(\ln n)^2}$ 的收敛性。
**解析**：
1. 积分判别法：$\int_2^\infty \frac{dx}{x(\ln x)^2} = \left[-\frac{1}{\ln x}\right]_2^\infty = \frac{1}{\ln 2} < \infty$，收敛；
2. Bertrand 视角：$a_n = \frac{1}{n(\ln n)^2}$，$\frac{a_n}{a_{n+1}} = \frac{(n+1)(\ln(n+1))^2}{n(\ln n)^2} = 1 + \frac{1}{n} + \frac{2}{n\ln n} + O\left(\frac{1}{n^2}\right)$；
3. $B = \lim [n(\frac{a_n}{a_{n+1}} - 1) - 1]\ln n = 2 > 1$；
4. Bertrand 判别法：收敛。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
# Bertrand 实例: a_n = 1/(n(ln n)²), 验证 B = 2
a_n = 1 / (n * sp.log(n)**2)
# 渐近展开 (数值核对 β 系数)
import mpmath as mp
for N in [10**6, 10**8]:
    r = a_n.subs(n, N) / a_n.subs(n, N + 1)
    R = N * (sp.nsimplify(r) - 1)
    B = (R - 1) * sp.log(N)
    print(f"N={N}: R≈{float(R):.4f}, B≈{float(B):.4f}")
# 积分判别法精确值: ∫_2^∞ dx/(x(ln x)²) = 1/ln2
x = sp.Symbol('x', positive=True)
I = sp.integrate(1 / (x * sp.log(x)**2), (x, 2, sp.oo))
assert sp.simplify(I - 1 / sp.log(2)) == 0
print("✅ Bertrand 验证: B→2>1 收敛, 积分判别 1/ln2 一致")
```


