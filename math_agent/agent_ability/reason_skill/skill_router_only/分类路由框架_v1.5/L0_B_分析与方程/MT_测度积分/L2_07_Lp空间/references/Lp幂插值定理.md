# Lp幂插值定理

## 板块 1：核心定理与公式闭式
1. **Lp 幂插值 (Power Interpolation)**：设 $1 \le p < q$，对任意 $r \in (p, q)$：
$$L^p(\mathbb{R}^n) \cap L^q(\mathbb{R}^n) \subseteq L^r(\mathbb{R}^n)$$
2. **指数凸组合**：存在唯一 $\alpha = \frac{p(q - r)}{r(q - p)} \in (0, 1)$ 使
$$\frac{1}{r} = \frac{\alpha}{p} + \frac{1 - \alpha}{q}$$
3. **范数插值界**：
$$\|f\|_r \le \|f\|_p^{\alpha} \|f\|_q^{1 - \alpha}$$
4. **证明恒等式**：$|f|^r = (|f|^p)^{\alpha r / p} (|f|^q)^{(1-\alpha) r / q}$，指数守恒 $\frac{\alpha r}{p} + \frac{(1-\alpha) r}{q} = 1$。

## 板块 2：判定条件与触发特征
- 题面给出 $f \in L^p \cap L^q$ 并要求证明 $f \in L^r$ 及范数界；
- 需要把 $|f|^r$ 分裂为两个幂的乘积并用 Hölder；
- 关键词：幂插值、指数凸组合、$\|f\|_r \le \|f\|_p^\alpha \|f\|_q^{1-\alpha}$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **解出 α**：由 $\frac{1}{r} = \frac{\alpha}{p} + \frac{1-\alpha}{q}$ 解 $\alpha = \frac{p(q-r)}{r(q-p)}$，验证 $0 < \alpha < 1$；
2. **幂分裂**：$|f|^r = (|f|^p)^{\alpha r/p} (|f|^q)^{(1-\alpha) r/q}$；
3. **Hölder**：取指数 $P = \frac{p}{\alpha r}$、$Q = \frac{q}{(1-\alpha) r}$，验证 $1/P + 1/Q = 1$：
$$\int |f|^r \le \left(\int |f|^p\right)^{\alpha r / p} \left(\int |f|^q\right)^{(1-\alpha) r / q}$$
4. **开根**：$\|f\|_r \le \|f\|_p^{\alpha}\|f\|_q^{1-\alpha}$，并得出 $f \in L^r$。

## 板块 4：反例与边界陷阱
- **陷阱**：$r$ 必须在 $(p, q)$ 开区间内；$r = p$ 或 $r = q$ 时 α 退化为 0 或 1，插值界平凡；
- **陷阱**：指数计算错误会破坏 Hölder 共轭条件——务必验证 $1/P + 1/Q = 1$；
- **陷阱**：$L^p \cap L^q \subset L^r$ 的包含是"交空间"包含，不是 $L^p \subset L^q$（无限测度空间上无单调包含）。

## 板块 5：经典竞赛范例
**题目**：设 $1 < p < q$，证明对任意 $r \in (p, q)$，$L^p(\mathbb{R}^n) \cap L^q(\mathbb{R}^n) \subset L^r(\mathbb{R}^n)$，且 $\|f\|_r \le \|f\|_p^{\alpha} \|f\|_q^{1-\alpha}$，$\alpha = \frac{p(q-r)}{r(q-p)}$。
**解析**：
1. 由 $\frac{1}{r} = \frac{\alpha}{p} + \frac{1-\alpha}{q}$ 解得 $\alpha = \frac{p(q-r)}{r(q-p)} \in (0,1)$；
2. 恒等式 $|f|^r = (|f|^p)^{\alpha r/p} (|f|^q)^{(1-\alpha) r/q}$；
3. Hölder（指数 $\frac{p}{\alpha r}, \frac{q}{(1-\alpha) r}$）：$\int |f|^r \le \|f\|_p^{\alpha r} \|f\|_q^{(1-\alpha) r}$；
4. 两边开 $r$ 次方：$\|f\|_r \le \|f\|_p^\alpha \|f\|_q^{1-\alpha}$；因 $\|f\|_p, \|f\|_q < \infty$，$\|f\|_r < \infty$，$f \in L^r$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
p, q, r = sp.symbols('p q r', positive=True)
# 验证 α 满足 1/r = α/p + (1-α)/q
alpha = p * (q - r) / (r * (q - p))
lhs = 1 / r
rhs = alpha / p + (1 - alpha) / q
assert sp.simplify(lhs - rhs) == 0
# 验证 0 < α < 1 (p<r<q): 数值抽查
for (pv, rv, qv) in [(2, 3, 5), (3, 5, 10), (1, 2, 4)]:
    av = float(alpha.subs({p: pv, r: rv, q: qv}))
    assert 0 < av < 1
# 恒等式指数守恒: αr/p + (1-α)r/q = 1
assert sp.simplify(alpha * r / p + (1 - alpha) * r / q - 1) == 0
print("✅ 幂插值验证: 1/r = α/p + (1-α)/q, 指数守恒成立")
```
