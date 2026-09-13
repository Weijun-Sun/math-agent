# Holder不等式与Minkowski不等式

## 板块 1：核心定理与公式闭式
1. **Hölder 不等式**：$1 < p, q < \infty$，$\frac{1}{p} + \frac{1}{q} = 1$，则
$$\int |fg| \, d\mu \le \left(\int |f|^p\right)^{1/p} \left(\int |g|^q\right)^{1/q} = \|f\|_p \|g\|_q$$
2. **极限情形**：$p = 1, q = \infty$：$\int |fg| \le \|f\|_1 \|g\|_\infty$；$p = q = 2$ 即 Cauchy-Schwarz。
3. **Minkowski 不等式**：
$$\|f + g\|_p \le \|f\|_p + \|g\|_p$$
4. **Young 不等式（Hölder 的基石）**：$ab \le \frac{a^p}{p} + \frac{b^q}{q}$。

## 板块 2：判定条件与触发特征
- 需要把 $\int fg$ 型积分分裂为两个范数之积；
- 证明范数三角不等式或 Lp 空间线性结构；
- 关键词：Hölder、Minkowski、共轭指数、Cauchy-Schwarz。

## 板块 3：标准推导/证明骨架 (CoT)
1. **齐次化**：令 $F = f/\|f\|_p, G = g/\|g\|_q$（假设范数非零）；
2. **Young 不等式**：$|F G| \le \frac{|F|^p}{p} + \frac{|G|^q}{q}$；
3. **积分**：$\int |FG| \le \frac{1}{p}\int |F|^p + \frac{1}{q}\int |G|^q = \frac{1}{p} + \frac{1}{q} = 1$；
4. **回代**：$\int |fg| \le \|f\|_p \|g\|_q$。
5. **Minkowski 证明**：$|f+g|^p \le |f+g|^{p-1}|f| + |f+g|^{p-1}|g|$，对第一项用 Hölder（指数 $p, q$）得 $\le \|f+g\|_p^{p/q}(\|f\|_p + \|g\|_p)$，除以 $\|f+g\|_p^{p/q}$。

## 板块 4：反例与边界陷阱
- **陷阱**：$p, q$ 非共轭时不等式不成立：$\int |f|^2 |g|^2$ 不能拆成 $\|f\|_2\|g\|_2$ 形式（应取 $p=2, q=2$ 配 $|f|^2, |g|^2$）；
- **陷阱**：$p < 1$ 时 $\| \cdot \|_p$ 不是范数（三角不等式失效），不能套 Minkowski；
- **陷阱**：等式条件（$|f|^p$ 与 $|g|^q$ 成比例）常被用于确定待定常数题。

## 板块 5：经典竞赛范例
**题目**：证明对 $1 < p < \infty$，$\|fg\|_r \le \|f\|_p \|g\|_q$ 中 $r$ 满足 $\frac{1}{r} = \frac{1}{p} + \frac{1}{q}$（广义 Hölder）。
**解析**：
1. 记 $a = |f|^r, b = |g|^r$，则 $a \in L^{p/r}, b \in L^{q/r}$，且 $\frac{r}{p} + \frac{r}{q} = 1$；
2. 由 Hölder：$\int |fg|^r = \int ab \le \|a\|_{p/r} \|b\|_{q/r}$；
3. 即 $\int |fg|^r \le (\int |f|^p)^{r/p} (\int |g|^q)^{r/q}$；
4. 两边开 $r$ 次方得 $\|fg\|_r \le \|f\|_p \|g\|_q$。

## 板块 6：SymPy 验证断言代码
```python
# 数值验证 Hölder: f=x^2, g=x 于 [0,1], p=q=2 (Cauchy-Schwarz)
import sympy as sp
x = sp.Symbol('x', positive=True)
lhs = sp.integrate(x**2 * x, (x, 0, 1))                    # ∫x³ = 1/4
rhs = sp.sqrt(sp.integrate(x**4, (x, 0, 1))) * sp.sqrt(sp.integrate(x**2, (x, 0, 1)))
# ∫x⁴=1/5, ∫x²=1/3 → rhs = 1/sqrt(15)
assert sp.simplify(lhs - rhs) < 0 and float(lhs) < float(rhs)
# Minkowski: ||f+g||_2 <= ||f||_2 + ||g||_2
f, g = x**2, x**3
l2 = lambda h: sp.sqrt(sp.integrate(h**2, (x, 0, 1)))
assert sp.simplify(l2(f + g) - (l2(f) + l2(g))) <= 0
print("✅ Hölder/Minkowski 数值验证通过: 1/4 < 1/√15, 三角不等式成立")
```
