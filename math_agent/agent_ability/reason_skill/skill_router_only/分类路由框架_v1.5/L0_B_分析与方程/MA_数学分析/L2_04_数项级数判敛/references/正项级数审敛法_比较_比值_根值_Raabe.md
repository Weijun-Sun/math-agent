# 正项级数审敛法_比较_比值_根值_Raabe

## 板块 1：核心定理与公式闭式
设 $\sum a_n$ 为正项级数：
1. **D'Alembert 比值判别法**：$\lim_{n \to \infty} \frac{a_{n+1}}{a_n} = \rho$（$\rho < 1$ 收敛，$\rho > 1$ 发散，$\rho = 1$ 失效）。
2. **Raabe 判别法（比值失效时第一防线）**：
$$R = \lim_{n \to \infty} n \left( \frac{a_n}{a_{n+1}} - 1 \right)$$
   - 若 $R > 1$，级数收敛；
   - 若 $R < 1$，级数发散；
   - 若 $R = 1$，失效。
3. **Gauss 判别法**：若 $\frac{a_n}{a_{n+1}} = 1 + \frac{\mu}{n} + \frac{\theta_n}{n^{1+\epsilon}}$：
   - $\mu > 1$ 收敛；$\mu \le 1$ 发散。

## 板块 2：判定条件与触发特征
- 题面出现高阶超几何级数系数比值展开，形如 $\frac{a_{n+1}}{a_n} = \frac{n^2 + a n + b}{n^2 + c n + d} \to 1$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **计算比值并作渐近展开**：$\frac{a_n}{a_{n+1}} = 1 + \frac{k}{n} + O(\frac{1}{n^2})$；
2. **直接代入 Raabe 指数**：$R = \lim n (\frac{a_n}{a_{n+1}} - 1) = k$；
3. **与 1 比较得出收敛性结论**。

## 板块 4：反例与边界陷阱
- **陷阱**：比值/根值法在 $\rho = 1$ 时失效——$\sum \frac{1}{n}$ 与 $\sum \frac{1}{n^2}$ 的比值都趋于 1，但一发散一收敛；
- **陷阱**：$\lim\frac{a_{n+1}}{a_n}$ 不存在时可用 $\limsup$ 版本（上极限 $< 1$ 收敛），但要区分上下极限；
- **陷阱**：$\sum \frac{1}{n^{1+\epsilon}}$ 的 Raabe 指数 $R = 1 + \epsilon > 1$ 收敛；$\sum \frac{1}{n\ln n}$ 的 Raabe $R = 1$ 但发散——Raabe 恰在边界失效，须 Bertrand。

## 板块 5：经典竞赛范例
**题目**：判定 $\sum_{n=1}^{\infty} \frac{n!}{n^n}$ 的收敛性。
**解析**：
1. 比值：$\frac{a_{n+1}}{a_n} = \frac{(n+1)!/(n+1)^{n+1}}{n!/n^n} = \left(\frac{n}{n+1}\right)^n = \left(1 + \frac{1}{n}\right)^{-n}$；
2. $\lim \left(1 + \frac{1}{n}\right)^{-n} = \frac{1}{e} < 1$；
3. D'Alembert 比值判别法：级数收敛；
4. 补充：Stirling 公式 $n! \sim \sqrt{2\pi n}(n/e)^n$ 给出 $a_n \sim \frac{\sqrt{2\pi n}}{e^n}$，与 $\sum e^{-n}$ 比较同样收敛。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
n = sp.Symbol('n', integer=True, positive=True)
# 比值极限: lim (n/(n+1))^n = 1/e < 1
ratio = (n / (n + 1))**n
lim = sp.limit(ratio, n, sp.oo)
assert sp.simplify(lim - sp.exp(-1)) == 0
# Raabe: a_n = 1/(n ln n) 时 R = 1 (失效边界)
a_n = 1 / (n * sp.log(n))
r = sp.simplify(a_n.subs(n, n) / a_n.subs(n, n + 1))
R_expr = sp.limit(n * (r - 1), n, sp.oo)
assert R_expr == 1  # Raabe 失效, 实际发散
print("✅ 判别法验证: 比值 1/e < 1 收敛; Raabe 边界 R=1 失效")
```

