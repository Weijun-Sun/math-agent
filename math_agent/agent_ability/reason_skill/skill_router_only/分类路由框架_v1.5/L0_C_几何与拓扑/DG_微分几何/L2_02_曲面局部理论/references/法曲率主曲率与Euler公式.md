# 法曲率主曲率与Euler公式

## 板块 1：核心定理与公式闭式
1. **法曲率**：曲面上沿方向 $a\,\mathbf{r}_u+b\,\mathbf{r}_v$ 的法曲率为两个基本形式之比
   $$k_n=\frac{\mathrm{II}}{\mathrm{I}}=\frac{L\,a^2+2M\,ab+N\,b^2}{E\,a^2+2F\,ab+G\,b^2}$$
2. **Weingarten 映射（形状算子）**：$S=-\nabla\mathbf{n}$，其坐标矩阵为
   $$S=I^{-1}II=\frac{1}{EG-F^2}\begin{pmatrix}E&F\\F&G\end{pmatrix}^{-1}\begin{pmatrix}L&M\\M&N\end{pmatrix}$$
3. **主曲率**：$k_1,k_2$ 是形状算子 $S$ 的**特征值**，$K=k_1k_2$，$H=(k_1+k_2)/2$。
4. **Euler 公式**：设切平面内与主方向 $e_1$ 夹角为 $\theta$ 的方向，其法曲率
   $$k_n(\theta)=k_1\cos^2\theta+k_2\sin^2\theta$$

## 板块 2：判定条件与触发特征
- 题面要求计算主曲率、主方向、脐点，或验证某方向法曲率；
- 出现"法曲率、主曲率、主方向、形状算子、Weingarten 映射、Euler 公式、脐点"等关键词；
- 需要判断曲面是否为脐点曲面（$k_1=k_2$ 处处成立，如球面、平面）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造形状算子**：$S=I^{-1}II$；
2. **求特征值**：解特征方程 $\det(S-\lambda I)=0$ 得 $k_1,k_2$；
3. **求主方向**：对应特征向量即主方向；
4. **验证 Euler 公式**：沿主方向夹角 $\theta$，$k_n(\theta)=k_1\cos^2\theta+k_2\sin^2\theta$。

## 板块 4：反例与边界陷阱
- **主曲率是 S 的特征值**：若误把 $II$ 矩阵的特征值当主曲率，在 $F\neq0$ 或 $E,G\neq1$ 时出错；
- **脐点退化**：$k_1=k_2$ 处主方向不唯一（任意方向皆主方向），Euler 公式退化为常数；
- **H 的符号**：$H$ 依赖法向定向，$K$ 不依赖；脐点处 $H^2=K$。

## 板块 5：经典竞赛范例
**题目**：求圆柱面 $\mathbf{r}(u,v)=(R\cos u,\,R\sin u,\,v)$ 的主曲率，并说明其 Gauss 曲率。
**解析**：
1. $\mathbf{r}_u=(-R\sin u,R\cos u,0)$，$\mathbf{r}_v=(0,0,1)$，故 $E=R^2,F=0,G=1$；
2. $\mathbf{n}=(\cos u,\sin u,0)$，$L=\mathbf{r}_{uu}\cdot\mathbf{n}=-R$，$M=N=0$；
3. 形状算子 $S=I^{-1}II=\operatorname{diag}(1/R^2,1)\operatorname{diag}(-R,0)=\operatorname{diag}(-1/R,0)$；
4. 主曲率 $k_1=-1/R$（沿圆周方向），$k_2=0$（沿母线方向）；
5. $K=k_1k_2=0$，故圆柱面是可展曲面。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
theta, phi, R = sp.symbols('theta phi R', positive=True)
r = sp.Matrix([R*sp.sin(phi)*sp.cos(theta), R*sp.sin(phi)*sp.sin(theta), R*sp.cos(phi)])
r_t = sp.diff(r, theta); r_p = sp.diff(r, phi)
I_mat = sp.Matrix([[r_t.dot(r_t), r_t.dot(r_p)], [r_p.dot(r_t), r_p.dot(r_p)]])
n = r_t.cross(r_p) / r_t.cross(r_p).norm()
L = sp.diff(r_t, theta).dot(n); M = sp.diff(r_t, phi).dot(n); N = sp.diff(r_p, phi).dot(n)
II_mat = sp.Matrix([[L, M], [M, N]])
S = I_mat.inv() * II_mat
vals = {R: 2, theta: sp.pi/3, phi: sp.pi/4}
Snum = S.subs(vals).evalf()
eigs = list(Snum.eigenvals().keys())
assert all(abs(float(k) - 0.5) < 1e-9 for k in eigs)
print("✅ 球面形状算子 S=I^-1 II 的主曲率均为 1/R=0.5（脐点），Euler 公式任意方向成立断言成立")
```
