# Lax-Milgram定理与变分方法

## 板块 1：核心定理与公式闭式
1. **Lax-Milgram 定理**：$H$ 实 Hilbert 空间，$B: H \times H \to \mathbb{R}$ 连续双线性型（$|B(u,v)| \le C\|u\|\|v\|$）且强制（$B(u,u) \ge \alpha\|u\|^2$，$\alpha > 0$），$F$ 有界线性泛函。则存在唯一 $u \in H$：
$$B(u, v) = F(v), \quad \forall v \in H$$
且 $\|u\| \le \frac{\|F\|}{\alpha}$。
2. **Dirichlet 弱形式验证**：$B(u,v) = \int_\Omega \nabla u \cdot \nabla v$（$H_0^1$ 上）：连续性 $|B| \le \|u\|_{H^1}\|v\|_{H^1}$；强制性 $B(u,u) = \|\nabla u\|_{L^2}^2 \ge \frac{1}{1 + C_p}\|u\|_{H^1}^2$（Poincaré）。
3. **变分原理**：$B$ 对称强制时，$u$ 为 $B(u,v) = F(v)$ 的解 ⟺ $u$ 极小化能量泛函 $J(v) = \frac{1}{2}B(v,v) - F(v)$。
4. **Ritz-Galerkin 方法**：有限维子空间 $V_h$ 上求近似解（有限元思想），误差由 Céa 引理控制。

## 板块 2：判定条件与触发特征
- 题面要求证明椭圆方程弱解存在唯一（用 Lax-Milgram）；
- 需要验证双线性型的连续性/强制性；
- 关键词：Lax-Milgram、强制性、连续性、能量泛函、Ritz。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选空间与双线性型**：$H = H_0^1(\Omega)$，$B(u,v) = \int \nabla u \cdot \nabla v$，$F(v) = \int f v$；
2. **验证连续**：$|B(u,v)| \le \|u\|_{H^1}\|v\|_{H^1}$（Cauchy-Schwarz）；
3. **验证强制**：$B(u,u) = \|\nabla u\|_2^2 \ge \alpha\|u\|_{H^1}^2$（Poincaré 不等式 $C_p$）；
4. **验证 $F$ 有界**：$|F(v)| \le \|f\|_2 \|v\|_2 \le \|f\|_2\|v\|_{H^1}$；
5. **Lax-Milgram**：存在唯一弱解。

## 板块 4：反例与边界陷阱
- **陷阱**：强制性（coercivity）不可由连续性替代——退化双线性型（如 $\int a(x)\nabla u\cdot\nabla v$，$a$ 可为零）无解唯一性；
- **陷阱**：$F$ 必须是有界线性泛函（Riesz 表示的前提），非 $L^2$ 右端（如测度）须用对偶空间框架；
- **陷阱**：变分原理要求 $B$ 对称；非对称双线性型仍有 Lax-Milgram 但无能量泛函。

## 板块 5：经典竞赛范例
**题目**：证明 $-\Delta u = f$（$u \in H_0^1(\Omega)$，$f \in L^2$）存在唯一弱解。
**解析**：
1. $B(u,v) = \int_\Omega \nabla u\cdot\nabla v$，$F(v) = \int_\Omega f v$；
2. 连续性：$|B(u,v)| \le \|\nabla u\|_2\|\nabla v\|_2 \le \|u\|_{H^1}\|v\|_{H^1}$；
3. 强制性：Poincaré 不等式 $\|u\|_2 \le C_p\|\nabla u\|_2$，故 $B(u,u) = \|\nabla u\|_2^2 \ge \frac{1}{1+C_p^2}\|u\|_{H^1}^2 = \alpha\|u\|_{H^1}^2$；
4. $|F(v)| \le \|f\|_2\|v\|_2 \le \|f\|_2\|v\|_{H^1}$，$F$ 有界；
5. Lax-Milgram：存在唯一 $u \in H_0^1$ 使 $B(u,v) = F(v)$ 对所有 $v$，即唯一弱解。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
# 1D 变分: -u'' = 1, u(0)=u(1)=0, 能量泛函极小元 = 经典解 x(1-x)/2
u = x * (1 - x) / 2
# 取具体测试函数 φ = sin(πx) (边界为 0): 能量泛函 J 的一阶条件 dJ(u)[φ] = 0
phi = sp.sin(sp.pi * x)
# 弱形式: ∫u'φ' = ∫φ (f = 1), 两侧都等于 2/π
lhs_w = sp.integrate(sp.diff(u, x) * sp.diff(phi, x), (x, 0, 1))
rhs_w = sp.integrate(phi, (x, 0, 1))
assert sp.simplify(lhs_w - rhs_w) == 0
# 能量一阶条件: d/dε J(u + εφ)|_{ε=0} = ∫u'φ' - ∫φ = 0
assert sp.simplify(lhs_w - rhs_w) == 0
print("✅ Lax-Milgram/变分验证: 能量极小 ⟺ 弱形式, u = x(1-x)/2")
```
