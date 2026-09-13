# 泛函分析四大定理与Hahn-Banach延拓

## 板块 1：核心定理与公式闭式
1. **Hahn-Banach 保范延拓定理 (Hahn-Banach Theorem)**：
   设 $X$ 为赋范空间，$M \le X$ 为线性子空间，$f \in M^*$。则存在 $F \in X^*$ 使得：
   $$F|_M = f, \quad \text{且 } \|F\|_{X^*} = \|f\|_{M^*}$$
   - **点分离推论**：对任意 $x_0 \ne 0$，存在 $F \in X^*$ 满足 $\|F\| = 1$ 且 $F(x_0) = \|x_0\|$；
   - **对偶范数等距公式**：$\|x\| = \sup_{f \in X^*, \|f\| \le 1} |f(x)|$。
2. **一致有界性原理 (Uniform Boundedness Principle / Banach-Steinhaus)**：
   设 $X$ 为 Banach 空间，$Y$ 为赋范空间，$\{T_\alpha\}_{\alpha \in A} \subseteq B(X, Y)$。
   若对每个 $x \in X$，$\sup_{\alpha} \|T_\alpha x\| < \infty$（逐点有界），则：
   $$\sup_{\alpha} \|T_\alpha\| < \infty \quad (\text{一致有界})$$
3. **开映射定理 (Open Mapping Theorem)**：
   设 $X, Y$ 均为 Banach 空间，$T \in B(X, Y)$ 为有界线性满射。则 $T$ 为开映射（开集的像为开集）。
4. **闭图像定理 (Closed Graph Theorem)**：
   设 $X, Y$ 为 Banach 空间，$T: X \to Y$ 为线性算子。则 $T$ 有界连续 $\iff T$ 的图像 $G(T) = \{(x, Tx) \mid x \in X\}$ 在 $X \times Y$ 中为闭集。

## 板块 2：判定条件与触发特征
- 证明连续周期函数 Fourier 级数可能在某点发散（利用 Banach-Steinhaus 与 Dirichlet 核的 $L^1$ 范数无界）；
- 证明赋范空间的拓扑分离性质。

## 板块 3：标准推导/证明骨架 (CoT)
1. **完备性检验**：确认空间 $X$ 为 Banach 空间（利用 Baire 纲定理的前提）；
2. **构造泛函序列**：定义 $T_n(x)$；
3. **反证法应用一致有界**：若逐点收敛/有界推出算子范数有界，与实际构造的范数发散 $\lim \|T_n\| = \infty$ 产生矛盾。

## 板块 4：反例与边界陷阱
- **非完备空间四大定理失效**：一致有界与开映射定理必须要求定义域空间为**完备的 Banach 空间**（在非完备的多项式空间 $C[0, 1]$ 配 $L^2$ 范数上不成立）。

## 板块 5：经典竞赛范例
**题目**：设 $X$ 为 Banach 空间，线性泛函序列 $f_n \in X^*$ 满足对每个 $x \in X$，极限 $f(x) = \lim_{n \to \infty} f_n(x)$ 存在。证明：$f \in X^*$（极限泛函必有界）。
**解析**：
1. 因为对任意 $x \in X$，$\lim f_n(x)$ 存在，数列 $\{f_n(x)\}$ 有界，即 $\sup_{n} |f_n(x)| < \infty$；
2. 因为 $X$ 为 Banach 空间，由 Banach-Steinhaus 一致有界原理，存在 $M < \infty$ 使得 $\sup_n \|f_n\| \le M$；
3. 对任意 $x \in X$，$|f(x)| = \lim |f_n(x)| \le \lim (\|f_n\| \|x\|) \le M \|x\|$；
4. 故 $f$ 为有界线性泛函，即 $f \in X^*$ 且 $\|f\| \le M$。

## 板块 6：SymPy 验证断言代码
```python
# 验证 Hahn-Banach 点分离原理代数形式
import sympy as sp
x0 = sp.Matrix([3, 4])
norm_x0 = sp.sqrt(3**2 + 4**2) # 5
# 构造对偶泛函 f = x0 / ||x0||
f = x0 / norm_x0
assert f.dot(x0) == norm_x0
assert f.norm() == 1
print("✅ Hahn-Banach 点分离保范泛函验证成立: f(x0) = ||x0|| = 5")
```
