# 不变测度与Koopman算子

## 板块 1：核心定理与公式闭式
1. **不变测度**：$(X,\mathcal B,T)$ 中，测度 $\mu$ 满足
   $$\mu(T^{-1}A)=\mu(A),\quad \forall A\in\mathcal B$$
   称 $T$ 保 $\mu$（$\mu$ 为不变测度）。
2. **Krylov–Bogolyubov 定理**：紧度量空间 $X$ 上的连续映射 $T$ 至少存在一个不变 Borel 概率测度。
3. **Koopman 算子**：对保测变换 $T$，定义
   $$(U_T f)(x) = f(Tx),\quad f\in L^2(X,\mu)$$
   $U_T$ 是等距算子：$\|U_T f\|_{L^2}=\|f\|_{L^2}$。
4. **遍历性判据（谱刻画）**：$T$ 遍历 $\iff$ $U_T f=f$ 的解只有常数函数 $\iff$ 不动点空间 $\ker(U_T-I)$ 是一维的。
5. **特征值**：若 $U_T f=\lambda f$（$f\neq 0$），则 $|\lambda|=1$，且遍历时特征值简单（一维），特征函数模长 a.e. 常数。

## 板块 2：判定条件与触发特征
- 求给定变换的不变测度（密度），Perron–Frobenius 转移算子；
- Koopman 算子谱、特征函数与遍历性判别；
- 圆周旋转、Gauss 变换、β 变换等。

## 板块 3：标准推导/证明骨架 (CoT)
1. **保测性**：验证 $\mu(T^{-1}[a,b))=\mu([a,b))$。
2. **不变密度**：用 Perron–Frobenius 算子
   $$(\mathcal P\rho)(x)=\sum_{y\in T^{-1}(x)}\frac{\rho(y)}{|T'(y)|}$$
   求不动点 $\mathcal P\rho=\rho$（解方程/猜解 + 验证）。
3. **Koopman 等距性**：$\int|f(Tx)|^2 d\mu = \int|f|^2 d\mu$（换元 $y=Tx$，用保测）。
4. **遍历性**：由 $U_T f=f$ 即 $f\circ T=f$，用 Fourier 展开或密度论证推出 $f$ 常数。

## 板块 4：反例与边界陷阱
- 不变测度**不唯一**：非遍历系统可有多族不变测度（如恒等映射）。
- Koopman 算子一般**非紧**：无理旋转的谱为 $\{e^{2\pi i n\alpha}\}_{n\in\mathbb Z}$ 离散，但其闭包为整个单位圆（连续谱成分）。
- 非遍历时特征值不必简单，特征函数空间可多维。
- Perron–Frobenius 算子需 $T$ 分段可微且分支有限，否则求和/求导无定义。

## 板块 5：经典竞赛范例
**题目**：验证 Gauss 变换 $T(x)=\frac1x-\lfloor\frac1x\rfloor$（$x\in(0,1]$）的不变概率测度密度为 $\rho(x)=\frac{1}{\log 2}\frac{1}{1+x}$。
**解析**：
1. $T(x)=\frac1x-n$，$x\in(\frac1{n+1},\frac1n]$，$n\ge 1$，$|T'(x)|=\frac1{x^2}$。
2. Perron–Frobenius 算子：
   $$\mathcal P\rho(x)=\sum_{n=1}^\infty \rho\!\left(\frac1{n+x}\right)\frac{1}{(n+x)^2}$$
3. 代入 $\rho(y)=\frac1{\log 2}\frac1{1+y}$：
   $$\mathcal P\rho(x)=\frac1{\log 2}\sum_{n=1}^\infty\frac1{(n+x)(n+x+1)}$$
4. 裂项 $\frac1{(n+x)(n+x+1)}=\frac1{n+x}-\frac1{n+x+1}$，望远镜求和 $=\frac1{1+x}$，故 $\mathcal P\rho=\frac1{\log 2}\frac1{1+x}=\rho$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
x, n = sp.symbols('x n')
# 裂项恒等式：1/((n+x)(n+x+1)) = 1/(n+x) - 1/(n+x+1)
lhs = 1/((n+x)*(n+x+1))
rhs = 1/(n+x) - 1/(n+x+1)
assert sp.simplify(lhs - rhs) == 0
# 数值验证 Perron-Frobenius 不动点：ρ(x)=1/(log2)·1/(1+x)
val = 0.3
rho = 1/sp.log(2) * 1/(1+val)
P_rho = (1/sp.log(2)) * sum(1/((k+val)*(k+val+1)) for k in range(1, 200))
assert abs(rho - P_rho) < 1e-6
print("✅ Gauss 变换不变测度密度 ρ=1/(log2(1+x)) 验证成立")
```
