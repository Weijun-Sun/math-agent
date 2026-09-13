# Egorov定理与Luzin定理

## 板块 1：核心定理与公式闭式
1. **Egorov 定理**：设 $m(E) < \infty$，$f_n, f$ 于 $E$ 上几乎处处有限可测，$f_n \to f$ a.e.。则对任意 $\delta > 0$ 存在可测集 $E_\delta \subseteq E$，$m(E \setminus E_\delta) < \delta$，使 $f_n \Rightarrow f$ 在 $E_\delta$ 上一致收敛。
2. **Luzin 定理**：$f$ 在 $[a,b]$ 上 Lebesgue 可测 $\iff$ 对任意 $\epsilon > 0$ 存在连续函数 $g$ 使 $m(\{x : f(x) \ne g(x)\}) < \epsilon$（即 $f$ 在紧集外连续）。
3. **几乎一致收敛**：$f_n \to f$ a.u. $\iff$ 对任意 $\delta$ 存在可测 $E_\delta$，$m(E_\delta^c) < \delta$ 且 $f_n \rightrightarrows f$ 于 $E_\delta$。

## 板块 2：判定条件与触发特征
- 题面要求"把逐点收敛加强为一致收敛"（需去掉小测度坏集）；
- 题面要求"把可测函数连续化"；
- 关键词：Egorov、Luzin、几乎一致收敛、小测度例外集。

## 板块 3：标准推导/证明骨架 (CoT)
1. **分层坏集**：定义 $E_{n,k} = \{x \in E : \sup_{m \ge n} |f_m(x) - f(x)| \ge 1/k\}$；
2. **逐点收敛消去**：固定 $k$，$E_{n,k} \downarrow \bigcap_n E_{n,k} = \varnothing$（a.e. 意义），由测度上连续性 $\lim_n m(E_{n,k}) = 0$；
3. **取小测度并**：选 $n_k$ 使 $m(E_{n_k,k}) < \delta / 2^k$，令 $E_\delta = E \setminus \bigcup_k E_{n_k,k}$；
4. **一致收敛**：$m(E \setminus E_\delta) < \delta$，且 $x \in E_\delta \Rightarrow \sup_{m \ge n_k} |f_m - f| < 1/k$ 对所有 $k$ 成立，即一致收敛。

## 板块 4：反例与边界陷阱
- **陷阱**：$m(E) = \infty$ 时 Egorov 定理不成立：$f_n = \mathbf{1}_{[n, n+1]}$ 于 $\mathbb{R}$ 逐点收敛到 0，但任何小测度补集外都不一致收敛；
- **陷阱**：Egorov 只保证"几乎一致"，不保证修改后的函数连续；
- **陷阱**：Luzin 定理的 $g$ 在挖去小测度集后与 $f$ 相同，但在挖出的集合上 $g$ 可以任意（不必与 $f$ 一致）。

## 板块 5：经典竞赛范例
**题目**：设 $f_n \to f$ a.e. 于 $[0,1]$ 且 $m([0,1]) < \infty$，证明对任意 $\delta > 0$ 存在可测集 $A$，$m(A) < \delta$，使得 $f_n \Rightarrow f$ 于 $[0,1] \setminus A$。
**解析**：
1. 对 $k \ge 1$，令 $E_{n,k} = \{x : \exists m \ge n, |f_m(x) - f(x)| \ge 1/k\}$；
2. 因 $f_n \to f$ a.e.，$\bigcap_n E_{n,k}$ 是零测集（至多补上一点收敛集），故 $m(E_{n,k}) \to 0$；
3. 取 $n_k$ 使 $m(E_{n_k,k}) < \delta / 2^k$，令 $A = \bigcup_k E_{n_k,k}$，则 $m(A) < \delta$；
4. 对 $x \notin A$：$x \notin E_{n_k,k}$ 对一切 $k$，即 $n \ge n_k \Rightarrow |f_n(x) - f(x)| < 1/k$，一致收敛。

## 板块 6：SymPy 验证断言代码
```python
# 数值模拟: f_n(x) = x^n 于 [0,1] (n>=1), 逐点收敛到 f ≡ 0 (x<1)
# 坏集 E_{n,k} = {x: sup_{m>=n}|f_m(x) - f(x)| >= 1/k} 随 n 增大而收缩
import sympy as sp
n_max = 100
k = 2            # 精度 1/k = 0.5
grid = [sp.Rational(i, 1000) for i in range(1, 1000)]
def bad_set(n):
    return [float(x) for x in grid
            if max(abs(float(x) ** m) for m in range(n, n_max)) >= 1 / k]
E1 = bad_set(1)     # 坏集 {x >= 0.5}: 约 500 个网格点
E50 = bad_set(50)   # 坏集 {x >= 0.5^(1/50) ≈ 0.986}: 很少
assert len(E1) > 400 > len(E50) > 0 and len(E50) < 20
print(f"✅ Egorov 模拟: m(E_1)≈{len(E1)/999:.2f} → m(E_50)≈{len(E50)/999:.3f}, 坏集收缩")

```
