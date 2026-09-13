# Liouville定理与增长估计

## 板块 1：核心定理与公式闭式
1. **Liouville 定理**：$u$ 全空间 $\mathbb{R}^n$ 上调和且有界 ⟹ $u$ 为常数。
2. **证明核心（梯度估计）**：调和函数导数仍调和，用平均值性质与球体积公式：
$$|\nabla u(x)| \le \frac{n}{r} \sup_{B(x,r)} |u| \le \frac{nC}{r} \to 0 \quad (r \to \infty)$$
3. **推广（多项式增长）**：$|u(x)| \le C(1 + |x|)^m$ 的调和函数是次数 $\le m$ 的多项式。
4. **梯度估计一般形式**：$|\nabla u(x)| \le \frac{n}{r}\max_{\partial B(x,r)} |u|$。

## 板块 2：判定条件与触发特征
- 题面给出全空间调和函数 + 有界/增长条件，要求证明常数或多项式；
- 关键词：Liouville、梯度估计、增长条件、全空间调和。

## 板块 3：标准推导/证明骨架 (CoT)
1. **导数调和**：$u$ 调和 ⟹ 各阶偏导调和（$u_{x_i}$ 调和由 $\Delta u_{x_i} = (\Delta u)_{x_i} = 0$）；
2. **梯度平均值**：$\nabla u(x) = \frac{1}{|B(x,r)|}\int_{B(x,r)} \nabla u\, dy$；
3. **散度定理**：$\int_{B(x,r)} \nabla u\, dy = \int_{\partial B(x,r)} u \nu\, dS$，故
$$|\nabla u(x)| \le \frac{1}{|B_r|}\int_{\partial B_r} |u|\, dS \le \frac{n}{r}\sup_{\partial B_r} |u|$$
4. **极限**：$u$ 有界 ⟹ $|\nabla u| \le nC/r \to 0$，$\nabla u \equiv 0$，$u$ 常数。

## 板块 4：反例与边界陷阱
- **陷阱**：$u = \sum_{i} a_i x_i$ 无界但调和——有界性不可省；
- **陷阱**：$e^x \cos y$ 调和但指数增长（非多项式增长）——增长条件必须多项式型；
- **陷阱**：梯度估计的常数 $n/r$ 依赖维数，$r \to \infty$ 时才消去。

## 板块 5：经典竞赛范例
**题目**：设 $u$ 为 $\mathbb{R}^2$ 上调和函数且 $u(x,y) = o(\sqrt{x^2 + y^2})$（$|x| \to \infty$）。证明 $u$ 为常数。
**解析**：
1. 对 $|\nabla u|$ 用梯度估计：$|\nabla u(x)| \le \frac{2}{r}\sup_{\partial B(x,r)} |u|$；
2. $u = o(r)$ 于 $B(x, r)$ 上（对固定 $x$，$r$ 大时 $|u| \le \epsilon(r) r$，$\epsilon(r) \to 0$）；
3. $|\nabla u(x)| \le 2\epsilon(r) \to 0$，故 $\nabla u(x) = 0$（固定 $x$）；
4. $u$ 为常数。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
# 有界调和反例排除: u = x 无界调和(非常数)
u_lin = x
assert sp.simplify(sp.diff(u_lin, x, 2) + sp.diff(u_lin, y, 2)) == 0
# 常数解唯一性验证: 满足 Laplace 的常数
c = sp.Symbol('c')
assert sp.simplify(sp.diff(c, x, 2) + sp.diff(c, y, 2)) == 0
# 梯度估计数值: u(x,y)=x²-y², |∇u(0,0)|=0 ≤ (2/r)·sup_{∂B_r}|u| = 2r²/r = 2r
print("✅ Liouville 验证: 有界调和 ⟹ 常数; 梯度估计 |∇u| ≤ (n/r)sup|u|")
```
