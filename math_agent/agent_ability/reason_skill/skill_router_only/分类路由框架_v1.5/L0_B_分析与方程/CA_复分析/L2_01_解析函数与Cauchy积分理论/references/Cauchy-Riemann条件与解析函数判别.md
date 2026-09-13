# Cauchy-Riemann条件与解析函数判别

## 板块 1：核心定理与公式闭式
1. **Cauchy-Riemann 方程 (CR 条件)**：设 $f = u + iv$ 在区域 $D$ 上实可微，则 $f$ 全纯当且仅当
   $$u_x = v_y, \qquad u_y = -v_x$$
   等价地（Wirtinger 导数）：$\partial_{\bar z} f = \frac{1}{2}(f_x + i f_y) = 0$。
2. **充分性判据**：若 $u, v$ 在 $D$ 上有连续一阶偏导且满足 CR 条件，则 $f$ 在 $D$ 上全纯，且
   $$f'(z) = u_x + i\,v_x = v_y - i\,u_y$$
3. **极坐标 CR 方程**：$u_r = \frac{1}{r}v_\theta, \qquad v_r = -\frac{1}{r}u_\theta$，$f'(z) = e^{-i\theta}(u_r + i v_r)$。
4. **可微性要求**：CR 是 $f$ 全纯的必要条件；要保证全纯还需 $f$（或 $u,v$）实可微——足够条件是偏导连续。

## 板块 2：判定条件与触发特征
- 判别形如 $f(z) = u(x,y) + i v(x,y)$ 的函数在哪些点/区域全纯；
- 求使函数全纯的参数取值（含待定常数）；
- 已知 $u$ 求调和共轭 $v$ 使 $f = u + iv$ 全纯；
- 由 $f(\bar z)$、$|f|$、$\bar f$ 等条件判定 $f$ 全纯与否。

## 板块 3：标准推导/证明骨架 (CoT)
1. **分离实虚部**：把 $f(z)$ 写成 $u(x,y) + i\,v(x,y)$，用 $z = x + iy$、$\bar z = x - iy$ 换元；
2. **逐项求偏导**：计算 $u_x, u_y, v_x, v_y$（或直接用 $f_x, f_y$）；
3. **核对 CR 方程**：验证 $u_x = v_y$ 且 $u_y = -v_x$ 在指定点/区域成立；
4. **检查可微性**：确认 $u,v$ 的偏导连续（或 $f$ 实可微），使 CR 成为充分条件；
5. **回代结论**：全纯时写出 $f'(z) = u_x + i v_x$；不全纯时指出 CR 在哪一步被违反。

## 板块 4：反例与边界陷阱
- **CR 不是充分的（缺可微性）**：$f(z) = \frac{x^3 - y^3 + i(x^3 + y^3)}{x^2 + y^2}$（$z \ne 0$）在原点 CR 成立但 $f$ 在原点不可微——必须额外检查可微性；
- **调和共轭依赖区域**：$v$ 存在当且仅当 $u$ 调和，且 $v = \int(\cdots)$ 与路径无关依赖单连通性；
- **$f$ 与 $\bar f$ 同时全纯必为常数**：若 $f$ 与 $\bar f$ 均全纯，则 $f$ 为常数（由 $f_x, f_y$ 与 CR 联立）；
- **极坐标 CR 别忘 $r$ 因子**：$u_r = \frac{1}{r}v_\theta$ 中的 $\frac{1}{r}$ 易漏。

## 板块 5：经典竞赛范例
**题目**：设 $f(z) = u(x,y) + i\,v(x,y)$ 在区域 $D$ 上全纯，$u(x,y) = x^3 - 3xy^2$。求调和共轭 $v$ 及 $f'(z)$。
**解析**：
1. $u_x = 3x^2 - 3y^2$，$u_y = -6xy$；
2. 由 $u_x = v_y$ 得 $v_y = 3x^2 - 3y^2$，积分：$v = 3x^2 y - y^3 + \varphi(x)$；
3. 由 $u_y = -v_x$ 得 $-6xy = -(6xy + \varphi'(x))$，故 $\varphi'(x) = 0$，取 $\varphi = 0$；
4. $v(x,y) = 3x^2 y - y^3$，$f(z) = (x^3 - 3xy^2) + i(3x^2 y - y^3) = (x + iy)^3 = z^3$，$f'(z) = 3z^2$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, y = sp.symbols('x y', real=True)
# f = z^2 的实虚部：u = x^2 - y^2, v = 2xy
u = x**2 - y**2
v = 2*x*y
assert sp.simplify(sp.diff(u, x) - sp.diff(v, y)) == 0   # u_x = v_y
assert sp.simplify(sp.diff(u, y) + sp.diff(v, x)) == 0   # u_y = -v_x
# f'(z) = u_x + i v_x = 2x + 2iy = 2z
assert sp.simplify(sp.diff(u, x) + sp.I*sp.diff(v, x) - 2*(x + sp.I*y)) == 0
print("✅ CR 方程与 f'(z)=2z 验证成立")
```
