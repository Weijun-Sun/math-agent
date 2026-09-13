# Stolz-Cesaro定理与未定式极限

## 板块 1：核心定理与公式闭式
设 $\{b_n\}$ 严格单调递增且 $\lim_{n \to \infty} b_n = +\infty$（*／$\infty$ 型）。若
$$\lim_{n \to \infty} \frac{a_n - a_{n-1}}{b_n - b_{n-1}} = L \quad (L \in [-\infty, +\infty])$$
则
$$\lim_{n \to \infty} \frac{a_n}{b_n} = L$$

对于 $\frac{0}{0}$ 型：设 $a_n \to 0, b_n \to 0$ 且 $\{b_n\}$ 严格单调递减，若差分商极限为 $L$，则 $\frac{a_n}{b_n} \to L$。

## 板块 2：判定条件与触发特征
- 题面出现形如 $\lim_{n \to \infty} \frac{1}{n^p} \sum_{k=1}^n f(k)$ 或 $\lim_{n \to \infty} \frac{x_n}{n}$；
- 递推数列求渐近阶：已知 $x_{n+1} - x_n = f(x_n)$，推导 $n x_n^p$ 的极限。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造差分**：设 $A_n = a_n - a_{n-1}, B_n = b_n - b_{n-1}$；
2. **检验单调性**：显式检验 $b_n - b_{n-1} > 0$ 对充分大 $n$ 恒成立，且 $b_n \to +\infty$；
3. **计算差分极限**：利用 Taylor 展开或等价无穷小计算 $\lim_{n \to \infty} \frac{A_n}{B_n}$；
4. **回代原极限**：应用 Stolz-Cesaro 定理得出 $\lim \frac{a_n}{b_n} = L$。

## 板块 4：反例与边界陷阱
- **反例**：若 $b_n$ 不单调（例如 $b_n = n + (-1)^n \sqrt{n}$），即使 $\frac{a_n - a_{n-1}}{b_n - b_{n-1}}$ 不收敛，$\frac{a_n}{b_n}$ 仍可能收敛。
- **陷阱**：Stolz 定理逆命题不成立，差分商不收敛不能推出原式不收敛。

## 板块 5：经典竞赛范例
**题目**：设 $x_0 \in (0, \pi)$，递推定义 $x_{n+1} = \sin x_n$。求 $\lim_{n \to \infty} \sqrt{n} x_n$。
**破局证明**：
1. 易知 $x_n \in (0, \pi)$ 单调递减且 $x_n \to 0$；
2. 考虑 $\frac{1}{x_{n+1}^2} - \frac{1}{x_n^2} = \frac{1}{\sin^2 x_n} - \frac{1}{x_n^2} = \frac{x_n^2 - \sin^2 x_n}{x_n^2 \sin^2 x_n} = \frac{x_n^2 - (x_n - \frac{x_n^3}{6} + O(x_n^5))^2}{x_n^4(1 + O(x_n^2))} = \frac{\frac{1}{3}x_n^4 + O(x_n^6)}{x_n^4 + O(x_n^6)} \to \frac{1}{3}$；
3. 令 $a_n = \frac{1}{x_n^2}, b_n = n$。由 Stolz 定理，$\lim \frac{1/x_n^2}{n} = \lim (\frac{1}{x_{n+1}^2} - \frac{1}{x_n^2}) = \frac{1}{3}$；
4. 故 $\lim_{n \to \infty} n x_n^2 = 3 \implies \lim_{n \to \infty} \sqrt{n} x_n = \sqrt{3}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
diff_expr = (1/sp.sin(x)**2 - 1/x**2).series(x, 0, 4)
print("差分展开:", diff_expr) # 输出 1/3 + O(x^2)
```
