# Riemann度量与Levi-Civita联络

## 板块 1：核心定理与公式闭式
1. **Riemann 度量**：光滑对称正定张量场 $g=g_{ij}\,dx^i\otimes dx^j$，弧长 $ds^2=g_{ij}dx^idx^j$。
2. **Christoffel 符号**：
   $$\Gamma^k_{ij}=\frac12 g^{kl}\left(\frac{\partial g_{jl}}{\partial x^i}+\frac{\partial g_{il}}{\partial x^j}-\frac{\partial g_{ij}}{\partial x^l}\right)$$
   其中 $(g^{kl})=(g_{kl})^{-1}$，且 $\Gamma^k_{ij}=\Gamma^k_{ji}$（无挠）。
3. **协变导数**：对向量场分量
   $$\nabla_i V^k=\frac{\partial V^k}{\partial x^i}+\Gamma^k_{ij}V^j$$
4. **Levi-Civita 联络**：满足（1）无挠 $\nabla_XY-\nabla_YX=[X,Y]$；（2）度量兼容 $\nabla g=0$。它是唯一同时满足二者的联络，系数由上式唯一确定。

## 板块 2：判定条件与触发特征
- 题面给出度量（极坐标、球面、双曲、Poincaré 度量等），要求计算 Christoffel 符号或协变导数；
- 出现"Christoffel 符号、联络、协变导数、度量兼容、无挠、平行移动"等关键词；
- 需要验证 Levi-Civita 联络的唯一性或计算测地线方程中的联络系数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写度量**：给出 $g_{ij}$ 与逆矩阵 $g^{ij}$；
2. **代入公式**：$\Gamma^k_{ij}=\frac12 g^{kl}(\partial_i g_{jl}+\partial_j g_{il}-\partial_l g_{ij})$；
3. **验证对称**：$\Gamma^k_{ij}=\Gamma^k_{ji}$；
4. **（可选）验证度量兼容**：$\nabla_k g_{ij}=\partial_k g_{ij}-\Gamma^l_{ki}g_{lj}-\Gamma^l_{kj}g_{il}=0$。

## 板块 4：反例与边界陷阱
- **Christoffel 符号非张量**：$\Gamma^k_{ij}$ 在坐标变换下含二阶导附加项，不能像张量那样变换；
- **对称性**：Levi-Civita 联络无挠 $\Gamma^k_{ij}=\Gamma^k_{ji}$，有挠联络不满足；
- **逆矩阵**：$g^{kl}$ 是 $g_{ij}$ 的逆，需用 $g^{ij}g_{jl}=\delta^i_l$ 正确求逆。

## 板块 5：经典竞赛范例
**题目**：求极坐标度量 $ds^2=dr^2+r^2d\theta^2$ 的 Christoffel 符号。
**解析**：
1. $g_{rr}=1$，$g_{\theta\theta}=r^2$，其余为 0；$g^{rr}=1$，$g^{\theta\theta}=1/r^2$；
2. $\Gamma^r_{\theta\theta}=-\frac12 g^{rr}\frac{\partial g_{\theta\theta}}{\partial r}=-\frac12\cdot 2r=-r$；
3. $\Gamma^\theta_{r\theta}=\Gamma^\theta_{\theta r}=\frac12 g^{\theta\theta}\frac{\partial g_{\theta\theta}}{\partial r}=\frac12\cdot\frac{1}{r^2}\cdot 2r=\frac1r$；
4. 其余 Christoffel 符号为 0。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
r, theta = sp.symbols('r theta', positive=True)
coords = [r, theta]
g = sp.Matrix([[1, 0], [0, r**2]])
ginv = g.inv()
n = 2
G = [[[sp.simplify(sp.Rational(1,2)*sum(
        ginv[k,m]*(sp.diff(g[m,j], coords[i]) + sp.diff(g[i,m], coords[j]) - sp.diff(g[i,j], coords[m]))
        for m in range(n))) for j in range(n)] for i in range(n)] for k in range(n)]
# 验证 Γ^r_θθ = -r (k=0,i=1,j=1), Γ^θ_rθ = 1/r (k=1,i=0,j=1)
assert sp.simplify(G[0][1][1] + r) == 0
assert sp.simplify(G[1][0][1] - 1/r) == 0
print("✅ 极坐标 Christoffel 符号 Γ^r_θθ=-r、Γ^θ_rθ=1/r 断言成立")
```
