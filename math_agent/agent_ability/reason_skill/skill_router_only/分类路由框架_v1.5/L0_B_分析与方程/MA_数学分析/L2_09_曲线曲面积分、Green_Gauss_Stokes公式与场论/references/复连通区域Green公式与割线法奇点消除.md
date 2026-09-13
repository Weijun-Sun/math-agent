# 复连通区域Green公式与割线法奇点消除

## 板块 1：核心定理与公式闭式
1. **复连通域 Green 公式**：设区域 $D$ 由外边界 $L_0$（逆时针）和内边界 $L_1, \dots, L_m$（顺时针）围成，$P, Q \in C^1(\overline{D})$，则
$$\oint_{L_0} P dx + Q dy + \sum_{k=1}^m \oint_{L_k^-} P dx + Q dy = \iint_D \left( \frac{\partial Q}{\partial x} - \frac{\partial P}{\partial y} \right) dx dy$$
2. **经典奇异场特征（无旋但不可积）**：
   对于场 $\mathbf{F} = \left( \frac{-y}{x^2+y^2}, \frac{x}{x^2+y^2} \right)$，在全平面除原点外恒有 $\frac{\partial Q}{\partial x} = \frac{\partial P}{\partial y}$。
   - 若封闭曲线 $L$ **不包围原点**：$\oint_L P dx + Q dy = 0$；
   - 若封闭曲线 $L$ **包围原点且绕原点逆时针 1 圈**：$\oint_L P dx + Q dy = 2\pi$。

## 板块 2：判定条件与触发特征
- 题面出现形如 $\oint_L \frac{x dy - y dx}{x^2 + 4y^2}$，而曲线 $L$ 为包围原点的椭圆或任意闭曲线。

## 板块 3：标准推导/证明骨架 (CoT)
1. **识别奇点**：分母在 $(0,0)$ 为零，$P, Q$ 在原点不定义——Green 公式不可直接用于含原点的区域；
2. **挖洞/割线**：在原点周围取小圆 $C_\epsilon$（反向），环带 $D_\epsilon$ 上 $P, Q \in C^1$；
3. **复连通 Green**：$\oint_L + \oint_{C_\epsilon^-} = \iint_{D_\epsilon}(Q_x - P_y)$；
4. **算周期**：若 $Q_x = P_y$，则 $\oint_L = -\oint_{C_\epsilon^-} = \oint_{C_\epsilon}$（同向）——把小圆上的积分算出来即得周期（绕奇点圈数 × 周期）。

## 板块 4：反例与边界陷阱
- **陷阱**：周期依赖路径绕奇点的**圈数**（同伦类），绕两圈得 $4\pi$ 而非 $2\pi$；
- **陷阱**：$\frac{xdy - ydx}{x^2+y^2}$ 的周期是 $2\pi$，但 $\frac{xdy - ydx}{x^2 + 4y^2}$ 的周期是 $\pi$（椭圆小圆 $x = \epsilon\cos t, y = \frac{\epsilon}{2}\sin t$ 代入分母 $= \epsilon^2$）——系数随分母二次型定；
- **陷阱**：$Q_x = P_y$ 在环带成立但全平面挖点后**不单连通**——不能断言"任意闭曲线积分为 0"。

## 板块 5：经典竞赛范例
**题目**：计算 $\oint_L \frac{x dy - y dx}{x^2 + 4y^2}$，$L$ 为椭圆 $\frac{x^2}{4} + y^2 = 1$ 逆时针一周。
**解析**：
1. 验证无旋：$P = \frac{-y}{x^2+4y^2}$，$Q = \frac{x}{x^2+4y^2}$，$Q_x = P_y$（直接计算相等）；
2. 用椭圆小圈 $C_\epsilon: x = \epsilon\cos t, y = \frac{\epsilon}{2}\sin t$（逆时针）替换 $L$（同伦等价，积分不变）：
   - $x^2 + 4y^2 = \epsilon^2$，$dx = -\epsilon\sin t\, dt$，$dy = \frac{\epsilon}{2}\cos t\, dt$；
3. $x dy - y dx = \epsilon\cos t \cdot \frac{\epsilon}{2}\cos t - \frac{\epsilon}{2}\sin t \cdot (-\epsilon\sin t) = \frac{\epsilon^2}{2}$；
4. $\oint_{C_\epsilon} \frac{xdy - ydx}{x^2+4y^2} = \int_0^{2\pi} \frac{\epsilon^2/2}{\epsilon^2}\, dt = \pi$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t, eps = sp.symbols('t eps', positive=True)
x = eps * sp.cos(t)
y = eps / 2 * sp.sin(t)
P = -y / (x**2 + 4 * y**2)
Q = x / (x**2 + 4 * y**2)
dx = sp.diff(x, t)
dy = sp.diff(y, t)
integrand = sp.simplify(P * dx + Q * dy)
assert sp.simplify(integrand - sp.Rational(1, 2)) == 0
I = sp.integrate(integrand, (t, 0, 2 * sp.pi))
assert sp.simplify(I - sp.pi) == 0
print("✅ 复连通 Green 验证: ∮(xdy-ydx)/(x²+4y²) = π (小圈替换)")
```

