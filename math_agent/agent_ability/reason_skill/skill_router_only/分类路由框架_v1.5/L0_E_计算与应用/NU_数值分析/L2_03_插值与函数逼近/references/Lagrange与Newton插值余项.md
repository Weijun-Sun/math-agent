# Lagrange与Newton插值余项

## 板块 1：核心定理与公式闭式
1. **Lagrange 插值多项式**：给定互异节点 $(x_i, y_i)_{i=0}^n$，
   $$L_n(x) = \sum_{i=0}^n y_i l_i(x),\qquad l_i(x) = \prod_{j\ne i}\frac{x - x_j}{x_i - x_j}$$
   基函数满足 $l_i(x_j) = \delta_{ij}$。
2. **Newton 插值多项式（差商形式）**：
   $$N_n(x) = f[x_0] + f[x_0,x_1](x-x_0) + \cdots + f[x_0,\dots,x_n]\prod_{i=0}^{n-1}(x-x_i)$$
   差商递推 $f[x_i,\dots,x_{i+k}] = \frac{f[x_{i+1},\dots,x_{i+k}] - f[x_i,\dots,x_{i+k-1}]}{x_{i+k} - x_i}$。
3. **插值余项**：若 $f\in C^{n+1}[a,b]$，$x_0,\dots,x_n\in[a,b]$，则对任意 $x\in[a,b]$ 存在 $\xi\in(a,b)$ 使
   $$R_n(x) = f(x) - L_n(x) = \frac{f^{(n+1)}(\xi)}{(n+1)!}\prod_{i=0}^{n}(x - x_i)$$
4. **余项界**：$|R_n(x)| \le \frac{M_{n+1}}{(n+1)!}\prod_{i=0}^n |x-x_i|$，其中 $M_{n+1} = \max_{[a,b]}|f^{(n+1)}|$。

## 板块 2：判定条件与触发特征
- 题面给节点与函数值，要求构造 Lagrange 或 Newton 插值多项式；
- 要求估计插值误差界或求余项；
- 比较两种形式的计算量与数值稳定性。

## 板块 3：标准推导/证明骨架 (CoT)
1. **余项推导**：设 $w(t) = \prod_{i=0}^n(t-x_i)$，构造 $F(t) = f(t) - L_n(t) - K w(t)$；
2. **反复用 Rolle 定理**：$F$ 在 $n+2$ 个点（$x_0,\dots,x_n,x$）为零，故 $F^{(n+1)}$ 有零点 $\xi$；
3. **解出 $K$**：$0 = f^{(n+1)}(\xi) - (n+1)!\,K \implies K = \frac{f^{(n+1)}(\xi)}{(n+1)!}$；
4. **代回得余项** $R_n(x) = K w(x) = \frac{f^{(n+1)}(\xi)}{(n+1)!}w(x)$，取绝对值放大得误差界。

## 板块 4：反例与边界陷阱
- **Runge 现象**：$f(x) = 1/(1+x^2)$ 在 $[-5,5]$ 上等距高次插值在端点剧烈震荡，$n$ 增大误差反而发散；
- **余项中的 $\xi$ 依赖 $x$**：估计误差只能用 $M_{n+1}$ 上界，不能把 $\xi$ 当固定点；
- **节点互异**：Lagrange/Newton 插值要求节点互异，节点重合需改用 Hermite 插值。

## 板块 5：经典竞赛范例
**题目**：已知 $f(0)=1, f(1)=2, f(2)=3$，求二次 Lagrange 插值多项式 $L_2(x)$，并求 $f(x)=x^3$ 时的插值余项。
**解析**：
1. 基函数 $l_0 = \frac{(x-1)(x-2)}{2}$，$l_1 = -x(x-2)$，$l_2 = \frac{x(x-1)}{2}$；
2. $L_2(x) = 1\cdot l_0 + 2\cdot l_1 + 3\cdot l_2 = x + 1$；
3. 若 $f(x)=x^3$，$f^{(3)} = 6$，余项 $R_2(x) = \frac{6}{3!}x(x-1)(x-2) = x(x-1)(x-2)$，恰等于 $x^3 - (x+1)$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
pts = [(0,1),(1,2),(2,3)]
def l(i):
    xi = pts[i][0]
    return sp.prod([(x - pts[j][0])/(xi - pts[j][0]) for j in range(len(pts)) if j != i])
L = sum(pts[i][1]*l(i) for i in range(len(pts)))
assert sp.simplify(L - (x+1)) == 0
R = sp.expand(x**3 - L)
assert sp.simplify(R - x*(x-1)*(x-2)) == 0
print("✅ Lagrange 插值与余项断言成立: L2(x)=x+1, R2(x)=x(x-1)(x-2)")
```
