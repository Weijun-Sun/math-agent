# 留一法影响诊断与秩一更新Sherman-Morrison

## 板块 1：核心定理与公式闭式
1. **留一估计**：删除第 $i$ 个观测后的 OLS 估计 $\hat\beta_{(i)} = (X_{(i)}^T X_{(i)})^{-1} X_{(i)}^T Y_{(i)}$，其中 $X_{(i)}$、$Y_{(i)}$ 为删行后的数据。
2. **秩一更新（Sherman-Morrison）**：$A = X^TX$，$A - x_ix_i^T = X_{(i)}^TX_{(i)}$，则
   $$(A - x_ix_i^T)^{-1} = A^{-1} + \frac{A^{-1} x_i x_i^T A^{-1}}{1 - h_{ii}}, \qquad h_{ii} = x_i^T A^{-1} x_i$$
   记号上"减扰动、加恢复"：分母是 $1-h_{ii}$，前面是加号。
3. **DFBETA（留一系数变化）**：
   $$b - b_{(i)} = \frac{A^{-1} x_i e_i}{1 - h_{ii}}, \qquad e_i = y_i - x_i^T b$$
   其中 $b = \hat\beta$ 为全量 OLS 估计。
4. **删除残差的方差**：因 $\varepsilon_i$ 与 $\varepsilon_{(i)}$（删除后的数据）独立，$y_i$ 与 $\hat\beta_{(i)}$ 独立，故
   $$\mathrm{Var}(y_i - x_i^T \hat\beta_{(i)}) = \sigma^2 + \sigma^2 x_i^T (X_{(i)}^T X_{(i)})^{-1} x_i = \sigma^2\left(1 + \frac{h_{ii}}{1-h_{ii}}\right) = \frac{\sigma^2}{1 - h_{ii}}$$
   结构上必有"$1 + \ldots$"，来自 $y_i$ 自身的方差。
5. **帽子矩阵元素与杠杆**：$h_{ii} = x_i^TA^{-1}x_i$，$\sum_i h_{ii} = p$；$0 \le h_{ii} < 1$（满列秩设计点不落在其他点的凸包边界时才严格 $<1$）。

## 板块 2：判定条件与触发特征
- 题面出现"删除第 $i$ 个观测 / leave-one-out / delete the $i$-th row"求估计量或残差变化；
- 出现"Woodbury / Sherman-Morrison / rank-one update / DFBETA / leverage"等关键词；
- 求删除第 $i$ 个观测后残差的方差，或证明 $b - b_{(i)}$ 公式。

## 板块 3：标准推导/证明骨架 (CoT)
1. **设记号**：$A = X^TX$，$c = X^Ty$，$h_{ii} = x_i^TA^{-1}x_i$，$e_i = y_i - x_i^T b$；
2. **写删除后的正规方程**：$(A - x_ix_i^T)b_{(i)} = c - x_i y_i$；
3. **套 Sherman-Morrison 展开**：左乘 $(A - x_ix_i^T)^{-1}$，用 $A^{-1}c = b$、$x_i^TA^{-1}c = x_i^T b$、$x_i^TA^{-1}x_i = h_{ii}$ 化简；
4. **移项**：得 $b - b_{(i)} = \frac{A^{-1}x_i e_i}{1-h_{ii}}$；
5. **方差题**：利用 $\varepsilon_i$ 与 $\varepsilon_{(i)}$ 独立、$y_i$ 与 $\hat\beta_{(i)}$ 独立，拆分 $\mathrm{Var}(y_i - x_i^T\hat\beta_{(i)}) = \sigma^2 + \sigma^2 x_i^T(X_{(i)}^TX_{(i)})^{-1}x_i$，再用秩一公式把第二项化为 $\sigma^2 h_{ii}/(1-h_{ii})$。

## 板块 4：反例与边界陷阱
- **反例（符号陷阱）**：$(A - x_ix_i^T)^{-1} = A^{-1} + \frac{A^{-1}x_ix_i^TA^{-1}}{1-h_{ii}}$——把加号写成减号，或用 $1+h_{ii}$ 作分母，都会出错。心算一维情形 $A = a$ 标量：$(a-x^2)^{-1} = \frac{1}{a} + \frac{x^2/a^2}{1-x^2/a} = \frac{1}{a-x^2}$，验证加号正确；
- **陷阱**：分母漏 $1-h_{ii}$（杠杆），或当 $h_{ii}=1$（退化设计点）时分母为零——此时删除该点后 $X_{(i)}$ 降秩，Sherman-Morrison 不适用；
- **陷阱**：删除残差方差写成 $\sigma^2 h_{ii}$ 而忘掉来自 $y_i$ 自身的 $+1$；正确形式是 $\sigma^2/(1-h_{ii}) = \sigma^2(1 + h_{ii}/(1-h_{ii}))$；
- **陷阱**：DFBETA 分子是 $A^{-1}x_i e_i$（残差向量与设计行），不要把 $e_i$ 写成 $y_i$ 或漏掉 $x_i$。

## 板块 5：经典竞赛范例
**题目（DFBETA）**：设计矩阵 $X = \begin{pmatrix}1 & 1\\ 1 & 2\\ 1 & 3\\ 1 & 5\end{pmatrix}$，$Y = (2,3,5,8)^T$。删除第 3 个观测（$x=3$），用秩一更新公式求 $b - b_{(3)}$，并直接删除核对。
**破局证明**：
1. 全量估计：$X^TX = \begin{pmatrix}4 & 11\\ 11 & 39\end{pmatrix}$，$(X^TX)^{-1} = \frac{1}{35}\begin{pmatrix}39 & -11\\ -11 & 4\end{pmatrix}$，$X^Ty = (18, 63)^T$，$b = \frac{1}{35}(9, 54)^T = (\tfrac{9}{35}, \tfrac{54}{35})^T$；
2. 杠杆：$x_3 = (1,3)$，$h_{33} = x_3^TA^{-1}x_3 = \frac{1}{35}(39-33-33+36) = \frac{9}{35}$；
3. 残差：$e_3 = y_3 - x_3^Tb = 5 - \frac{171}{35} = \frac{4}{35}$；
4. $A^{-1}x_3 = \frac{1}{35}(6,1)^T$，故 $b - b_{(3)} = \frac{A^{-1}x_3 e_3}{1-h_{33}} = \frac{\frac{1}{35}(6,1)^T\cdot\frac{4}{35}}{26/35} = (\tfrac{12}{455}, \tfrac{2}{455})^T$；
5. 直接删除核对：$X_{(3)} = \begin{pmatrix}1&1\\ 1&2\\ 1&5\end{pmatrix}$，$b_{(3)} = (\tfrac{3}{13}, \tfrac{20}{13})^T$，$b - b_{(3)} = (\tfrac{9}{35}-\tfrac{3}{13}, \tfrac{54}{35}-\tfrac{20}{13}) = (\tfrac{12}{455}, \tfrac{2}{455})^T$，与秩一公式完全一致。

**题目（删除残差方差）**：$n=5$，$p=2$，第 $i$ 点 $h_{ii} = 0.25$，$\sigma^2 = 4$。求 $\mathrm{Var}(y_i - x_i^T\hat\beta_{(i)})$。
**破局证明**：
1. 直接套公式：$\mathrm{Var} = \sigma^2/(1-h_{ii}) = 4/0.75 = \tfrac{16}{3}$；
2. 拆开看结构：$\sigma^2(1 + h_{ii}/(1-h_{ii})) = 4(1 + \tfrac13) = \tfrac{16}{3}$——$+1$ 来自 $y_i$ 自身。

## 板块 6：SymPy 验证断言代码
```python
import sympy as sp
# 良态设计: n=4 点 (x,y) = (1,2),(2,3),(3,5),(5,8), 删除第 3 个观测验证 DFBETA
X = sp.Matrix([[1, 1], [1, 2], [1, 3], [1, 5]])
Y = sp.Matrix([2, 3, 5, 8])
n, p = 4, 2
A = X.T * X
b = A.inv() * X.T * Y
i = 2  # 删除 x=3 的点 (0-based)
xi = X.row(i).T
hi = float(xi.T * A.inv() * xi)
assert 0 < hi < 1
ei = Y[i] - xi.T * b
dfb = (A.inv() * xi * ei) / (1 - hi)          # 公式: b - b_(i)
X_sub = sp.Matrix([row for k, row in enumerate(X.tolist()) if k != i])
Y_sub = sp.Matrix([Y[k] for k in range(n) if k != i])
b_sub = (X_sub.T * X_sub).inv() * X_sub.T * Y_sub
assert sp.simplify(b - b_sub - dfb).norm() < 1e-12   # 与直接删除一致
# 删除残差方差: Var = sigma^2/(1-h_ii)
sigma2 = 4.0
var_del = sigma2 / (1 - hi)
assert abs(var_del - sigma2 * (1 + hi / (1 - hi))) < 1e-12
print("✅ Sherman-Morrison DFBETA 与删除残差方差断言成立: h=%.3f, Δβ=%s" % (hi, (b - b_sub).T))
```
