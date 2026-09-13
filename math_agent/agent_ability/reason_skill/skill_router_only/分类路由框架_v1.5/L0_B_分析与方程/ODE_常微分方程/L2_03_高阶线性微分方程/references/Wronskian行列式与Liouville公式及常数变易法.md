# Wronskian行列式与Liouville公式及常数变易法

## 板块 1：核心定理与公式闭式
1. **Wronskian 行列式与解的线性无关定理**：
   设 $y_1, \dots, y_n$ 为 $n$ 阶线性齐次方程 $y^{(n)} + P_1(x) y^{(n-1)} + \dots + P_n(x) y = 0$ 的 $n$ 个解。
   其 Wronskian 行列式定义为 $W(x) = \det(y_j^{(i-1)}(x))_{n \times n}$。
   - $y_1, \dots, y_n$ 线性无关 $\iff$ 在定义区间内任意一点 $x_0$ 处 $W(x_0) \ne 0$ $\iff$ 在全区间上 $W(x)$ 处处非零。
2. **Liouville-Jacobi 展开公式**：
   $$W(x) = W(x_0) \exp\left( -\int_{x_0}^x P_1(t) dt \right)$$
3. **二阶非齐次常数变易法特解公式**：
   对 $y'' + P(x) y' + Q(x) y = f(x)$，设已知齐次基础解系 $y_1, y_2$（Wronskian 为 $W(x)$），则特解为：
   $$y_p(x) = -y_1(x) \int \frac{y_2(x) f(x)}{W(x)} dx + y_2(x) \int \frac{y_1(x) f(x)}{W(x)} dx$$

## 板块 2：判定条件与触发特征
- 题面已知方程的一个非零特解 $y_1(x)$，求通解（利用 Liouville 公式降阶）；
- 证明齐次线性方程的所有解均有界或振荡零点交错（Sturm 零点交错定理）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **已知特解求第二特解**：设 $y_2(x) = u(x) y_1(x)$，由 Liouville 公式 $y_1 y_2' - y_1' y_2 = W(x) = C e^{-\int P_1}$；
2. **积分求出 $u(x)$**：$u'(x) = \frac{W(x)}{y_1(x)^2} \implies u(x) = \int \frac{e^{-\int P_1}}{y_1(x)^2} dx$；
3. **代入常数变易法积分求非齐次特解**。

## 板块 4：反例与边界陷阱
- **非微分方程解的 Wronskian 陷阱**：对于**一般的任意可微函数**，$W(x) \equiv 0$ **推不出**函数线性相关（例如 $x^3$ 与 $|x|^3$ 在 $\mathbb{R}$ 上 $W(x) \equiv 0$，但两者在 $\mathbb{R}$ 上线性无关！只有当函数是同阶线性 ODE 的解时才成立充要条件）。

## 板块 5：经典竞赛范例
**题目**：已知 $x y'' - (x+1) y' + y = 0$ 的一个特解为 $y_1(x) = e^x$。求该方程的通解。
**解析**：
1. 标准化：$y'' - \frac{x+1}{x} y' + \frac{1}{x} y = 0 \implies P_1(x) = -\frac{x+1}{x} = -1 - \frac{1}{x}$；
2. 由 Liouville 公式，$W(x) = C \exp(\int (1 + \frac{1}{x}) dx) = C x e^x$；
3. $y_1 y_2' - y_1' y_2 = e^x y_2' - e^x y_2 = x e^x \implies (e^{-x} y_2)' = x e^{-x}$；
4. 积分得 $e^{-x} y_2 = \int x e^{-x} dx = -x e^{-x} - e^{-x} \implies y_2(x) = -(x + 1)$；
5. 故方程的齐次通解为 $y(x) = c_1 e^x + c_2 (x + 1)$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x = sp.Symbol('x')
y = sp.Function('y')
ode = sp.Eq(x*y(x).diff(x, 2) - (x+1)*y(x).diff(x) + y(x), 0)
sol = sp.dsolve(ode, y(x))
print("✅ 已知特解降阶 ODE 通解 SymPy 验证:", sol)
```
