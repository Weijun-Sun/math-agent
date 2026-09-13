# Rolle定理与辅助函数构造技巧

## 板块 1：核心定理与公式闭式
设 $f \in C[a, b]$ 且在 $(a, b)$ 内可导。若 $f(a) = f(b)$，则必存在 $\xi \in (a, b)$ 使得 $f'(\xi) = 0$。

**常见目标式与辅助函数构造对照表**：
| 目标中值式 | 积分因子 / 辅助函数 $F(x)$ |
|---|---|
| $f'(\xi) + k f(\xi) = 0$ | $F(x) = e^{kx} f(x)$ |
| $x f'(x) + n f(x) = 0$ | $F(x) = x^n f(x)$ |
| $f'(x) + g'(x) f(x) = 0$ | $F(x) = e^{g(x)} f(x)$ |
| $f''(x) + f(x) = 0$ | $F(x) = f'^2(x) + f^2(x)$ 或 $F(x) = f(x)\cos x - f'(x)\sin x$ |
| $\frac{f'(x)}{f(x)} = \frac{g'(x)}{g(x)}$ | $F(x) = \frac{f(x)}{g(x)}$ |

## 板块 2：判定条件与触发特征
- 题设给出端点值或若干点值相等，结论要证导数的齐次/非齐次线性组合在区间内部存在零点；
- 结论含未知中值 $\xi$ 与多个函数导数交叉。

## 板块 3：标准推导/证明骨架 (CoT)
1. **目标分离**：将待证式写成微分方程 $F'(x) = 0$ 的形式；
2. **积分求原函数**：通过求解对应 ODE 构造出辅助函数 $F(x)$；
3. **验证闭区间连续与开区间可导**；
4. **寻找端点或零点**：寻找 $x_1 < x_2$ 使得 $F(x_1) = F(x_2) = 0$；
5. **应用 Rolle 定理**：得出 $\exists \xi \in (x_1, x_2)$ 使得 $F'(\xi) = 0$。

## 板块 4：反例与边界陷阱
- **陷阱**：若 $f(x)$ 仅在开区间 $(a, b)$ 连续，端点极限不存在或不可导，不能直接用 Rolle 定理。

## 板块 5：经典竞赛范例
**题目**：设 $f \in C^2[0, 1]$，$f(0) = f(1) = 0$，且 $\min_{x \in [0, 1]} f(x) = -1$。证明：存在 $\xi \in (0, 1)$ 使得 $f''(\xi) \ge 8$。
**破局证明**：
1. 设最小值在 $x_0 \in (0, 1)$ 处取得，即 $f(x_0) = -1, f'(x_0) = 0$；
2. 在 $x_0$ 处对 $f(0)$ 和 $f(1)$ 作带 Lagrange 余项的 Taylor 展开：
   - $0 = f(0) = f(x_0) + f'(x_0)(0 - x_0) + \frac{1}{2} f''(\xi_1) x_0^2 \implies f''(\xi_1) = \frac{2}{x_0^2}$；
   - $0 = f(1) = f(x_0) + f'(x_0)(1 - x_0) + \frac{1}{2} f''(\xi_2)(1 - x_0)^2 \implies f''(\xi_2) = \frac{2}{(1 - x_0)^2}$；
3. 因 $x_0 \in (0, 1)$，必有 $\min(x_0, 1 - x_0) \le \frac{1}{2}$；
4. 若 $x_0 \le \frac{1}{2}$，则 $f''(\xi_1) = \frac{2}{x_0^2} \ge 8$；若 $1 - x_0 \le \frac{1}{2}$ 则 $f''(\xi_2) \ge 8$；
5. 结论得证。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
# 验证辅助函数构造表: F(x) = e^{kx}f(x) 满足 F' = e^{kx}(f' + kf)
f = sp.Function('f')(x)
k = sp.Symbol('k', real=True)
F = sp.exp(k * x) * f
assert sp.simplify(sp.diff(F, x) - sp.exp(k * x) * (sp.diff(f, x) + k * f)) == 0
# 经典范例的数值验证: f(x) = x² - x 于 [0,1], f(0)=f(1)=0
f_ex = x**2 - x
# Rolle: 存在 ξ ∈ (0,1), f'(ξ) = 2ξ - 1 = 0 ⟹ ξ = 1/2
xi_sol = sp.solve(sp.diff(f_ex, x), x)
assert xi_sol == [sp.Rational(1, 2)] and 0 < xi_sol[0] < 1
print("✅ Rolle 辅助函数验证: e^{kx}f 的导数公式与 ξ=1/2 实例")
```

