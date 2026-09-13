# 黄金实战技能卡：自伴算子谱分解与紧算子Fredholm可逆性

## 板块 1：核心公理与参数化闭式公式
设 $H$ 为可分复 Hilbert 空间，$T: H \to H$ 为紧自伴算子 ($T=T^*, T \in \mathcal{K}(H)$)。
1. **谱结构定理**：
   - 谱 $\sigma(T) \subset \mathbb{R}$，且 $\sigma(T) \setminus \{0\}$ 由至多可数个实特征值组成；
   - 若特征值有无穷多个，则必以 $0$ 为唯一聚点（$\lim_{n\to\infty} \lambda_n = 0$）；
   - 每一个非零特征值 $\lambda_k$ 的特征子空间 $\ker(T - \lambda_k I)$ 必为**有限维**。
2. **谱分解闭式展开**：
   存在 $H$ 的标准正交基 $\{e_n\}$，使得：
   $$Tx = \sum_{n=1}^\infty \lambda_n \langle x, e_n \rangle e_n$$
3. **Fredholm 备择定理 (Fredholm Alternative)**：
   对任意非零 $\lambda \ne 0$，方程 $(T - \lambda I)x = y$：
   - **要么**：对任意 $y \in H$ 存在唯一解 $x = (T - \lambda I)^{-1} y$（即 $\lambda \notin \sigma(T)$）；
   - **要么**：齐次方程 $(T - \lambda I)x = 0$ 存在非零有限维解空间，此时非齐次方程有解当且仅当 $y \perp \ker(T - \lambda I)$。

---

## 板块 2：特征触发信号与模式识别
- **触发词**：紧算子、自伴算子、Hilbert-Schmidt 积分算子、谱半径与算子范数等式 $\|T\| = \sup |\lambda_n|$、Fredholm 积分方程。
- **对称核积分方程标准形式**：
  $$u(x) - \lambda \int_a^b K(x, y)u(y)dy = f(x), \quad K(x,y) = \overline{K(y,x)}$$

---

## 板块 3：标准化推导思维链（CoT 骨架）
1. **步骤 1：确认紧性与自伴性**
   核函数 $K \in L^2([a,b]^2)$ 保证算子 $T_K$ 为 Hilbert-Schmidt 紧算子；对称性 $K(x,y)=K(y,x)$ 保证自伴性。
2. **步骤 2：极值特征值判定**
   $$\|T\| = \sup_{\|x\|=1} |\langle Tx, x \rangle| = \max(|\lambda_{\max}|, |\lambda_{\min}|)$$
3. **步骤 3：正交分解与解的构造**
   利用特征基将 $y$ 展开为 $y = \sum y_n e_n$，解为：
   $$x = \sum_{n=1}^\infty \frac{y_n}{\lambda_n - \lambda} e_n$$
4. **步骤 4：共振态处理**
   当 $\lambda = \lambda_k$ 时，必须检验相容条件 $\langle y, e_k \rangle = 0$。

---

## 板块 4：典型陷阱与反例避坑指南
- ❌ **陷阱 1：无界自伴算子的连续谱**
  微分算子 $T = -\frac{d^2}{dx^2}$ 在 $\mathbb{R}$ 上不是紧算子，其谱为连续谱 $[0, \infty)$，没有离散可数特征值基！
- ❌ **陷阱 2：非自伴紧算子的广义特征向量与 Jordan 块**
  若 $T$ 仅紧但不自伴（如 Volterra 算子 $(Vf)(x)=\int_0^x f(t)dt$），谱可能仅为 $\{0\}$ 且没有非零特征值！

---

## 板块 5：代表性考研/竞赛/资格考真题推演
- **【真题】** 设 $T: L^2[0,1] \to L^2[0,1]$ 为 $(Tf)(x) = \int_0^1 \min(x,y) f(y) dy$。求 $T$ 的所有特征值与特征函数，并求 $\|T\|$。
- **【解答】**：
  核函数 $K(x,y)=\min(x,y)$ 对称且连续，故 $T$ 为紧自伴算子。
  特征方程 $\int_0^1 \min(x,y)f(y)dy = \lambda f(x)$ 两边对 $x$ 求导：
  $\lambda f'(x) = \int_x^1 f(y)dy$，再次求导得 $\lambda f''(x) + f(x) = 0$。
  边界条件：$x=0 \implies f(0)=0$；$x=1 \implies f'(1)=0$。
  解此常微分方程特征根：$f_k(x) = \sqrt{2} \sin\left( (k - \frac{1}{2})\pi x \right)$，特征值为：
  $$\lambda_k = \frac{1}{(k - \frac{1}{2})^2 \pi^2}, \quad k=1, 2, \dots$$
  故算子范数 $\|T\| = \lambda_1 = \frac{4}{\pi^2}$。