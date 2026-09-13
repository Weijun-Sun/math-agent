# Runge-Kutta方法与稳定性

## 板块 1：核心定理与公式闭式
1. **改进 Euler（二阶 RK）**：
   $$k_1 = f(t_n,y_n),\quad k_2 = f(t_{n+1}, y_n + h k_1),\quad y_{n+1} = y_n + \frac{h}{2}(k_1 + k_2)$$
2. **经典四阶 RK（RK4）**：
   $$k_1 = f(t_n,y_n),\quad k_2 = f(t_n+\tfrac{h}{2}, y_n+\tfrac{h}{2}k_1),\quad k_3 = f(t_n+\tfrac{h}{2}, y_n+\tfrac{h}{2}k_2),\quad k_4 = f(t_{n+1}, y_n+h k_3)$$
   $$y_{n+1} = y_n + \frac{h}{6}(k_1 + 2k_2 + 2k_3 + k_4)$$
   局部截断误差 $O(h^5)$，全局 $O(h^4)$（四阶方法）。
3. **s 级 RK 阶条件**：二阶要求 $\sum b_i=1,\ \sum b_i c_i=\frac12$；更高阶需更多 Butcher 阶条件。
4. **绝对稳定域**：对测试方程 $y'=\lambda y$，RK4 稳定函数 $R(z)=1+z+\frac{z^2}{2}+\frac{z^3}{6}+\frac{z^4}{24}$（$z=h\lambda$），绝对稳定域 $\{z:|R(z)|\le1\}$；显式 RK 稳定域有限，隐式方法可含整个左半平面（A-稳定）。

## 板块 2：判定条件与触发特征
- 题面要求推导二阶/四阶 RK 格式；
- 要求分析某方法的阶与绝对稳定域；
- 对刚性或振动问题选择合适方法。

## 板块 3：标准推导/证明骨架 (CoT)
1. **Taylor 展开匹配**：将数值解 $y_{n+1}$ 与真解 Taylor 展式 $y(t_{n+1})=y+hy'+\frac{h^2}{2}y''+\cdots$ 匹配到 $h^4$ 阶，得 RK4 系数；
2. **阶条件**：用 Butcher 表 $b_i,a_{ij},c_i$ 对初等微分（树）列阶条件方程；
3. **稳定性**：代入 $y'=\lambda y$ 得 $y_{n+1}=R(z)y_n$，绝对稳定域为 $|R(z)|\le1$；
4. **比较**：Euler $R(z)=1+z$，改进 Euler $R(z)=1+z+\frac{z^2}{2}$，RK4 为四次截断。

## 板块 4：反例与边界陷阱
- **显式方法对刚性方程步长受限**：$\lambda$ 很负时 $h$ 需满足 $z\in$ 稳定域，否则步长被迫极小、效率极低，应改用隐式方法；
- **阶的验证看全局误差**：局部截断误差 $O(h^5)$ 不等于全局 $O(h^4)$；
- **RK4 系数并非唯一**：不同 Butcher 表可给出同阶但不同稳定域的方法。

## 板块 5：经典竞赛范例
**题目**：用改进 Euler 与 RK4 解 $y'=y$，$y(0)=1$，$h=0.1$，求 $y(0.1)$ 并比较误差。
**解析**：
1. 真值 $y(0.1)=e^{0.1}\approx1.1051709$；
2. 改进 Euler：$k_1=1$，$k_2=1.1$，$y_1=1+\frac{0.1}{2}(1+1.1)=1.105$；
3. RK4：$k_1=1, k_2=1.05, k_3=1.0525, k_4=1.10525$，$y_1=1+\frac{0.1}{6}(1+2.1+2.105+1.10525)=1.1051708$；
4. RK4 误差 $\approx1.3\times10^{-8}$，远小于改进 Euler 误差 $\approx1.7\times10^{-4}$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
h = 0.1
y0 = 1.0
# 改进 Euler
k1 = y0; k2 = y0 + h*k1
y_heun = y0 + h/2*(k1+k2)
# RK4
k1 = y0; k2 = y0 + h/2*k1; k3 = y0 + h/2*k2; k4 = y0 + h*k3
y_rk4 = y0 + h/6*(k1 + 2*k2 + 2*k3 + k4)
exact = np.exp(0.1)
assert abs(y_heun - 1.105) < 1e-12
assert abs(y_rk4 - exact) < 1e-7
assert abs(y_heun - exact) > abs(y_rk4 - exact)
print("✅ RK 方法断言成立: 改进Euler=%.7f, RK4=%.7f, 真值=%.7f" % (y_heun, y_rk4, exact))
```
