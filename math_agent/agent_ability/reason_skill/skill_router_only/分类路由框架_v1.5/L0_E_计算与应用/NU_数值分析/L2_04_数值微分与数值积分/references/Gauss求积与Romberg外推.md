# Gauss求积与Romberg外推

## 板块 1：核心定理与公式闭式
1. **Gauss-Legendre 求积**：$n$ 点 Gauss 求积 $\int_{-1}^1 f(x)dx \approx \sum_{i=1}^n w_i f(x_i)$，其中 $x_i$ 为 Legendre 多项式 $P_n(x)$ 的零点，权
   $$w_i = \frac{2}{(1-x_i^2)[P_n'(x_i)]^2}$$
   代数精度 $2n-1$（$n$ 个点精确积分 $2n-1$ 次多项式）。
2. **常用两点 Gauss-Legendre**：$x_{1,2} = \pm\frac{1}{\sqrt{3}}$，$w_1=w_2=1$。
3. **一般区间变换**：$\int_a^b f(x)dx = \frac{b-a}{2}\int_{-1}^1 f\left(\frac{a+b}{2}+\frac{b-a}{2}t\right)dt$。
4. **Richardson 外推与 Romberg**：梯形公式误差 $T(h) = I + c_1h^2 + c_2h^4 + \cdots$（Euler-Maclaurin），Romberg 表（$h_m=\frac{b-a}{2^m}$）：
   $$R(m,0) = T(h_m),\qquad R(m,k) = \frac{4^k R(m,k-1) - R(m-1,k-1)}{4^k - 1}$$
   $R(m,m)$ 具有 $2m$ 阶精度。

## 板块 2：判定条件与触发特征
- 题面要求用 Gauss-Legendre 求积计算积分或求节点与权；
- 要求构造 Romberg 表或做 Richardson 外推；
- 比较 Gauss 求积与 Newton-Cotes 的代数精度。

## 板块 3：标准推导/证明骨架 (CoT)
1. **Gauss 节点**：要求 $n$ 点公式对 $\le 2n-1$ 次多项式精确，等价于节点为 $P_n$ 的零点（正交多项式零点性质）；
2. **权**：代入前 $n$ 个基多项式（$1,x,\dots,x^{n-1}$）解线性方程组得 $w_i$；
3. **代数精度 $2n-1$**：$\le n-1$ 次由节点插值精确；$n\le\deg\le2n-1$ 次用 $P_n$ 正交性证明；
4. **Romberg**：由 Euler-Maclaurin 公式 $T(h)=I+c_1h^2+c_2h^4+\cdots$，用 Richardson 消去 $h^2$ 项。

## 板块 4：反例与边界陷阱
- **Gauss 节点不在区间端点**：与 Newton-Cotes 不同，Gauss 求积不直接用端点值，不能复用已算的端点函数值；
- **区间必须变换**：Gauss-Legendre 节点权定义在 $[-1,1]$，直接用于 $[a,b]$ 会出错，须先线性变换；
- **Romberg 只适用于梯形序列**：被积函数端点非光滑（$f^{(2k)}$ 不存在）时 Euler-Maclaurin 展开失效，外推不加速。

## 板块 5：经典竞赛范例
**题目**：用两点 Gauss-Legendre 求积计算 $\int_{-1}^1 x^2 dx$ 并说明为何精确。
**解析**：
1. 节点 $x_{1,2}=\pm\frac{1}{\sqrt3}$，权 $w=1$；
2. $\int_{-1}^1 x^2 dx \approx 1\cdot(\frac{1}{\sqrt3})^2 + 1\cdot(-\frac{1}{\sqrt3})^2 = \frac13+\frac13 = \frac23$；
3. 两点 Gauss 公式代数精度 $2n-1=3$，$x^2$ 为 2 次多项式，故精确等于真值 $\int_{-1}^1 x^2 dx = \frac23$。

## 板块 6：numpy 验证断言代码
```python
import numpy as np
# 两点 Gauss-Legendre
x = np.array([-1/np.sqrt(3), 1/np.sqrt(3)])
w = np.array([1.0, 1.0])
val = np.sum(w * x**2)
assert abs(val - 2/3) < 1e-15
# Romberg 外推示例: 积分 x^4 在 [0,1]
f = lambda t: t**4
R = [[0.0]*3 for _ in range(3)]
for m in range(3):
    n = 2**m; h = 1.0/n
    xs = np.linspace(0,1,n+1)
    R[m][0] = h*(0.5*f(xs[0]) + np.sum(f(xs[1:-1])) + 0.5*f(xs[-1]))
for k in range(1,3):
    for m in range(k,3):
        R[m][k] = (4**k*R[m][k-1] - R[m-1][k-1])/(4**k - 1)
assert abs(R[2][2] - 0.2) < 1e-12
print("✅ Gauss 求积与 Romberg 外推断言成立: R(2,2)=%.12f" % R[2][2])
```
