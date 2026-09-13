# Scheffe引理与逐点收敛积分收敛

## 板块 1：核心定理与公式闭式
1. **Scheffé 引理**：设 $f_n \ge 0$ 可测，$f_n \to f$ a.e.，且 $\int f_n \to \int f < \infty$，则
$$\|f_n - f\|_1 = \int |f_n - f| \, d\mu \to 0$$
2. **推论（子集积分收敛）**：在上述条件下，对任意可测 $E$：
$$\lim_{n \to \infty} \int_E f_n \, d\mu = \int_E f \, d\mu$$
3. **min 技巧恒等式**：
$$\int |f_n - f| = \int f_n + \int f - 2 \int \min(f_n, f)$$

## 板块 2：判定条件与触发特征
- 题面给出 $f_n \to f$ 逐点且 $\int f_n \to \int f < \infty$，要求证 $\int_E f_n \to \int_E f$；
- 需要把逐点收敛 + 积分收敛升级为 $L^1$ 收敛；
- 关键词：Scheffé、$L^1$ 收敛、子集积分、min 截断。

## 板块 3：标准推导/证明骨架 (CoT)
1. **建立 min 截断**：$\min(f_n, f) \to f$ a.e.（因 $f_n \to f$），且 $0 \le \min(f_n, f) \le f \in L^1$；
2. **DCT 取极限**：由控制收敛定理 $\int \min(f_n, f) \to \int f$；
3. **分解范数**：$|f_n - f| = f_n + f - 2\min(f_n, f)$，取积分后三项分别收敛到 $\int f, \int f, 2\int f$；
4. **子集版本**：$|\int_E f_n - \int_E f| \le \int_E |f_n - f| \le \|f_n - f\|_1 \to 0$。

## 板块 4：反例与边界陷阱
- **陷阱**：$\int f_n \to \int f$ 条件不可省：$f_n = n\mathbf{1}_{(0, 1/n)}$ 于 $[0,1]$ 逐点收敛到 $0$，$\int f_n = 1 \not\to 0$，且 $\int_{[0,1]} f_n = 1 \ne \int f$；
- **陷阱**：$f$ 未必非负时需先对正负部逐项使用，或直接要求 $f_n \to f$ in $L^1$；
- **陷阱**：仅 $f_n \ge 0$ 逐点收敛且 $\sup \int f_n < \infty$ 推不出 $L^1$ 收敛（Fatou 只能给 ≤）。

## 板块 5：经典竞赛范例
**题目**：设 $f_n \ge 0$ 可测，$f_n \to f$ 逐点且 $\lim_n \int_X f_n = \int_X f < \infty$。证明对任意可测 $E \subseteq X$，$\int_E f_n \to \int_E f$。
**解析**：
1. $f = \lim f_n \ge 0$；$\min(f_n, f) \to f$ 且 $0 \le \min(f_n, f) \le f \in L^1$，DCT 给出 $\int \min(f_n, f) \to \int f$；
2. 于是 $\int |f_n - f| = \int f_n + \int f - 2\int \min(f_n, f) \to 0$；
3. 对任意可测 $E$：$|\int_E f_n - \int_E f| \le \int_E |f_n - f| \le \|f_n - f\|_1 \to 0$，证毕。

## 板块 6：SymPy 验证断言代码
```python
# 数值模拟: f_n(x) = (1+1/n)*f(x), f(x)=x 于 [0,1]
# f_n → f 逐点, ∫f_n → ∫f, 验证 ∫|f_n - f| → 0
import sympy as sp
x = sp.Symbol('x')
f = x
f_n = (1 + 1 / sp.Symbol('n')) * f
# ∫_0^1 |f_n - f| = ∫ (x/n) dx = 1/(2n) → 0
dist = sp.integrate(sp.Abs(f_n - f), (x, 0, 1))
lim_dist = sp.limit(dist, sp.Symbol('n'), sp.oo)
assert lim_dist == 0
# 子集 E=[0,1/2]: ∫_E f_n - ∫_E f = 1/(8n) → 0
diff_E = sp.integrate(f_n - f, (x, 0, sp.Rational(1, 2)))
assert sp.limit(diff_E, sp.Symbol('n'), sp.oo) == 0
print("✅ Scheffé 引理验证: ||f_n - f||_1 → 0, ∫_E f_n → ∫_E f")
```
