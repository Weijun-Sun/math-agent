# Floquet定理与周期系数系统

## 板块 1：核心定理与公式闭式
1. **周期系数系统与单值矩阵 (Monodromy Matrix)**：
   对周期系数系统 $x' = A(t)x$（$A(t+T) = A(t)$），基本解矩阵满足
   $$X(t + T) = X(t)M,\qquad M = X(T)X(0)^{-1}\ \text{(单值矩阵)}$$
   $M$ 描述一个周期内的状态演化（$x(T) = Mx(0)$）。$M$ 的特征值 $\rho_i$ 称为**特征乘子 (Floquet multipliers)**。
2. **Floquet 分解 (Floquet Theorem)**：
   存在 $T$-周期矩阵 $\Phi(t)$ 和常数矩阵 $R$ 使
   $$X(t) = \Phi(t)\,e^{tR},\qquad e^{TR} = M \;\Longleftrightarrow\; R = \tfrac{1}{T}\ln M$$
   $\Phi(t) = X(t)e^{-tR}$，且 $\Phi(t+T) = \Phi(t)$。$R$ 的特征值 $\lambda_i$ 称为**特征指数 (Floquet exponents)**，满足 $\rho_i = e^{\lambda_i T}$。
3. **稳定性判据**：
   - $|\rho_i| < 1 \iff \mathrm{Re}\,\lambda_i < 0 \iff$ 渐近稳定；
   - $|\rho_i| = 1$ 为临界（须另判）；$|\rho_i| > 1$ 为不稳定。
4. **证明链（前提→结论）**：基本解矩阵可逆（Liouville）$\Rightarrow$ $M$ 可逆 $\Rightarrow$ 矩阵对数存在（可逆复矩阵必有对数，Jordan 标准型构造）$\Rightarrow$ $R$ 良定义 $\Rightarrow$ $\Phi(t+T) = \Phi(t)$ 验证。

## 板块 2：判定条件与触发特征
- 周期系数线性系统 $x' = A(t)x$，$A(t+T) = A(t)$；
- 题面要求证明 Floquet 分解 $X(t) = \Phi(t)e^{tR}$；
- 用单值矩阵 $M$ 的特征值（特征乘子）判定稳定性；
- 常数矩阵 $A$ 可视为任意周期（$T$ 任意）的特殊情形，$M = e^{AT}$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **定义单值矩阵**：$M = X(T)X(0)^{-1}$；先用 Liouville 公式证 $\det X(t) \ne 0$ 从而 $X(0)$、$M$ 可逆；
2. **定义 $R$**：可逆矩阵 $M$ 存在矩阵对数（Jordan 标准型保证），取 $R = \frac{1}{T}\ln M$ 使 $e^{TR} = M$（**先证前提再写公式**）；
3. **构造周期矩阵**：$\Phi(t) = X(t)e^{-tR}$，验证
   $$\Phi(t+T) = X(t+T)e^{-(t+T)R} = X(t)Me^{-tR}e^{-TR} = X(t)e^{-tR} = \Phi(t)$$
4. **稳定性判据**：$X(t+T) = X(t)M$，解在一个周期后乘 $M$；由 $\rho_i$ 的模长给稳定/渐近稳定结论。

## 板块 4：反例与边界陷阱
- **未证矩阵对数存在**：写 $R = \frac{1}{T}\ln M$ 前必须先证 $M$ 可逆（Liouville：$\det X(t) \ne 0$）且可逆矩阵有对数；跳过前提是常见评审拒绝点；
- **$\Phi$ 指数符号**：$\Phi(t) = X(t)e^{-tR}$（指数为 $-tR$，不是 $+tR$）；
- **$e^{-(t+T)R} = e^{-tR}e^{-TR}$ 的交换性**：同一矩阵的幂可交换，$\Phi(t+T)$ 展开时这一步要说明；
- **稳定性判据混淆**：$|\rho_i| < 1$ 对应**渐近稳定**（$\mathrm{Re}\,\lambda_i < 0$），$|\rho_i| = 1$ 是临界需单独处理；不要把 Floquet 判据与 Lyapunov 判据混用；
- **标量 sanity check**：小规模例子（如 $x' = (1+\sin t)x$）用于验证某步结论，应并入主流程而非独立成子问题。

## 板块 5：经典竞赛范例
**题目**：证明周期系统 $x' = A(t)x$（$A(t+T) = A(t)$）的基本解矩阵可分解为 $X(t) = \Phi(t)e^{tR}$（$\Phi$ 为 $T$-周期）。
**解析**：
1. 定义 $M = X(T)X(0)^{-1}$；由 Liouville 公式 $\det X(t) \ne 0$，故 $X(0)$、$M$ 可逆；
2. 可逆复矩阵存在矩阵对数，取 $R$ 使 $e^{TR} = M$；
3. 定义 $\Phi(t) = X(t)e^{-tR}$，验证
   $\Phi(t+T) = X(t+T)e^{-(t+T)R} = X(t)Me^{-tR}e^{-TR} = X(t)e^{-tR} = \Phi(t)$；
4. 稳定性：$M$ 特征值 $\rho_i$，$|\rho_i| < 1$ 则解沿周期收缩，渐近稳定；$\rho_i = e^{\lambda_i T}$ 对应 $\mathrm{Re}\,\lambda_i < 0$。

**题目**：对标量方程 $x' = (1 + \sin t)x$（$T = 2\pi$）验证 Floquet 分解。
**解析**：
1. $X(t) = e^{t + 1 - \cos t}$，$X(0) = 1$；
2. $M = X(2\pi) = e^{2\pi}$，取 $R = 1$（$e^{2\pi R} = e^{2\pi}$）；
3. $\Phi(t) = X(t)e^{-t} = e^{1 - \cos t}$，且 $\Phi(t + 2\pi) = e^{1 - \cos t} = \Phi(t)$ ✓。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
t = sp.symbols('t', positive=True)

# 标量例: x'=(1+sin t)x, T=2pi
# X(t)=exp(t+1-cos t), M=X(2pi)=e^{2pi}, R=1, Phi(t)=e^{1-cos t} 周期
X0 = sp.exp(t + 1 - sp.cos(t))
M = sp.simplify(X0.subs(t, 2*sp.pi) / X0.subs(t, 0))
assert sp.simplify(M - sp.exp(2*sp.pi)) == 0
R = 1
Phi_t = sp.simplify(X0 * sp.exp(-R*t))
assert sp.simplify(Phi_t - sp.exp(1 - sp.cos(t))) == 0
assert sp.simplify(Phi_t.subs(t, 0) - Phi_t.subs(t, 2*sp.pi)) == 0   # T-周期
print("OK Floquet 标量例: M=e^{2pi}, R=1, Phi(t) 周期")

# 常系数周期特例: A=[[0,1],[-1,0]], 任意 T, M=X(T)X(0)^{-1}
A = sp.Matrix([[0, 1], [-1, 0]])
X = sp.exp(A*t)
M2 = sp.simplify(X.subs(t, 2*sp.pi) * X.subs(t, 0).inv())
assert sp.simplify(M2 - sp.eye(2)) == sp.zeros(2)
print("OK 常系数周期系统: X(t+T)=X(t)M, M 特征值模长=1 (临界)")
```
