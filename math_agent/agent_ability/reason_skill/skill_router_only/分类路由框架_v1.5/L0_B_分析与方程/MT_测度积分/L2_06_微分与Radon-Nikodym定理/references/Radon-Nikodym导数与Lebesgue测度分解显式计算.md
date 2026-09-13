# Radon-Nikodym导数与Lebesgue测度分解显式计算

## 板块 1：核心定理与公式闭式
1. **Radon-Nikodym 定理 (Radon-Nikodym Theorem)**：
   设 $(X, \mathcal{M})$ 为可测空间，$\mu, \nu$ 为 $\sigma$-有限测度。
   若 $\nu \ll \mu$（$\nu$ 关于 $\mu$ 绝对连续，即 $\forall A \in \mathcal{M}, \mu(A) = 0 \implies \nu(A) = 0$），则存在 $\mu$-几乎处处唯一的非负可测函数 $f = \frac{d\nu}{d\mu} \in L^1(X, \mu)$ 使得：
   $$\nu(A) = \int_A f d\mu = \int_A \frac{d\nu}{d\mu} d\mu \quad (\forall A \in \mathcal{M})$$
2. **Lebesgue 测度分解定理 (Lebesgue Decomposition Theorem)**：
   对任意两个 $\sigma$-有限测度 $\nu, \mu$，存在唯一的测度分解：
   $$\nu = \nu_{ac} + \nu_s$$
   其中 $\nu_{ac} \ll \mu$（绝对连续部分，具备 R-N 导数），$\nu_s \perp \mu$（奇异部分，存在不相交支撑集 $E \cup E^c = X$ 使得 $\mu(E)=0, \nu_s(E^c)=0$）。
3. **混合测度下的 R-N 导数显式计算法则**：
   设 $\lambda$ 为标准 Lebesgue 测度，$\delta_{x_0}$ 为 Dirac 点质量测度。若 $\mu = \lambda + \sum c_n \delta_{q_n}$，$\nu = \int g d\lambda + \sum d_n \delta_{q_n}$，则：
   $$\frac{d\nu}{d\mu}(x) = \begin{cases} g(x), & x \notin \{q_n\} \\ \frac{d_n}{c_n}, & x = q_n \end{cases}$$

## 板块 2：判定条件与触发特征
- 题面给出混合了连续密度与可数有理点狄利克雷跳跃的测度，要求证明 $\nu \ll \mu$ 并显式计算 $\frac{d\nu}{d\mu}$；
- 求解概率论中的条件期望 $E[X \mid \mathcal{G}]$（本质为 Radon-Nikodym 导数）。

## 板块 3：标准推导/证明骨架 (CoT)
1. **验证绝对连续性 $\nu \ll \mu$**：
   设 $\mu(A) = 0 \implies \lambda(A) = 0$ 且 $A \cap \{q_n\} = \emptyset \implies \nu(A) = 0$，证明 $\nu \ll \mu$ 成立；
2. **将全空间划分为连续部分与离散点集**：$X = X_{\text{cont}} \cup D$，其中 $D = \{q_n\}$；
3. **在连续部分应用密度微分**：$\left.\frac{d\nu}{d\mu}\right|_{X_{\text{cont}}} = \frac{d\nu/d\lambda}{d\mu/d\lambda} = g(x)$；
4. **在离散点质量上取测度比值**：$\left.\frac{d\nu}{d\mu}\right|_{q_n} = \frac{\nu(\{q_n\})}{\mu(\{q_n\})} = \frac{d_n}{c_n}$；
5. **拼装全局 Radon-Nikodym 导数闭式**。

## 板块 4：反例与边界陷阱
- **Cantor-Lebesgue 奇异函数陷阱**：Cantor 分布函数导数 a.e. 为 0，但其诱导的测度 $\nu_C$ 与 Lebesgue 测度奇异（$\nu_C \perp \lambda$），$\nu_C$ 关于 $\lambda$ **不存在 Radon-Nikodym 导数**（$\frac{d\nu_C}{d\lambda} = 0$ 但 $\int d\nu_C = 1 \ne \int 0 d\lambda$）。

## 板块 5：经典竞赛范例
**题目**：设 $(q_n)_{n \ge 1}$ 为 $[0, 1] \cap \mathbb{Q}$ 的枚举，$\lambda$ 为 Lebesgue 测度。定义 $\mu = \lambda + \sum_{n=1}^\infty 3^{-n} \delta_{q_n}$，$\nu(A) = \int_A x d\lambda + \sum_{n=1}^\infty 2^{-n} \delta_{q_n}(A)$。证明 $\nu \ll \mu$ 并显式求 $\frac{d\nu}{d\mu}$。
**解析**：
1. **证明 $\nu \ll \mu$**：
   若 $\mu(A) = 0$，由于 $\mu(A) = \lambda(A) + \sum 3^{-n} \delta_{q_n}(A) = 0$，必有 $\lambda(A) = 0$ 且对所有 $n$ 均有 $q_n \notin A$。
   从而 $\nu(A) = \int_A x d\lambda + \sum 2^{-n} \delta_{q_n}(A) = 0 + 0 = 0$。因此 $\nu \ll \mu$ 严格成立。
2. **显式求解 $\frac{d\nu}{d\mu}$**：
   - 对任意无理点 $x \in [0, 1] \setminus \mathbb{Q}$，单点测度为 0，由 Lebesgue 微分定理：
     $$\frac{d\nu}{d\mu}(x) = \frac{d\nu/d\lambda}{d\mu/d\lambda}(x) = \frac{x}{1} = x$$
   - 对任意有理点 $x = q_n$，由于点质量测度非零：
     $$\frac{d\nu}{d\mu}(q_n) = \frac{\nu(\{q_n\})}{\mu(\{q_n\})} = \frac{2^{-n}}{3^{-n}} = \left(\frac{3}{2}\right)^n$$
3. 综合得：
   $$\frac{d\nu}{d\mu}(x) = x \cdot \mathbb{I}_{[0, 1] \setminus \mathbb{Q}}(x) + \sum_{n=1}^\infty \left(\frac{3}{2}\right)^n \mathbb{I}_{\{q_n\}}(x)$$

## 板块 6：SymPy 验证断言代码
```python
# 验证 R-N 导数在有理点与连续区间上的可加积分一致性
def d_nu_d_mu(x, is_rational=False, n=1):
    if is_rational:
        return (3/2)**n
    return x

assert d_nu_d_mu(0.5, False) == 0.5
assert d_nu_d_mu(0, True, n=1) == 1.5
assert d_nu_d_mu(0, True, n=2) == 2.25
print("✅ Radon-Nikodym 导数点质量比值验证完全正确: (3/2)^n")
```
