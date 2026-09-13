# 特征线法求解一阶拟线性PDE与Cauchy问题

## 板块 1：核心定理与公式闭式
1. **一阶拟线性偏微分方程特征线定理**：
   考虑方程 $a(x, t, u) u_x + b(x, t, u) u_t = c(x, t, u)$。其特征方程组为：
   $$\frac{dx}{a(x, t, u)} = \frac{dt}{b(x, t, u)} = \frac{du}{c(x, t, u)}$$
   若沿特征线的两个初积分（第一积分）为 $\phi_1(x, t, u) = C_1, \phi_2(x, t, u) = C_2$，则通解为隐式函数关系 $\Phi(\phi_1, \phi_2) = 0$。
2. **Burgers 无粘方程隐式解**：
   $u_t + u u_x = 0, \; u(x, 0) = f(x)$ 的特征线为直线 $x = x_0 + f(x_0) t$，沿特征线 $u$ 为常数，隐式通解为：
   $$u(x, t) = f(x - u(x, t) t)$$
3. **激波形成破裂时间公式 (Wave Breaking Time)**：
   若存在 $x_0$ 使得 $f'(x_0) < 0$，则特征线必相交形成激波，最早激波产生时间为：
   $$t_b = \frac{1}{\max_{x_0} (-f'(x_0))} = -\frac{1}{\min_{x_0} f'(x_0)}$$
4. **Rankine-Hugoniot 激波跳跃速度公式**：
   激波间断面位置曲线 $x = s(t)$ 的传播速度为：
   $$\frac{ds}{dt} = \frac{[F(u)]}{[u]} = \frac{F(u_R) - F(u_L)}{u_R - u_L} = \frac{u_L + u_R}{2} \quad (\text{对 } F(u) = \frac{1}{2}u^2)$$

## 板块 2：判定条件与触发特征
- 题面要求求解拟线性一阶输运方程或交通流模型；
- 计算激波形成时间或构造弱解。

## 板块 3：标准推导/证明骨架 (CoT)
1. **写出特征对称方程组**：$\frac{dx}{a} = \frac{dt}{b} = \frac{du}{c}$；
2. **解出特征线族**：积分得到特征常数 $x_0 = x - u t$；
3. **代入初始条件确定函数形式**：$u(x, t) = f(x - u t)$；
4. **求偏导判断激波**：$u_x = \frac{f'}{1 + t f'}$，分母为 0 处产生奇点。

## 板块 4：反例与边界陷阱
- **Lax 熵条件违背**：多值解出现后不是任意间断都物理允许，激波必须满足 Lax 熵条件 $f'(u_L) > s > f'(u_R)$。

## 板块 5：经典竞赛范例
**题目**：解初值问题 $u_t + u u_x = 0, \; u(x, 0) = -x$。求解及其爆破时间。
**解析**：
1. 特征线为 $\frac{dx}{dt} = u, \frac{du}{dt} = 0 \implies u(x, t) = u(x_0, 0) = -x_0$；
2. $x = x_0 + u t = -u + u t = u(t - 1) \implies u(x, t) = \frac{x}{t - 1}$；
3. 当 $t \to 1^-$ 时，$u_x = \frac{1}{t - 1} \to -\infty$，故爆破时间 $t_b = 1$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, t = sp.symbols('x t')
# 验证 u = x/(t-1) 满足 u_t + u*u_x = 0
u = x / (t - 1)
assert sp.simplify(u.diff(t) + u * u.diff(x)) == 0
print("✅ Burgers 方程特征线解验证成功:", u)
```
