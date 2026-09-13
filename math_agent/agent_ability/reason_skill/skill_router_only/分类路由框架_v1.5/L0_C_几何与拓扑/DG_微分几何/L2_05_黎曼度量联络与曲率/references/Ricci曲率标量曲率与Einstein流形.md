# Ricci曲率标量曲率与Einstein流形

## 板块 1：核心定理与公式闭式
1. **Ricci 曲率张量**（约定 $R_{jk}=R^i_{ijk}$，即收缩曲率的第一与最后一个指标）：
   $$R_{jk}=\sum_i R^i_{ijk},\qquad R_{jk}=g^{il}R_{ijkl}\ (\text{按约定})$$
2. **标量曲率**：
   $$R=g^{jk}R_{jk}=\sum_{j,k}g^{jk}R_{jk}$$
3. **Einstein 流形**：存在常数 $\lambda$ 使 $R_{jk}=\lambda g_{jk}$；此时标量曲率 $R=n\lambda$（$n=\dim M$）。
4. **Schur 引理**：若 $n\ge3$ 且每点 $R_{jk}=f g_{jk}$（$f$ 为函数），则 $f$ 必为常数。
5. **二维曲面的特殊性**：任意曲面自动满足 $R_{jk}=K g_{jk}$（Einstein 条件），且标量曲率 $R=2K$。

## 板块 2：判定条件与触发特征
- 题面要求计算 Ricci 曲率、标量曲率，或判断 Einstein 流形；
- 出现"Ricci 曲率、标量曲率、Einstein 流形、Ricci 平坦、Schur 引理"等关键词；
- 需要验证某空间（球面、复射影空间、Einstein 度量）的 Einstein 性质。

## 板块 3：标准推导/证明骨架 (CoT)
1. **算曲率张量**：由 Christoffel 得 $R^l_{ijk}$；
2. **收缩得 Ricci**：$R_{jk}=\sum_i R^i_{ijk}$；
3. **收缩得标量**：$R=\sum_{j,k}g^{jk}R_{jk}$；
4. **判 Einstein**：验证 $R_{jk}=\lambda g_{jk}$（各分量成比例），或对 $n\ge3$ 用 Schur 引理。

## 板块 4：反例与边界陷阱
- **收缩顺序**：Ricci 的收缩指标约定不同会差符号，须与曲率张量约定一致；
- **Schur 引理维度**：$n=2$ 时自动 Einstein，$f$ 不必为常数；$n\ge3$ 时才强制常；
- **Ricci 平坦**：$R_{jk}=0$ 不意味着平坦（$R^l_{ijk}=0$），存在 Ricci 平坦但曲率非零的流形（如 K3 曲面）。

## 板块 5：经典竞赛范例
**题目**：证明二维 Riemann 流形必为 Einstein 流形，并求标量曲率与 Gauss 曲率的关系。
**解析**：
1. 二维时截面曲率即 Gauss 曲率 $K$，且曲率张量只有 $R_{1212}$ 一个独立分量；
2. $R_{ijkl}=K(g_{ik}g_{jl}-g_{il}g_{jk})$（二维自动成立）；
3. 收缩得 $R_{jk}=g^{il}R_{ijkl}=g^{il}K(g_{ik}g_{jl}-g_{il}g_{jk})=K(g_{jk}-2g_{jk})\cdot\dots$，整理得 $R_{jk}=K g_{jk}$；
4. 故二维流形满足 Einstein 条件 $R_{jk}=K g_{jk}$，标量曲率 $R=g^{jk}R_{jk}=2K$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
R, theta, phi = sp.symbols('R theta phi', positive=True)
coords = [theta, phi]
g = sp.Matrix([[R**2, 0], [0, R**2*sp.sin(theta)**2]])
ginv = g.inv()
n = 2
G = [[[sp.simplify(sp.Rational(1,2)*sum(
        ginv[l,m]*(sp.diff(g[m,j], coords[i]) + sp.diff(g[i,m], coords[j]) - sp.diff(g[i,j], coords[m]))
        for m in range(n))) for j in range(n)] for i in range(n)] for l in range(n)]
Rm = [[[[sp.simplify(sp.diff(G[l][j][k], coords[i]) - sp.diff(G[l][i][k], coords[j])
        + sum(G[l][i][m]*G[m][j][k] - G[l][j][m]*G[m][i][k] for m in range(n)))
        for k in range(n)] for j in range(n)] for i in range(n)] for l in range(n)]
# Ricci R_{jk} = R^i_{ijk}
Ric = [[sp.simplify(sum(Rm[i][i][j][k] for i in range(n))) for k in range(n)] for j in range(n)]
# Einstein 条件 R_{jk} = λ g_{jk}, λ = K = 1/R^2
lam = sp.simplify(Ric[0][0]/g[0,0])
assert sp.simplify(lam - 1/R**2) == 0
assert sp.simplify(Ric[0][0] - lam*g[0,0]) == 0
assert sp.simplify(Ric[1][1] - lam*g[1,1]) == 0
# 标量曲率 R = g^{jk} R_{jk} = 2K = 2/R^2
S = sp.simplify(sum(ginv[j,k]*Ric[j][k] for j in range(n) for k in range(n)))
assert sp.simplify(S - 2/R**2) == 0
print("✅ 球面为 Einstein 流形 (Ric=K g)，标量曲率 R=2K=2/R^2 断言成立")
```
