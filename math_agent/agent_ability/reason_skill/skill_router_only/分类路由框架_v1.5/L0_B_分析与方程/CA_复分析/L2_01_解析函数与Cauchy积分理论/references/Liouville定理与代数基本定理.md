# Liouville定理与代数基本定理

## 板块 1：核心定理与公式闭式
1. **Liouville 定理**：有界整函数必为常数。即若 $f$ 在 $\mathbb{C}$ 上全纯且存在 $M$ 使 $|f(z)| \le M$（$\forall z$），则 $f \equiv \text{const}$。
2. **增长版 Liouville**：若 $f$ 整且存在 $k \ge 0$、$A, B \ge 0$ 使 $|f(z)| \le A + B|z|^k$（$\forall z$），则 $f$ 是次数 $\le \lfloor k \rfloor$ 的多项式。
3. **代数基本定理**：任何非常数复系数多项式 $p(z) = a_n z^n + \cdots + a_0$（$n \ge 1$）在 $\mathbb{C}$ 中至少有一个根。
4. **Cauchy 不等式支撑**：整函数 $f(z) = \sum a_n z^n$ 的系数满足 $|a_n| \le M(r)/r^n$，$M(r) = \max_{|z|=r}|f(z)|$。

## 板块 2：判定条件与触发特征
- 有界整函数 $\Rightarrow$ 常数；
- 整函数满足全局多项式增长 $|f(z)| \le A + B|z|^k$，证明其必为多项式并给出次数上界；
- 由 $|f(z)| \le M|z|^n$（$|z|$ 充分大）或 $\lim_{z\to\infty} f(z)/z^m = 0$ 判 $f$ 的多项式性；
- 代数基本定理的证明（$1/p$ 有界反证）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造有界整函数**：根据条件选择 $g$——有界版取 $g = f$；代数基本定理反设 $p$ 无根取 $g = 1/p$；增长版取 $g = (f - \text{低次项})/z^m$；
2. **证 $g$ 全纯**：$1/p$ 的全纯性依赖"$p$ 无根"的反设；$(f-\text{低次})/z^m$ 的可去性依赖分子在 0 处展开无低次余项；
3. **证 $g$ 有界**：分段——$|z| \to \infty$ 段用增长条件（衰减），紧圆盘段用连续性（$|g| \le C$）；
4. **Liouville**：$g$ 有界整 $\Rightarrow$ $g$ 常数；
5. **回代结论**：$f$ 常数 / $p$ 有根（矛盾）/ $f$ 为次数 $\le$ 界的多项式。

## 板块 4：反例与边界陷阱
- **增长版不减低次直接除**：$g = f/z^m$ 若 $f(0) \ne 0$ 会在 $0$ 留下本性奇点，必须先用 Taylor 展开减掉 $z^0, \dots, z^{m-1}$ 各项；
- **有界性两段拼**：只证 $|z| \to \infty$ 段有界、漏紧圆盘段，是有界整函数论证最常见的残缺；
- **$|f| \le M|z|^n$ 只在无穷远成立**：条件需补充"$f$ 为整函数"且界对充分大 $|z|$ 成立；不能直接套 $\lfloor n \rfloor$ 次数当 $n$ 非整数时向下取整；
- **Liouville 逆命题不成立**：整函数非常数必有界性破坏——但无界并不等价于非常数多项式，如 $e^z$ 既无界又非多项式。

## 板块 5：经典竞赛范例
**题目**：设 $f$ 为整函数且 $\lim_{z\to\infty} f(z)/z = 0$。证明 $f$ 是线性函数 $f(z) = a + bz$。
**解析**：
1. 令 $g(z) = \frac{f(z) - f(0)}{z}$（$z \ne 0$），在 $z=0$ 处用可去奇点补充定义 $g(0) = f'(0)$；
2. 由 $\lim_{z\to\infty} f(z)/z = 0$ 得 $\lim_{z\to\infty} g(z) = \lim_{z\to\infty}\frac{f(z)-f(0)}{z} = 0$，故 $g$ 在无穷远有界；
3. $g$ 为整函数，紧圆盘上有界，拼上无穷远段，$g$ 全局有界；
4. Liouville：$g$ 常数 $b$，即 $f(z) = f(0) + bz = a + bz$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
z = sp.Symbol('z')
# 代数基本定理验证：非常数多项式必有一根（如 z^2 + 1 在复数域有两根 ±i）
p = z**2 + 1
roots = sp.solve(p, z)
assert set(roots) == {sp.I, -sp.I}
# 增长版：f 整且 |f| ≤ A+B|z|^k 时次数 ≤ floor(k)，验证 f(z)=z 满足 |z|≤|z|
# 验证 sin(z)/z 在 0 可去：lim = 1
assert sp.limit(sp.sin(z)/z, z, 0) == 1
print("✅ 多项式复数根与可去奇点断言成立")
```
