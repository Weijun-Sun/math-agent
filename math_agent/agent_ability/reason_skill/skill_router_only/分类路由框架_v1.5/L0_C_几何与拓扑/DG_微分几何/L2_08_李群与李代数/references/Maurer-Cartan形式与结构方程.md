# Maurer-Cartan形式与结构方程

## 板块 1：核心定理与公式闭式
1. **Maurer-Cartan 形式**：对矩阵李群 $G$，定义取值于 $\mathfrak{g}$ 的 1-形式
   $$\omega=g^{-1}\,dg$$
   它是左不变的：$L_h^*\omega=\omega$。
2. **结构方程（Maurer-Cartan 方程）**：
   $$d\omega+\frac12[\omega,\omega]=0,\qquad \text{等价地 } d\omega+\omega\wedge\omega=0$$
   其中 $[\omega,\omega]=2\,\omega\wedge\omega$（矩阵值的楔积）。
3. **分量形式（结构常数）**：取 $\mathfrak{g}$ 的基 $\{X_i\}$，$[X_i,X_j]=c^k_{ij}X_k$，对偶 1-形式 $\{\omega^i\}$ 满足
   $$d\omega^k=-\frac12 c^k_{ij}\,\omega^i\wedge\omega^j$$

## 板块 2：判定条件与触发特征
- 题面要求计算 Maurer-Cartan 形式、验证结构方程，或由结构常数写对偶形式的微分；
- 出现"Maurer-Cartan 形式、$g^{-1}dg$、结构方程、左不变形式、结构常数"等关键词；
- 涉及 $SO(3)$、$SU(2)$、仿射群等具体群的左不变形式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写 Maurer-Cartan 形式**：$\omega=g^{-1}dg$（矩阵值 1-形式）；
2. **左不变性**：由 $d(L_h g)=h\,dg$ 得 $(L_h)^*\omega=h^{-1}gg^{-1}dg=\omega$；
3. **取外微分**：$d\omega=d(g^{-1})\wedge dg=-g^{-1}dg\wedge g^{-1}dg=-\omega\wedge\omega$；
4. **得结构方程**：$d\omega+\omega\wedge\omega=0$。

## 板块 4：反例与边界陷阱
- **楔积不可交换**：$[\omega,\omega]=2\omega\wedge\omega$，矩阵值 1-形式的楔积不等于 0（除非 $\mathfrak{g}$ 交换）；
- **左/右不变**：左不变形式与右不变形式的选取影响结构常数符号；
- **$g^{-1}dg$ 与 $dg\,g^{-1}$ 不同**：后者是右不变的，两者差伴随作用。

## 板块 5：经典竞赛范例
**题目**：求仿射群 $G=\left\{\begin{pmatrix}a&b\\0&1\end{pmatrix}:a>0,b\in\mathbb{R}\right\}$ 的 Maurer-Cartan 形式并验证结构方程。
**解析**：
1. $g^{-1}=\begin{pmatrix}1/a&-b/a\\0&1\end{pmatrix}$，$dg=\begin{pmatrix}da&db\\0&0\end{pmatrix}$；
2. $\omega=g^{-1}dg=\begin{pmatrix}da/a&db/a\\0&0\end{pmatrix}$，记 $\omega^1=da/a$，$\omega^2=db/a$；
3. $d\omega^2=d(db/a)=-da\wedge db/a^2$，$\omega^1\wedge\omega^2=(da/a)\wedge(db/a)=da\wedge db/a^2$；
4. 故 $d\omega^2+\omega^1\wedge\omega^2=0$，即结构方程 $d\omega+\omega\wedge\omega=0$ 成立。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
a, b = sp.symbols('a b', positive=True)
# ax+b 仿射群 g=[[a,b],[0,1]], Maurer-Cartan 形式 ω = g^{-1} dg = [[da/a, db/a],[0,0]]
# 记 ω1 = (1/a) da, ω2 = (1/a) db
# 结构方程 dω + ω∧ω = 0: 检验 (1,2) 分量 dω2 + ω1∧ω2 = 0
d_omega2 = sp.diff(1/a, a)   # dω2 = ∂(1/a)/∂a da∧db = -1/a^2 da∧db
wedge_12 = (1/a)*(1/a)       # ω1∧ω2 = (1/a da)∧(1/a db) = 1/a^2 da∧db
assert sp.simplify(d_omega2 + wedge_12) == 0
print("✅ Maurer-Cartan 结构方程 dω + ω∧ω = 0 在仿射群 ax+b 上断言成立")
```
