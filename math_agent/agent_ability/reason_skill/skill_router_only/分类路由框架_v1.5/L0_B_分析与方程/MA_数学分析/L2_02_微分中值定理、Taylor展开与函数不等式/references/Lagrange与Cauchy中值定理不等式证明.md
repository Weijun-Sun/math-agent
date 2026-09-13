# Lagrange与Cauchy中值定理不等式证明

## 板块 1：核心定理与公式闭式
1. **Lagrange 中值定理**：若 $f \in C[a, b]$ 且在 $(a, b)$ 可导，则 $\exists \xi \in (a, b)$ 使得
$$f(b) - f(a) = f'(\xi)(b - a)$$
2. **Cauchy 中值定理**：若 $f, g \in C[a, b]$，在 $(a, b)$ 可导且 $g'(x) \ne 0$，则 $\exists \xi \in (a, b)$ 使得
$$\frac{f(b) - f(a)}{g(b) - g(a)} = \frac{f'(\xi)}{g'(\xi)}$$

## 板块 2：判定条件与触发特征
- 题干要求证明不等式中出现 $f(b) - f(a)$ 与导数界；
- 两个函数的增量之比需用同一中值点联系。

## 板块 3：标准推导/证明骨架 (CoT)
1. **确定函数与区间**：提取待比较的端点 $a, b$；
2. **建立中值等式**：写出 $f(b) - f(a) = f'(\xi)(b - a)$；
3. **利用导函数单调性或极值放缩**：若 $f''(x) > 0$，则 $f'(\xi)$ 随 $\xi$ 单调递增，结合 $a < \xi < b$ 给出 $f'(a)(b-a) < f(b)-f(a) < f'(b)(b-a)$；
4. **整理待证不等式**。

## 板块 4：反例与边界陷阱
- **陷阱**：Cauchy 中值定理要求 $g'(x) \ne 0$ 于 $(a, b)$（且 $g(b) \ne g(a)$），$g$ 在内部有水平切线时不可用；
- **陷阱**：中值点 $\xi$ 的位置未知——把 $f'(\xi)$ 放缩为端点导数 $f'(a)$ 或 $f'(b)$ 必须依赖 $f'$ 的单调性；
- **陷阱**：端点 $a, b$ 处仅单侧可导或函数在端点不连续时，中值定理前提不满足。

## 板块 5：经典竞赛范例
**题目**：证明对任意 $0 < a < b$：$\frac{b-a}{1+b^2} \le \arctan b - \arctan a \le \frac{b-a}{1+a^2}$。
**解析**：
1. 取 $f(x) = \arctan x$，$f'(x) = \frac{1}{1+x^2}$ 于 $(a, b)$ 上严格单调递减；
2. Lagrange 中值定理：$\arctan b - \arctan a = \frac{1}{1+\xi^2}(b-a)$，某 $\xi \in (a, b)$；
3. 由 $a < \xi < b$ 与 $f'$ 单调递减：$\frac{1}{1+b^2} \le \frac{1}{1+\xi^2} \le \frac{1}{1+a^2}$；
4. 两边乘 $b - a > 0$ 得目标不等式。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, a, b = sp.symbols('x a b', positive=True)
# 验证中值等式: 数值实例 a=1, b=2
at = sp.atan(x)
xi = sp.Symbol('xi')
# arctan 2 - arctan 1 = 1/(1+ξ²)·1, 解出 ξ² = 1/(Δ) - 1
Delta = sp.simplify(sp.atan(2) - sp.atan(1))
xi2 = sp.simplify(1 / Delta - 1)
# ξ ∈ (1, 2) 验证
assert sp.simplify(xi2 - 1) > 0 and sp.simplify(4 - xi2) > 0
# 不等式两端
lo = (b - a) / (1 + b**2)
hi = (b - a) / (1 + a**2)
mid = sp.atan(b) - sp.atan(a)
# 数值抽查 a=1, b=2
assert lo.subs({a: 1, b: 2}) < mid.subs({a: 1, b: 2}) < hi.subs({a: 1, b: 2})
print("✅ Lagrange 不等式验证: (b-a)/(1+b²) ≤ arctan b - arctan a ≤ (b-a)/(1+a²)")
```

