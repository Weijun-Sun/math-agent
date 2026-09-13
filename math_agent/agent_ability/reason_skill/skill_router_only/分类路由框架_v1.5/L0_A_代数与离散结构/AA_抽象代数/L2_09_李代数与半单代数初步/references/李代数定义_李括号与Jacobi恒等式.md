# 李代数定义_李括号与Jacobi恒等式

## 板块 1：核心定理与公式闭式
1. **李代数定义 (Lie Algebra)**：
   域 $F$ 上的向量空间 $\mathfrak{g}$ 配备双线性二元运算 $[\cdot, \cdot]: \mathfrak{g} \times \mathfrak{g} \to \mathfrak{g}$（李括号），满足：
   - 反对称性：$[x, x] = 0 \iff [x, y] = -[y, x]$；
   - **Jacobi 恒等式 (Jacobi Identity)**：
     $$[x, [y, z]] + [y, [z, x]] + [z, [x, y]] = 0 \quad (\forall x, y, z \in \mathfrak{g})$$
2. **伴随表示与导子 (Adjoint Representation)**：
   映射 $\text{ad}_x: \mathfrak{g} \to \mathfrak{g}$ 定义为 $\text{ad}_x(y) = [x, y]$。
   - Jacobi 恒等式等价于 $\text{ad}_x$ 是李代数的导子：$\text{ad}_x([y, z]) = [\text{ad}_x(y), z] + [y, \text{ad}_x(z)]$；
   - 伴随映射是李代数同态：$\text{ad}_{[x, y]} = [\text{ad}_x, \text{ad}_y] = \text{ad}_x \circ \text{ad}_y - \text{ad}_y \circ \text{ad}_x$。
3. **Killing 型 (Killing Form)**：
   对偶对称双线性型定义为 $\kappa(x, y) = \text{tr}(\text{ad}_x \circ \text{ad}_y)$。
   - **Cartan 半单准则**：$\mathfrak{g}$ 是半单李代数 $\iff$ Killing 型 $\kappa$ 是非退化的（$\det(\kappa) \ne 0$）。

## 板块 2：判定条件与触发特征
- 题面要求验证李括号运算或求李代数的中心与导出代数 $[\mathfrak{g}, \mathfrak{g}]$；
- 计算三维单李代数 $\mathfrak{sl}(2, \mathbb{C})$ 的基底对易子关系。

## 板块 3：标准推导/证明骨架 (CoT)
1. **计算换位子乘法**：$[A, B] = AB - BA$；
2. **逐项展开验证 Jacobi 和为零**；
3. **矩阵化伴随算子**：在基底 $\{e_i\}$ 下写出结构常数 $[e_i, e_j] = \sum c_{ij}^k e_k$。

## 板块 4：反例与边界陷阱
- **结合律不成立**：李括号**不满足结合律**（即一般 $[[x, y], z] \ne [x, [y, z]]$），切勿直接把括号随意结合！

## 板块 5：经典竞赛范例
**题目**：设 $\mathfrak{sl}(2, \mathbb{C}) = \text{span}\{e, f, h\}$，其中 $h = \begin{pmatrix} 1 & 0 \\ 0 & -1 \end{pmatrix}, e = \begin{pmatrix} 0 & 1 \\ 0 & 0 \end{pmatrix}, f = \begin{pmatrix} 0 & 0 \\ 1 & 0 \end{pmatrix}$。验证其对易关系并求 Killing 型矩阵。
**解析**：
1. 计算李括号：
   $[h, e] = he - eh = \begin{pmatrix} 0 & 1 \\ 0 & 0 \end{pmatrix} - \begin{pmatrix} 0 & -1 \\ 0 & 0 \end{pmatrix} = 2e$；
   $[h, f] = hf - fh = -2f$；
   $[e, f] = ef - fe = \begin{pmatrix} 1 & 0 \\ 0 & 0 \end{pmatrix} - \begin{pmatrix} 0 & 0 \\ 0 & 1 \end{pmatrix} = h$；
2. 在基 $(h, e, f)$ 下伴随表示矩阵为：
   $\text{ad}_h = \text{diag}(0, 2, -2) \implies \text{tr}(\text{ad}_h^2) = 0 + 4 + 4 = 8$；
3. Killing 型矩阵为 $\kappa = \begin{pmatrix} 8 & 0 & 0 \\ 0 & 0 & 4 \\ 0 & 4 & 0 \end{pmatrix}$，$\det(\kappa) = -128 \ne 0 \implies \mathfrak{sl}(2, \mathbb{C})$ 为半单李代数。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
h = sp.Matrix([[1, 0], [0, -1]])
e = sp.Matrix([[0, 1], [0, 0]])
f = sp.Matrix([[0, 0], [1, 0]])
assert h*e - e*h == 2*e
assert h*f - f*h == -2*f
assert e*f - f*e == h
print("✅ sl(2, C) 李代数生成元对易子关系断言严格成立")
```
