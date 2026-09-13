# Lagrange与Newton插值多项式及余项估计

## 板块 1：核心定理与公式闭式
1. **插值多项式存在唯一性定理**：
   给定 $n+1$ 个互异节点 $x_0, x_1, \dots, x_n$ 及对应的函数值 $y_0, y_1, \dots, y_n$，存在唯一的次数不超过 $n$ 的多项式 $P_n(x)$ 满足 $P_n(x_i) = y_i \; (i=0,1,\dots,n)$。
2. **Lagrange 插值公式**：
   $$P_n(x) = \sum_{i=0}^n y_i \ell_i(x), \quad \text{其中 } \ell_i(x) = \prod_{j \ne i} \frac{x - x_j}{x_i - x_j}$$
3. **Newton 差商插值公式**：
   $$P_n(x) = f[x_0] + f[x_0, x_1](x - x_0) + \dots + f[x_0, x_1, \dots, x_n](x - x_0)\dots(x - x_{n-1})$$
4. **插值余项定理 (Cauchy Remainder)**：
   若 $f \in C^{n+1}[a, b]$，则对于任意 $x \in [a, b]$，存在 $\xi \in (a, b)$ 使得：
   $$R_n(x) = f(x) - P_n(x) = \frac{f^{(n+1)}(\xi)}{(n+1)!} \omega_{n+1}(x), \quad \omega_{n+1}(x) = \prod_{i=0}^n (x - x_i)$$

## 板块 2：判定条件与触发特征
- 给出多项式在若干整数点或离散节点处的值，求多项式解析式或特定点处的值；
- 证明代数恒等式 $\sum_{i=0}^n \frac{x_i^k}{\omega'(x_i)} = 0 \; (k < n)$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选取基函数构造**：
   - 节点固定时用 Lagrange 基函数 $\ell_i(x_j) = \delta_{ij}$；
   - 节点动态增加时构造差商三角表 $f[x_0, \dots, x_k] = \frac{f[x_1, \dots, x_k] - f[x_0, \dots, x_{k-1}]}{x_k - x_0}$；
2. **代入展开求多项式**：线性组合求和化简；
3. **余项放缩与导数定界**：利用 Rolle 定理辅助函数 $\phi(t) = f(t) - P_n(t) - K \omega_{n+1}(t)$ 在 $n+2$ 个零点上依次应用 Rolle 定理推出余项。

## 板块 4：反例与边界陷阱
- **Runge 现象**：等距节点高阶插值可能在区间边缘出现严重剧烈振荡（发散），需用 Chebyshev 节点优化。

## 板块 5：经典竞赛范例
**题目**：设 $P(x)$ 为不超过 $n$ 次的多项式，且 $P(k) = \frac{1}{k+1} \; (k=0, 1, \dots, n)$。求 $P(n+1)$ 的值。
**解析步骤**：
1. 构造辅助多项式 $Q(x) = (x+1)P(x) - 1$，其次数不超过 $n+1$；
2. 由题意，$x = 0, 1, \dots, n$ 为 $Q(x)$ 的 $n+1$ 个互异零点；
3. 故 $Q(x) = C \cdot x(x-1)\dots(x-n)$；
4. 代入 $x = -1$：$Q(-1) = 0 - 1 = -1 = C (-1)(-2)\dots(-(n+1)) = C (-1)^{n+1} (n+1)! \implies C = \frac{(-1)^n}{(n+1)!}$；
5. 代入 $x = n+1$：$Q(n+1) = (n+2)P(n+1) - 1 = \frac{(-1)^n}{(n+1)!} (n+1)! = (-1)^n$；
6. 从而 $P(n+1) = \frac{1 + (-1)^n}{n+2}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
nodes = [0, 1, 2]
values = [1, 2, 5] # y = x^2 + 1
poly = sp.interpolate([(nodes[i], values[i]) for i in range(3)], x)
assert sp.simplify(poly - (x**2 + 1)) == 0
print("✅ 插值多项式计算精确吻合:", poly)
```
