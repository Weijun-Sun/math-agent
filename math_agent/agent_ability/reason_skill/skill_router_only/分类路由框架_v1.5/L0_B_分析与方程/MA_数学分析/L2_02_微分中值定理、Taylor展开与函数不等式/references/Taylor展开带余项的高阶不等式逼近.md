# Taylor展开带余项的高阶不等式逼近

## 板块 1：核心定理与公式闭式
带 Lagrange 余项的 $n$ 阶 Taylor 公式：
$$f(x) = \sum_{k=0}^n \frac{f^{(k)}(x_0)}{k!} (x - x_0)^k + \frac{f^{(n+1)}(\xi)}{(n+1)!} (x - x_0)^{n+1} \quad (\xi \text{ 介于 } x, x_0)$$

## 板块 2：判定条件与触发特征
- 已知 $f(x)$ 及其高阶导数 $f''(x), f'''(x)$ 的符号或界；
- 证明经典初等不等式（如 $e^x \ge 1 + x + \frac{x^2}{2}$，$\sin x > x - \frac{x^3}{6}$）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选择展开中心 $x_0$**（通常选对称中心或极值点 $x_0 = 0$）；
2. **展开到指定阶数**，写出具体余项 $\frac{f^{(n+1)}(\xi)}{(n+1)!} x^{n+1}$；
3. **分析余项符号**：由 $f^{(n+1)}(\xi) > 0$ 且 $x > 0$ 确定余项严格大于 0；
4. **截断高阶项得出单侧不等式**。

## 板块 4：反例与边界陷阱
- **陷阱**：余项符号依赖展开中心——$x < x_0$ 时 $(x - x_0)^{n+1}$ 的符号随 $n$ 奇偶变化，不能默认余项为正；
- **陷阱**：Peano 余项只保证 $o((x-x_0)^n)$ 渐近行为，不能用于证明"处处成立"的不等式（须用 Lagrange/积分余项）；
- **陷阱**：$f^{(n+1)}$ 有界性未验证时，Lagrange 余项的 $\xi$ 依赖 $x$，放缩须对整个区间一致。

## 板块 5：经典竞赛范例
**题目**：证明 $e^x \ge 1 + x + \frac{x^2}{2}$ 对一切 $x \ge 0$ 成立。
**解析**：
1. 取 $x_0 = 0$，$f(x) = e^x$ 的二阶 Taylor 展开（Lagrange 余项）：
$$e^x = 1 + x + \frac{x^2}{2} + \frac{e^\xi}{6} x^3, \quad \xi \in (0, x)$$
2. $x \ge 0$ 时余项 $\frac{e^\xi}{6}x^3 \ge 0$；
3. 故 $e^x \ge 1 + x + \frac{x^2}{2}$；
4. 更精细：三阶展开 $e^x = 1 + x + \frac{x^2}{2} + \frac{x^3}{6} + \frac{e^\xi}{24}x^4 \ge 1 + x + \frac{x^2}{2} + \frac{x^3}{6}$（递推可得任意阶下界）。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', positive=True)
# e^x 的展开与余项验证
f = sp.exp(x)
ser = sp.series(f, x, 0, 4).removeO()   # 1 + x + x²/2 + x³/6
assert sp.simplify(ser - (1 + x + x**2/2 + x**3/6)) == 0
# 不等式数值验证: e^x ≥ 1+x+x²/2 于 x ≥ 0
for xv in [0.1, 1, 2, 5]:
    assert sp.exp(xv) >= 1 + xv + xv**2/2
# 余项符号: e^ξ x³/6 ≥ 0
assert float(sp.integrate(x**2 * sp.exp(x) / 2, (x, 0, 1)).evalf()) > 0  # 积分余项
print("✅ Taylor 不等式验证: e^x ≥ 1 + x + x²/2 (x ≥ 0)")
```

