# Jordan标准形分解与广义特征向量Jordan链

## 板块 1：核心定理与公式闭式
1. **Jordan 标准形定理 (Jordan Canonical Form)**：
   设 $A \in \mathbb{C}^{n \times n}$。则存在可逆矩阵 $P \in \mathbb{C}^{n \times n}$，使得 $P^{-1} A P = J$ 为分块对角矩阵：
   $$J = \text{diag}(J_{k_1}(\lambda_1), J_{k_2}(\lambda_2), \dots, J_{k_m}(\lambda_m))$$
   其中每个 Jordan 块形式为：
   $$J_k(\lambda) = \begin{pmatrix} \lambda & 1 & 0 & \dots & 0 \\ 0 & \lambda & 1 & \dots & 0 \\ \vdots & \vdots & \ddots & \ddots & \vdots \\ 0 & 0 & \dots & \lambda & 1 \\ 0 & 0 & \dots & 0 & \lambda \end{pmatrix}_{k \times k}$$
2. **初等因子对应法则**：
   每个初等因子 $(\lambda - \lambda_0)^k$ 严格对应一个 $k$ 阶 Jordan 块 $J_k(\lambda_0)$。
3. **Jordan 块个数与阶数公式**：
   - 特征值 $\lambda_0$ 对应的 Jordan 块总个数等于其几何重数 $n - \text{rank}(A - \lambda_0 I)$；
   - 阶数 $\ge k$ 的 Jordan 块个数为：
     $$N_k(\lambda_0) = \text{rank}(A - \lambda_0 I)^{k-1} - \text{rank}(A - \lambda_0 I)^k$$
4. **广义特征向量 Jordan 链**：
   $$(A - \lambda I) v_k = v_{k-1}, \quad (A - \lambda I) v_{k-1} = v_{k-2}, \quad \dots, \quad (A - \lambda I) v_1 = 0$$

## 板块 2：判定条件与触发特征
- 矩阵不可对角化，求矩阵幂 $A^k$、指数矩阵 $e^{At}$ 或特征多项式幂零分解；
- 构造使 $P^{-1}AP = J$ 的相似过渡矩阵 $P$。

## 板块 3：标准推导/证明骨架 (CoT)
1. **求特征值与初等因子**：计算 $(A - \lambda I)^k$ 的秩序列确定每个 Jordan 块的大小；
2. **构造最顶层广义特征向量**：在 $\text{Ker}(A - \lambda I)^k \setminus \text{Ker}(A - \lambda I)^{k-1}$ 中选取 $v_k$；
3. **向下作用生成 Jordan 链**：依次计算 $v_{k-1} = (A - \lambda I)v_k, \dots, v_1 = (A - \lambda I)^{k-1}v_k$；
4. **拼装过渡矩阵**：将链按列拼装 $P = (v_1 \mid v_2 \mid \dots \mid v_k)$。

## 板块 4：反例与边界陷阱
- **链底向量相关性陷阱**：多条平行 Jordan 链的末端特征向量必须在特征子空间中保持线性无关。

## 板块 5：经典竞赛范例
**题目**：设 $A = \begin{pmatrix} 2 & 1 & 0 \\ 0 & 2 & 1 \\ 0 & 0 & 2 \end{pmatrix}$。计算 $e^{At}$。
**解析**：
将 $A$ 拆解为对角与严格幂零部分：$A = 2I + N$，其中 $N = \begin{pmatrix} 0 & 1 & 0 \\ 0 & 0 & 1 \\ 0 & 0 & 0 \end{pmatrix}$ 满足 $N^2 = \begin{pmatrix} 0 & 0 & 1 \\ 0 & 0 & 0 \\ 0 & 0 & 0 \end{pmatrix}, N^3 = 0$。因为 $2I$ 与 $N$ 可交换，所以 $e^{At} = e^{2t I} e^{Nt} = e^{2t} (I + tN + \frac{t^2}{2} N^2) = e^{2t} \begin{pmatrix} 1 & t & t^2/2 \\ 0 & 1 & t \\ 0 & 0 & 1 \end{pmatrix}$。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
A = sp.Matrix([[2, 1, 0], [0, 2, 1], [0, 0, 2]])
P, J = A.jordan_form()
assert J == A
print("✅ Jordan 标准形结构验证成功:", J)
```
