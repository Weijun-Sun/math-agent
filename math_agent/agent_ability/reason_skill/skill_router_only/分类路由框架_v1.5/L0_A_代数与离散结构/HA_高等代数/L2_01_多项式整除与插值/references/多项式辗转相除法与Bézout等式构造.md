# 多项式辗转相除法与Bézout等式构造

## 板块 1：核心定理与公式闭式
1. **多项式带余除法定理 (Division Algorithm)**：
   设 $F$ 为数域，对任意 $f(x), g(x) \in F[x]$ 且 $g(x) \ne 0$，存在唯一的多项式 $q(x), r(x) \in F[x]$，使得：
   $$f(x) = q(x) g(x) + r(x), \quad \text{其中 } \deg(r) < \deg(g) \text{ 或 } r(x) = 0$$
2. **Bézout 恒等式 (Bézout's Identity)**：
   设 $d(x) = \gcd(f(x), g(x))$ 为首一最大公因式，则存在 $u(x), v(x) \in F[x]$ 使得：
   $$u(x) f(x) + v(x) g(x) = d(x)$$
   特别地，$f(x)$ 与 $g(x)$ 互素当且仅当存在 $u(x), v(x)$ 使得 $u(x)f(x) + v(x)g(x) = 1$。
3. **互素推论**：若 $f(x) \mid g(x)h(x)$ 且 $\gcd(f(x), g(x)) = 1$，则 $f(x) \mid h(x)$。

## 板块 2：判定条件与触发特征
- 题面给出两个多项式互素，求线性组合形式或逆元；
- 证明矩阵多项式可逆或分式拆分；
- 涉及有理分式分解与中国剩余定理构造。

## 板块 3：标准推导/证明骨架 (CoT)
1. **正向辗转相除**：
   $$r_0 = f, \; r_1 = g; \quad r_{k-1} = q_k r_k + r_{k+1}, \quad \deg(r_{k+1}) < \deg(r_k)$$
   直到最后非零余式 $r_m = c \cdot d(x)$；
2. **逆向回代确定系数**：
   从 $r_m = r_{m-2} - q_{m-1} r_{m-1}$ 开始逐层向上消去余式，表达为 $u_k f + v_k g$；
3. **次数约束与唯一性**：若 $\gcd(f, g) = 1$，可唯一选取满足 $\deg(u) < \deg(g)$ 且 $\deg(v) < \deg(f)$ 的特解。

## 板块 4：反例与边界陷阱
- **非数域陷阱**：在整数环 $\mathbb{Z}[x]$ 上，Bézout 等式不成立（例如 $\gcd(2, x)=1$，但不存在 $u(x), v(x) \in \mathbb{Z}[x]$ 使得 $2u(x) + xv(x) = 1$）；
- **重根陷阱**：若 $f(x)$ 有重根，则 $\gcd(f(x), f'(x)) \ne 1$。

## 板块 5：经典竞赛范例
**题目**：设 $f(x) = x^3 - 1, g(x) = x^2 + x + 1$。在 $\mathbb{Q}[x]$ 中求 $u(x), v(x)$ 使得 $u(x)f(x) + v(x)g(x) = \gcd(f, g)$。
**解析**：
1. 作带余除法：$x^3 - 1 = (x - 1)(x^2 + x + 1) + 0$；
2. 故 $\gcd(f, g) = x^2 + x + 1$；
3. 取 $u(x) = 0, v(x) = 1$，即满足 $0 \cdot f(x) + 1 \cdot g(x) = g(x)$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
f = x**3 + 2*x + 1
g = x**2 + 1
gcd_poly, u, v = sp.gcdex(f, g)
assert sp.simplify(u*f + v*g - gcd_poly) == 0
print("✅ 多项式 Bézout 等式成立: u =", u, ", v =", v)
```
