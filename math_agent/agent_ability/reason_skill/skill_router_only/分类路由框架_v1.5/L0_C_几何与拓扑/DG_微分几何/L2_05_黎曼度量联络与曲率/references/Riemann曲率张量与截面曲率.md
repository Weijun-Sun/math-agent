# Riemann曲率张量与截面曲率

## 板块 1：核心定理与公式闭式
1. **Riemann 曲率张量**（约定 $R^l_{ijk}$ 由 $R(\partial_i,\partial_j)\partial_k=R^l_{ijk}\partial_l$）：
   $$R^l_{ijk}=\frac{\partial \Gamma^l_{jk}}{\partial x^i}-\frac{\partial \Gamma^l_{ik}}{\partial x^j}+\Gamma^l_{im}\Gamma^m_{jk}-\Gamma^l_{jm}\Gamma^m_{ik}$$
2. **对称性**（降指标 $R_{ijkl}=g_{im}R^m_{jkl}$）：
   $$R_{ijkl}=-R_{jikl}=-R_{ijlk}=R_{klij},\qquad R_{ijkl}+R_{iklj}+R_{iljk}=0\ (\text{第一 Bianchi})$$
3. **截面曲率**：对点 $p$ 的二维截面 $\sigma=\operatorname{span}\{u,v\}$：
   $$K(\sigma)=\frac{R_{ijkl}u^iv^ju^kv^l}{|u|^2|v|^2-\langle u,v\rangle^2}=\frac{R(u,v,u,v)}{|u\wedge v|^2}$$
4. **常曲率空间**：$K\equiv c$（常数）$\iff R_{ijkl}=c\,(g_{ik}g_{jl}-g_{il}g_{jk})$。

## 板块 2：判定条件与触发特征
- 题面要求计算曲率张量分量、截面曲率，或判断常曲率/平坦空间；
- 出现"Riemann 曲率张量、截面曲率、Bianchi 恒等式、常曲率、平坦"等关键词；
- 需要由度量求曲率（球面、双曲、环面、Poincaré 半平面等）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **算 Christoffel**：由度量求 $\Gamma^k_{ij}$；
2. **算曲率**：代入 $R^l_{ijk}$ 公式，逐项计算；
3. **降指标**：$R_{ijkl}=g_{im}R^m_{jkl}$；
4. **求截面曲率**：$K=R(u,v,u,v)/(|u|^2|v|^2-\langle u,v\rangle^2)$。

## 板块 4：反例与边界陷阱
- **指标约定**：不同文献 $R^l_{ijk}$ 符号可能差一个负号，计算须前后一致；
- **截面曲率归一化**：分母是 Gram 行列式 $|u|^2|v|^2-\langle u,v\rangle^2$，非正交向量不能简化为 $|u||v|$ 平方；
- **平坦判定**：$R^l_{ijk}\equiv0$ 才平坦；单个 Christoffel 非零不代表曲率非零（如极坐标 $\Gamma^r_{\theta\theta}=-r$ 但平面平坦）。

## 板块 5：经典竞赛范例
**题目**：求半径 $R$ 球面度量 $ds^2=R^2(d\theta^2+\sin^2\theta\,d\varphi^2)$ 的截面曲率。
**解析**：
1. 记 $x^1=\theta$，$x^2=\varphi$，$g_{11}=R^2$，$g_{22}=R^2\sin^2\theta$，其余为 0；
2. 非零 Christoffel：$\Gamma^1_{22}=-\sin\theta\cos\theta$，$\Gamma^2_{12}=\Gamma^2_{21}=\cot\theta$；
3. $R^1_{212}=\partial_1\Gamma^1_{22}-\Gamma^1_{22}\Gamma^2_{12}=-( \cos^2\theta-\sin^2\theta)+\cos^2\theta=\sin^2\theta$；
4. $R_{1212}=g_{11}R^1_{212}=R^2\sin^2\theta$；
5. $K=\dfrac{R_{1212}}{g_{11}g_{22}-g_{12}^2}=\dfrac{R^2\sin^2\theta}{R^4\sin^2\theta}=\dfrac{1}{R^2}$，为常曲率空间。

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
R1212 = g[0,0]*Rm[0][1][0][1]
K = sp.simplify(R1212/(g[0,0]*g[1,1]))
assert sp.simplify(K - 1/R**2) == 0
print("✅ 球面截面曲率 K = 1/R^2 (常曲率) 断言成立")
```
