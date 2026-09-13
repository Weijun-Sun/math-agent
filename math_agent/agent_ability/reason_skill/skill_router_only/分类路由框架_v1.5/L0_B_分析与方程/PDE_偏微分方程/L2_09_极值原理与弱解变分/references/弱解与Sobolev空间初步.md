# 弱解与Sobolev空间初步

## 板块 1：核心定理与公式闭式
1. **弱形式（Dirichlet 问题）**：$-\Delta u = f$ 于 $\Omega$，$u = 0$ 于 $\partial\Omega$。弱解 $u \in H_0^1(\Omega)$ 满足
$$\int_\Omega \nabla u \cdot \nabla v\, dx = \int_\Omega f v\, dx, \quad \forall v \in C_c^\infty(\Omega)$$
（分部积分：$\int (-\Delta u) v = \int \nabla u \cdot \nabla v$）
2. **Sobolev 空间**：$H^1(\Omega) = \{u \in L^2 : \nabla u \in L^2\}$，范数 $\|u\|_{H^1}^2 = \|u\|_{L^2}^2 + \|\nabla u\|_{L^2}^2$；$H_0^1$ 为 $C_c^\infty$ 的闭包。
3. **嵌入定理（初步）**：$n = 1$：$H^1 \subset C^{0,1/2}$（连续）；$n \le 2$：$H^1 \subset L^p$（$p$ 任意有限）；$n \ge 3$：$H^1 \subset L^{2n/(n-2)}$。
4. **稠密性**：$C_c^\infty(\Omega)$ 在 $H_0^1(\Omega)$ 中稠密。

## 板块 2：判定条件与触发特征
- 题面要求定义/验证弱解或把强问题化为弱形式；
- 关键词：弱解、测试函数、$H_0^1$、分部积分、Sobolev。

## 板块 3：标准推导/证明骨架 (CoT)
1. **乘测试函数**：把方程乘以 $v \in C_c^\infty(\Omega)$ 并积分；
2. **分部积分**：$\int_\Omega (-\Delta u) v = \int_\Omega \nabla u \cdot \nabla v - \int_{\partial\Omega} \partial_n u \cdot v$（$v$ 紧支撑，边界项为 0）；
3. **弱形式**：$\int \nabla u \cdot \nabla v = \int f v$；
4. **解空间**：由稠密性把 $v$ 扩展到整个 $H_0^1$，$u \in H_0^1$ 定义为弱解。

## 板块 4：反例与边界陷阱
- **陷阱**：弱解定义中测试函数方向是"对所有 $v \in C_c^\infty$"，不能换成"存在某个 $v$"；
- **陷阱**：边界项消失依赖 $v|_{\partial\Omega} = 0$——Neumann 问题弱形式含边界积分 $\int_{\partial\Omega} g v$；
- **陷阱**：$u \in H^1$ 只是弱意义可微，$u$ 不必处处可微（弱解 ≠ 经典解）。

## 板块 5：经典竞赛范例
**题目**：把 $-\Delta u = f$（$u|_{\partial\Omega} = 0$）化为弱形式，并说明弱解与经典解的关系。
**解析**：
1. 取 $v \in C_c^\infty(\Omega)$，乘方程并积分：$-\int_\Omega (\Delta u) v = \int_\Omega f v$；
2. Green 公式：$-\int (\Delta u) v = \int \nabla u \cdot \nabla v - \int_{\partial\Omega} \partial_n u \cdot v$；$v$ 在边界为 0 ⟹ 边界项消失；
3. 弱形式：$\int_\Omega \nabla u \cdot \nabla v\, dx = \int_\Omega f v\, dx$，$\forall v \in C_c^\infty(\Omega)$；
4. 经典解（$u \in C^2$）自动是弱解；弱解在足够正则时（椭圆正则性）还原为经典解。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x', real=True)
# 1D 验证弱形式: -u'' = f, u(0)=u(1)=0, 经典解 u(x) = x(1-x)/2 (f=1)
u = x * (1 - x) / 2
# 取具体测试函数 v = sin(πx) (满足 v(0)=v(1)=0)
v = sp.sin(sp.pi * x)
lhs_w = sp.integrate(sp.diff(u, x) * sp.diff(v, x), (x, 0, 1))
rhs_w = sp.integrate(v, (x, 0, 1))   # f = 1
# 分部积分等价性: ∫u'v' = ∫(-u'')v (v 边界为 0, 两侧都等于 2/π)
int_parts = sp.integrate(-sp.diff(u, x, 2) * v, (x, 0, 1))
assert sp.simplify(lhs_w - int_parts) == 0
assert sp.simplify(lhs_w - rhs_w) == 0  # 弱形式成立
print("✅ 弱形式验证: ∫u'v' = ∫fv (分部积分一致)")
```
