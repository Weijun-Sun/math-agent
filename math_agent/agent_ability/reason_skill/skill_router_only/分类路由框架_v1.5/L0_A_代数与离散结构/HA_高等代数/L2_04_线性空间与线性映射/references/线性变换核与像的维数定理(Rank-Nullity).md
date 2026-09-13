# 线性变换核与像的维数定理(Rank-Nullity)

## 板块 1：核心定理与公式闭式
1. **Rank-Nullity 维数定理 (Rank-Nullity Theorem)**：
   设 $V, W$ 为线性空间，$V$ 为有限维，$\mathcal{A}: V \to W$ 为线性映射，则：
   $$\dim(\text{Im}(\mathcal{A})) + \dim(\text{Ker}(\mathcal{A})) = \dim(V)$$
   即：$\text{rank}(\mathcal{A}) + \text{nullity}(\mathcal{A}) = \dim(V)$。
2. **有限维自同态等价定理**：
   设 $\mathcal{A}: V \to V$ 为有限维线性空间上的自同态，以下命题等价：
   - $\mathcal{A}$ 为单射（$\text{Ker}(\mathcal{A}) = \{0\}$）；
   - $\mathcal{A}$ 为满射（$\text{Im}(\mathcal{A}) = V$）；
   - $\mathcal{A}$ 为可逆同构变换；
   - $\det(\mathcal{A}) \ne 0$。

## 板块 2：判定条件与触发特征
- 题面给出线性微分算子、积分算子或矩阵映射，求像空间与核空间的维数；
- 证明有限维空间中 $AB = I \implies BA = I$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **取核的基底**：令 $\text{Ker}(\mathcal{A})$ 的一组基为 $u_1, \dots, u_k$（$k = \text{nullity}$）；
2. **扩充为全空间基底**：$u_1, \dots, u_k, v_1, \dots, v_r$（$k + r = \dim V$）；
3. **证明像空间由后半部分张成**：证明 $\mathcal{A}(v_1), \dots, \mathcal{A}(v_r)$ 构成 $\text{Im}(\mathcal{A})$ 的基，得出 $\dim(\text{Im}(\mathcal{A})) = r$。

## 板块 4：反例与边界陷阱
- **无限维陷阱**：在无限维空间上，**单射不一定满射**（例如右移算子 $(x_1, x_2, \dots) \mapsto (0, x_1, x_2, \dots)$ 为单射但非满射）；**满射不一定单射**（左移算子）。

## 板块 5：经典竞赛范例
**题目**：设 $A, B \in \mathbb{R}^{n \times n}$ 满足 $AB = I_n$。证明：$BA = I_n$。
**解析**：
考虑映射 $T(x) = Bx$。若 $Bx = 0$，则 $x = I_n x = A(Bx) = A(0) = 0 \implies \text{Ker}(T) = \{0\}$。由有限维自同态等价定理，$T$ 为双射，从而 $B$ 可逆。两端左乘 $B^{-1}$ 得 $A = B^{-1} \implies BA = B B^{-1} = I_n$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[1, 2, 3], [2, 4, 6], [1, 1, 1]]) # rank 2
nullity = len(A.nullspace()) # 1
rank = A.rank() # 2
assert rank + nullity == 3
print(f"✅ Rank-Nullity 定理断言成功: {rank} + {nullity} == 3")
```
