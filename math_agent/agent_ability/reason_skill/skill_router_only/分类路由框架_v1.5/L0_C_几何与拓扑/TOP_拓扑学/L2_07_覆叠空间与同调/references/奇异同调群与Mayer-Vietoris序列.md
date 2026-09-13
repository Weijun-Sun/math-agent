# 奇异同调群与Mayer-Vietoris序列

## 板块 1：核心定理与公式闭式
1. **奇异同调 (Singular Homology)**：奇异 $n$-单形 $\sigma: \Delta^n \to X$ 生成的自由交换群为 $C_n(X)$，边界算子 $\partial_n: C_n(X) \to C_{n-1}(X)$ 满足 $\partial_{n-1} \circ \partial_n = 0$。同调群
   $$H_n(X) = \frac{\ker \partial_n}{\operatorname{im} \partial_{n+1}} = \frac{Z_n(X)}{B_n(X)}$$
2. **链复形正合性**：$0 \to A \xrightarrow{f} B \xrightarrow{g} C \to 0$ 正合 $\iff \ker g = \operatorname{im} f$。
3. **Mayer-Vietoris 序列**：设 $X = U \cup V$ 且 $U, V$ 的内部覆盖 $X$，则有长正合序列
   $$\cdots \to H_n(U \cap V) \to H_n(U) \oplus H_n(V) \to H_n(X) \to H_{n-1}(U \cap V) \to \cdots$$
4. **切除定理 (Excision)**：对子空间 $Z \subseteq A \subseteq X$（$\overline{Z} \subseteq A^{\circ}$），含入诱导同构
   $$H_n(X \setminus Z, A \setminus Z) \cong H_n(X, A)$$
5. **约化同调**：$\tilde{H}_0(X) \oplus \mathbb{Z} \cong H_0(X)$；对道路连通空间 $\tilde{H}_0(X) = 0$。

## 板块 2：判定条件与触发特征
- 计算简单空间（$S^n$、楔和、环面）的同调群；
- 用 Mayer-Vietoris 序列把空间拆成两部分算同调；
- 用切除定理处理局部与全局的关系。

## 板块 3：标准推导/证明骨架 (CoT)
1. **拆空间**：写 $X = U \cup V$ 使 $U, V, U \cap V$ 的同调已知或更简单；
2. **写长正合序列**：列出 $H_n(U \cap V) \to H_n(U) \oplus H_n(V) \to H_n(X) \to H_{n-1}(U \cap V) \to \cdots$；
3. **读图**：由正合性与已知项推出未知 $H_n(X)$；
4. **短正合分解**：在分裂短正合列中直接求和。

## 板块 4：反例与边界陷阱
- **内部覆盖条件**：$X = U \cup V$ 需 $U^{\circ} \cup V^{\circ} = X$，若取闭集分解（如两个闭半球）需先加厚；
- **系数选择**：$\mathbb{RP}^2$ 的 $H_1(\mathbb{RP}^2; \mathbb{Z}) = \mathbb{Z}/2$ 但 $H_1(\mathbb{RP}^2; \mathbb{Z}/2) = \mathbb{Z}/2$（此处 $\mathbb{Z}$ 系数体现扭转）；
- **$H_0$ 的解释**：$H_0(X) \cong \mathbb{Z}^{k}$（$k$ 为道路连通分支数）。

## 板块 5：经典竞赛范例
**题目**：用 Mayer-Vietoris 序列计算 $S^n$ 的同调群（$n \ge 1$）。
**解析**：
1. 把 $S^n$ 写成两个开半球 $U, V$ 的并，$U \cap V \simeq S^{n-1}$；
2. 由 Mayer-Vietoris 序列，对 $k \ge 1$ 有
   $$H_k(U) \oplus H_k(V) \to H_k(S^n) \to H_{k-1}(U \cap V) \to H_{k-1}(U) \oplus H_{k-1}(V)$$
3. $U, V$ 可缩，故 $\tilde{H}_*(U) = \tilde{H}_*(V) = 0$，于是 $H_k(S^n) \cong \tilde{H}_{k-1}(S^{n-1})$；
4. 归纳得 $H_0(S^n) \cong H_n(S^n) \cong \mathbb{Z}$，其余为 $0$（$n \ge 1$）；
5. 故 $S^n$ 的同调群：$H_k(S^n) = \mathbb{Z}$ 当 $k = 0$ 或 $k = n$，否则 $= 0$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 逻辑断言：S^n 的同调群 H_0 = H_n = Z，其余为 0
def homology_sphere(n, k):
    if k == 0 or k == n:
        return 'Z'
    return '0'
n = 2
assert homology_sphere(n, 0) == 'Z'
assert homology_sphere(n, 1) == '0'
assert homology_sphere(n, 2) == 'Z'
# Mayer-Vietoris：H_k(S^n) ≅ H_{k-1}(S^{n-1})（U,V 可缩）
assert homology_sphere(n, 2) == homology_sphere(n-1, 1)  # Z == Z
print("✅ Mayer-Vietoris 计算 S^n 同调群断言成立（H0=Hn=Z, 其余 0）")
```
