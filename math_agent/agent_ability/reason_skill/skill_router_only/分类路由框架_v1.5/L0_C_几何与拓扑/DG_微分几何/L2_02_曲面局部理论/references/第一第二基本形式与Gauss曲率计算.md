# 第一第二基本形式与Gauss曲率计算

## 板块 1：核心定理与公式闭式
1. **第一基本形式**：设参数曲面 $\mathbf{r}(u,v)$，记 $\mathbf{r}_u=\partial_u\mathbf{r}$，$\mathbf{r}_v=\partial_v\mathbf{r}$，则
   $$E=\mathbf{r}_u\cdot\mathbf{r}_u,\quad F=\mathbf{r}_u\cdot\mathbf{r}_v,\quad G=\mathbf{r}_v\cdot\mathbf{r}_v,\qquad \mathrm{I}=E\,du^2+2F\,du\,dv+G\,dv^2$$
2. **单位法向量**：
   $$\mathbf{n}=\frac{\mathbf{r}_u\times\mathbf{r}_v}{|\mathbf{r}_u\times\mathbf{r}_v|},\qquad |\mathbf{r}_u\times\mathbf{r}_v|=\sqrt{EG-F^2}$$
3. **第二基本形式**：
   $$L=\mathbf{r}_{uu}\cdot\mathbf{n},\quad M=\mathbf{r}_{uv}\cdot\mathbf{n},\quad N=\mathbf{r}_{vv}\cdot\mathbf{n},\qquad \mathrm{II}=L\,du^2+2M\,du\,dv+N\,dv^2$$
4. **Gauss 曲率与平均曲率**：
   $$K=\frac{LN-M^2}{EG-F^2},\qquad H=\frac{EN-2FM+GL}{2(EG-F^2)}$$

## 板块 2：判定条件与触发特征
- 题面给出曲面参数方程（球面、环面、旋转曲面、柱面、二次曲面），要求计算基本形式或曲率；
- 出现"第一基本形式、第二基本形式、Gauss 曲率、平均曲率、度量系数 E F G"等关键词；
- 需要判断曲面是否为可展曲面（K=0）或极小曲面（H=0）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **一阶导**：计算 $\mathbf{r}_u,\mathbf{r}_v$，求 $E,F,G$；
2. **法向量**：求 $\mathbf{n}=(\mathbf{r}_u\times\mathbf{r}_v)/|\mathbf{r}_u\times\mathbf{r}_v|$；
3. **二阶导**：计算 $\mathbf{r}_{uu},\mathbf{r}_{uv},\mathbf{r}_{vv}$，求 $L,M,N$；
4. **代入**：$K=(LN-M^2)/(EG-F^2)$，$H=(EN-2FM+GL)/(2(EG-F^2))$。

## 板块 4：反例与边界陷阱
- **参数正则性**：要求 $|\mathbf{r}_u\times\mathbf{r}_v|=\sqrt{EG-F^2}\neq 0$，否则法向量未定义；
- **法向定向**：$\mathbf{n}$ 反向时 $L,M,N$ 与 $H$ 变号，但 $K$ 不变；
- **交叉项**：$F\neq 0$ 时不能把 $I,II$ 当对角矩阵处理，分母 $EG-F^2$ 不能漏。

## 板块 5：经典竞赛范例
**题目**：求半径为 $R$ 的球面 $\mathbf{r}(\theta,\varphi)=(R\sin\varphi\cos\theta,\,R\sin\varphi\sin\theta,\,R\cos\varphi)$ 的 Gauss 曲率与平均曲率。
**解析**：
1. $\mathbf{r}_\theta=(-R\sin\varphi\sin\theta,\,R\sin\varphi\cos\theta,\,0)$，$\mathbf{r}_\varphi=(R\cos\varphi\cos\theta,\,R\cos\varphi\sin\theta,\,-R\sin\varphi)$；
2. $E=R^2\sin^2\varphi$，$F=0$，$G=R^2$；
3. 单位法向量（向心方向）$\mathbf{n}=-(\sin\varphi\cos\theta,\sin\varphi\sin\theta,\cos\varphi)$；
4. $L=\mathbf{r}_{\theta\theta}\cdot\mathbf{n}=R\sin^2\varphi$，$M=0$，$N=R$；
5. $K=\dfrac{LN-M^2}{EG-F^2}=\dfrac{R^2\sin^2\varphi}{R^4\sin^2\varphi}=\dfrac{1}{R^2}$；
6. $H=\dfrac{EN-2FM+GL}{2(EG-F^2)}=\dfrac{2R^3\sin^2\varphi}{2R^4\sin^2\varphi}=\dfrac{1}{R}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
theta, phi, R = sp.symbols('theta phi R', positive=True)
r = sp.Matrix([R*sp.sin(phi)*sp.cos(theta), R*sp.sin(phi)*sp.sin(theta), R*sp.cos(phi)])
r_t = sp.diff(r, theta); r_p = sp.diff(r, phi)
E = r_t.dot(r_t); F = r_t.dot(r_p); G = r_p.dot(r_p)
n = r_t.cross(r_p) / r_t.cross(r_p).norm()
L = sp.diff(r_t, theta).dot(n)
M = sp.diff(r_t, phi).dot(n)
N = sp.diff(r_p, phi).dot(n)
K = (L*N - M**2)/(E*G - F**2)
H = (E*N - 2*F*M + G*L)/(2*(E*G - F**2))
vals = {R: 2, theta: sp.pi/3, phi: sp.pi/4}
assert abs(K.subs(vals).evalf() - sp.Rational(1, 4)) < 1e-12
assert abs(H.subs(vals).evalf()**2 - sp.Rational(1, 4)) < 1e-12
print("✅ 球面 Gauss 曲率 K=1/R^2=1/4、平均曲率 |H|=1/R=1/2 断言成立")
```
