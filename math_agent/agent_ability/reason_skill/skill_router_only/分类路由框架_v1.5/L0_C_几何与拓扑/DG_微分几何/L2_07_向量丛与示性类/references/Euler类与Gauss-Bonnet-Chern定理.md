# Euler类与Gauss-Bonnet-Chern定理

## 板块 1：核心定理与公式闭式
1. **Euler 类**：对秩 $2k$ 的定向实向量丛 $E\to M$（带欧氏度量与保度量联络），Euler 类 $e(E)\in H^{2k}(M)$ 由曲率形式的 Pfaffian 给出：
   $$e(E)=\left[\operatorname{Pf}\left(\frac{\Omega}{2\pi}\right)\right]$$
2. **Pfaffian**：对 $2k\times2k$ 反称矩阵 $\Omega$，$\operatorname{Pf}(\Omega)^2=\det\Omega$。
3. **Gauss–Bonnet–Chern 定理**：设 $M$ 为紧致定向 $n=2k$ 维黎曼流形，则
   $$\chi(M)=\int_M \operatorname{Pf}\left(\frac{\Omega}{2\pi}\right)$$
4. **二维情形**：$n=2$ 时 $\operatorname{Pf}(\Omega/2\pi)=K\,dA/(2\pi)$，退化为经典 Gauss-Bonnet $\int_M K\,dA=2\pi\chi(M)$。

## 板块 2：判定条件与触发特征
- 题面要求计算 Euler 类、Pfaffian，或验证 Gauss-Bonnet-Chern 定理（高维 Gauss-Bonnet）；
- 出现"Euler 类、Pfaffian、Gauss-Bonnet-Chern、$\chi(M)=\int\operatorname{Pf}(\Omega/2\pi)$"等关键词；
- 涉及定向实向量丛、紧致定向流形的 Euler 示性数。

## 板块 3：标准推导/证明骨架 (CoT)
1. **选度量与联络**：取定向、欧氏度量与保度量联络；
2. **算曲率形式**：$\Omega$；
3. **取 Pfaffian**：$\operatorname{Pf}(\Omega/2\pi)$；
4. **积分**：$\chi(M)=\int_M\operatorname{Pf}(\Omega/2\pi)$，并验证与联络无关。

## 板块 4：反例与边界陷阱
- **定向要求**：Euler 类只对定向实向量丛定义，无定向时无良定义的 Pfaffian；
- **Pfaffian 符号**：$\operatorname{Pf}$ 依赖定向，反转定向 $e(E)\to -e(E)$；
- **二维退化**：$n=2$ 时就是经典 Gauss-Bonnet，勿混淆 $K\,dA$ 与 $\Omega$ 的归一化因子 $2\pi$。

## 板块 5：经典竞赛范例
**题目**：用 Gauss-Bonnet-Chern 定理计算二维球面 $S^2$ 的 Euler 示性数。
**解析**：
1. $S^2$ 上 $n=2$，$\operatorname{Pf}(\Omega/2\pi)=\frac{K\,dA}{2\pi}$；
2. 球面 $K=1/R^2$，$A=4\pi R^2$；
3. $\chi(S^2)=\int_{S^2}\frac{K\,dA}{2\pi}=\frac{1}{2\pi}\cdot\frac{1}{R^2}\cdot 4\pi R^2=2$；
4. 与拓扑结果 $\chi(S^2)=2$ 一致。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
R = sp.symbols('R', positive=True)
K = 1/R**2
A = 4*sp.pi*R**2
# Gauss-Bonnet-Chern: χ(M) = ∫_M Pf(Ω/2π) = ∫_M K dA/(2π)
chi = sp.simplify(K*A/(2*sp.pi))
assert sp.simplify(chi - 2) == 0
print("✅ 球面 χ(S^2) = ∫ K dA/(2π) = 2，Gauss-Bonnet-Chern 定理断言成立")
```
