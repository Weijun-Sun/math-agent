# 分块矩阵与Schur补行列式

> 分块行列式的核心公式：对块矩阵 M = [[A, B], [C, D]]（A 可逆），det M = det A · det(D − C·A⁻¹·B)，其中 D − C·A⁻¹·B 是 Schur 补。分块对角/三角直接分解为块行列式之积；Schur 公式把"块级消元"翻译成行列式恒等式，是处理 2n 阶结构、反对称阵、特殊块形的总开关。

## 考点提取

- **Schur 公式**：M = [[A, B], [C, D]]，A 可逆 ⇒ det M = det A · det(D − C A⁻¹ B)。证明：块行消元——左乘块下三角阵 [[I, 0], [−C A⁻¹, I]]，把 M 化为块上三角 [[A, B], [0, D − C A⁻¹ B]]。
- **对称形式**：D 可逆时 det M = det D · det(A − B D⁻¹ C)（另一方向消元）。
- **分块对角/三角**：det[[A, 0], [0, D]] = det[[A, B], [0, D]] = det A · det D。
- **2n 阶特殊结构**：如 [[a₁, …, b₁], …, [c₁, …, d₁]] 反三角/反斜结构——通过块行/列换序化为分块对角，det = ∏(aᵢdᵢ − bᵢcᵢ) 类。
- **反对称矩阵**（实反对称 Aᵀ = −A，奇数阶 det = 0；偶数阶 det = 平方（Pfaffian 平方））：4 阶显式如 det[[0, a, b, c], [−a, 0, d, e], [−b, −d, 0, f], [−c, −e, −f, 0]] 按块处理可求。
- **行列式乘积公式**：det(AB) = det A · det B——用于"分块乘积"型行列式；Sylvester 恒等式 det(I + UV) = det(I + VU)。
- **幂零 + 可交换**：A 幂零且 AB = BA ⇒ det(A + B) = det B（把 A 三角化/约当化或用幂零级数（I + A B⁻¹）的特征值全 1）。
- **分块化处理流程**：遇到大块结构先试"块消元"（左乘/右乘可逆块矩阵不影响行列式或仅乘可测因子），再套 Schur。

## 子类型与变体

### 子类型 1：直接套 Schur 公式
- 特征：给块矩阵，A（或 D）可逆，求 det。
- 手段：算 Schur 补 D − C A⁻¹ B 再乘 det A；数值小阶直接算。

### 子类型 2：证明 Schur 公式
- 特征：证明 det M = det A · det(D − CA⁻¹B)（A 可逆）。
- 手段：块行消元化为块三角 → det = 对角块行列式之积（块三角行列式的证明可借"按块展开或再分块逐步展开"）。

### 子类型 3：分块对角化/准对角化
- 特征：2n 阶块结构（非零块在四个角或反对角线），求 det。
- 手段：块行/列换序（记录符号 (−1)^{…}）→ 化分块对角/三角 → 各块套公式。
- 典型：[[aₙ…bₙ],[a₁…b₁],[c₁…d₁],[cₙ…dₙ]] 型——先列换序成四块 2×2 对角块。

### 子类型 4：反对称行列式
- 特征：奇数阶反对称 ⇒ 0；偶数阶（如 4 阶）求 det。
- 手段：利用"反对称 + 块结构"消元（或直接展开）；结论是某个多项式的平方（Pfaffian）。

### 子类型 5：幂零 + 可交换
- 特征：AB = BA 且 A 幂零（Aⁿ = 0），证 det(A + B) = det B。
- 手段：B 可逆时 (A + B) = B(I + B⁻¹A)，且 B⁻¹A 幂零（可交换保证幂零保持）→ I + N 的特征值全 1 → det = 1；B 不可逆时用连续性/多项式论证（det(B + tA)）。

### 子类型 6：分块乘法/乘积公式
- 特征：行列式是两块矩阵之积的结构（如 C = AB 的块表示）。
- 手段：把乘积写成分块矩阵的"子式"关系，套 det(AB) = det A det B 或 Sylvester 恒等式。

## SOP（标准解题流程）

1. **识别可逆块**：哪个块可逆就用哪个方向消（A 可逆 → 消 C 行；D 可逆 → 消 B 列）。
2. **块消元**：M → [[A, B], [0, D − CA⁻¹B]]（左乘 [[I,0],[−CA⁻¹,I]]）；等价写法 det M = det A · det(Schur 补)。
3. **分块三角**：零块在哪一目了然，直接分解乘积。
4. **换序**：块行列交换记录符号；2n 角块结构 → 对角化。
5. **反对称/幂零**：套专用结论（奇阶反对称 = 0；幂零可交换 = det B）。
6. **验证**：小阶（2×2 块、数值）展开核对；Schur 补计算后代入验等。

## 共性规律

- **Schur 公式 = 块级"消元不改变行列式结构"**：与标量行列式的行消元完全平行，只是"1"换成 A⁻¹。
- **可逆块决定消元方向**：A 可逆消下块、D 可逆消右块——优先选计算量小的方向。
- **分块换序记符号**：块行列交换与标量行列式一样计数逆序（每对换一次乘 −1）。
- **一切 2n 阶"角块"结构 = 换序 + 分块三角**：先找对角化机会，再套公式。
- **幂零可交换是"微扰不变"型结论**：det(A + B) 不随幂零部分变化——本质是特征值论证。

## 难度升级路径

- L1 数值块矩阵套 Schur → L2 证明 Schur 公式（块消元）→ L3 2n 阶角块/准对角化（含符号）→ L4 反对称、幂零可交换的专用结论 → L5 与行列式乘积公式、Sylvester 恒等式、矩阵求逆引理（Woodbury）联合，用于数值线性代数/组合计数。
- **升级触发条件**：块分布在对角外（角块、反三角）；涉及反对称/幂零特殊假设；题目要求证明恒等式而非计算。

## 启发层

- **直觉**：Schur 补是"把块 A 消掉后剩下的有效部分"——行列式 = 已消块的信息量 × 剩余信息量。
- **误区**：A 必须可逆才能用该方向 Schur（不可逆时换 D 或先扰动）；块换序的符号漏计；块三角的 det = 块行列式之积无条件成立（含任意阶小块）。
- **Schur 补公式的块布局**：$\det\begin{pmatrix}P&Q\\R&S\end{pmatrix}=\det S\cdot\det(P-QS^{-1}R)$（右下块可逆）。$Q,R$ 位置互换会得到错误的结构（公式会变成 $\det(P-RS^{-1}Q)$ 型）——写公式前先标出"右下块是哪个"。
- **谱外平移的推导顺序**：从 $(\lambda I-A)M=M(\lambda I-B)$ 推出 $(\lambda I-A)^{-1}M=M(\lambda I-B)^{-1}$ 要"先左乘后右乘"：$( \lambda I-A)^{-1}\cdot M(\lambda I-B)^{-1}$——次序颠倒会得到 $( \lambda I-B)^{-1}$ 与 $M$ 在错误一侧相乘。
- **"无限多个 $\lambda$ 上相等 ⟹ 多项式恒等"**：特征值集合有限，谱外是无限集——这一步写出来才完整，否则"处处相等"无根据。
- **迹的循环性只整体循环**：$\operatorname{tr}(T^k)$ 的循环只允许把首因子移到末位，不允许交换中间相邻因子——$n\ge3$ 时 $\operatorname{tr}(ABC)\ne\operatorname{tr}(ACB)$ 一般成立，展开幂迹时逐项核对。
- **检验**：2×2 块数值例子核对公式；奇阶反对称验证为零；幂零可交换用小例（A = [[0,1],[0,0]]）核对。
- **策略**：先找"哪块可逆、消哪块"；看到四个角有块先想换序；看到反对称先想阶数奇偶；看到 AB = BA + 幂零直接搬结论。

### 匹配例题

**例题（交结条件下的行列式恒等式）**：设 $A,B$ 是 $n$ 阶方阵，有相同的特征多项式 $\chi_A(\lambda)=\chi_B(\lambda)$，且 $AM=MB$（$M$ 为 $n$ 阶方阵，不必可逆）。证明：对任意 $n$ 阶方阵 $X$，
$$\det(A-MX)=\det(B-XM).$$

**解答**：
1. **平移交结**：由 $AM=MB$ 得 $(\lambda I-A)M=M(\lambda I-B)$（$\lambda$ 项两边同加 $\lambda M$，恰好相消——这就是"谱外平移"优于"扰动 $M$"的原因）。
2. **可逆时平凡**：若 $M$ 可逆，$A=MBM^{-1}$，故 $A-MX=M(B-XM)M^{-1}$，两边取行列式即得。真正的困难在 $M$ 奇异。
3. **谱外恒等**：取 $\lambda\notin\sigma(A)\cup\sigma(B)$（两特征集有限，剩余为无限集）。由第 1 步 $(\lambda I-A)^{-1}M=M(\lambda I-B)^{-1}$。记 $T=(\lambda I-A)^{-1}MX$，$S=(\lambda I-B)^{-1}XM$，则对一切 $k\ge1$，
$$\operatorname{tr}(T^k)=\operatorname{tr}\big((M(\lambda I-B)^{-1}X)^k\big)=\operatorname{tr}\big(((\lambda I-B)^{-1}XM)^k\big)=\operatorname{tr}(S^k),$$
其中第二步用迹的循环性。由 Newton 恒等式，$\det(I-T)$ 只依赖 $\operatorname{tr}(T),\dots,\operatorname{tr}(T^n)$，故 $\det(I-T)=\det(I-S)$。
4. **拼合与延拓**：$\det(\lambda I-A-MX)=\det(\lambda I-A)\cdot\det(I-T)$，$\det(\lambda I-B-XM)=\det(\lambda I-B)\cdot\det(I-S)$；又 $\chi_A=\chi_B$ 给出 $\det(\lambda I-A)=\det(\lambda I-B)$。于是两者在谱外一切 $\lambda$ 上相等；两边都是 $\lambda$ 的多项式，故处处相等。取 $\lambda=0$ 并同乘 $(-1)^n$：
$$\det(A-MX)=\det(B-XM).\quad\square$$
5. **检验**：$A=\mathrm{diag}(1,2)$，$B=\mathrm{diag}(2,1)$，$M=\begin{pmatrix}0&1\\1&0\end{pmatrix}$（$AM=MB$ ✓，$M$ 可逆），$X=\mathrm{diag}(0,1)$：$\det(A-MX)=\det\begin{pmatrix}1&-1\\0&2\end{pmatrix}=2=\det\begin{pmatrix}2&0\\-1&1\end{pmatrix}=\det(B-XM)$ ✓。奇异 $M$ 例：$A=B=\begin{pmatrix}0&1\\0&0\end{pmatrix}$，$M=\begin{pmatrix}1&1\\0&1\end{pmatrix}$（与 $A$ 交换 ✓），$X=\begin{pmatrix}0&0\\1&0\end{pmatrix}$：$\det(A-MX)=\det\begin{pmatrix}-1&1\\-1&0\end{pmatrix}=1=\det\begin{pmatrix}0&1\\-1&-1\end{pmatrix}=\det(A-XM)$ ✓。

### 报错纠错

- **错误表现 1**：扰动法——把 $M$ 换成 $M+\varepsilon I$ 想先处理奇异情形：$(A+\varepsilon I)(M+\varepsilon I)\ne(M+\varepsilon I)(B+\varepsilon I)$（相差 $\varepsilon(A-B)$，仅当 $A=B$ 时相等）。**根因**：平移落在 $A,B$ 两侧（$A+\varepsilon I$ 与 $B+\varepsilon I$）而不是落在交结式两侧的 $M$ 上，结构条件被破坏。**修正方向**：改在"特征多项式层面"平移（第 1、3 步的 $\lambda I-A$、$\lambda I-B$），那里 $\lambda M$ 两边同加自然相消，不破坏 $AM=MB$。
- **错误表现 2**：对可逆 $M$ 写 $\det(A-MX)=\det(M)\det(M^{-1}A-X)$ 后，把 $\det(M^{-1}A-X)$ 与 $\det(BM^{-1}-X)$ 当不相等而否定结论——事实上 $M$ 可逆时 $M^{-1}A=BM^{-1}$（由 $A=MBM^{-1}$），两者恒等；且因子 $\det M$ 不可丢。例：$A=\mathrm{diag}(1,2)$，$B=\mathrm{diag}(2,1)$，$M=\begin{pmatrix}0&1\\1&0\end{pmatrix}$，$X=\mathrm{diag}(0,1)$：$M^{-1}A-X=\begin{pmatrix}0&2\\1&-1\end{pmatrix}$，$\det=-2$，$\det(A-MX)=(-1)(-2)=2$ ✓。**根因**：公式推导中少乘 $\det M$（$M$ 是交换阵时 $\det M=-1$，符号全反）。**修正方向**：每次从 $A-MX$ 提 $M$ 时同时写出 $\det M$ 因子。
- **错误表现 3**：丢前提——不使用 $\chi_A=\chi_B$ 就断言结论。前提缺失时结论不成立：$A=\begin{pmatrix}2&1\\0&0\end{pmatrix}$，$B=\begin{pmatrix}2&0\\0&3\end{pmatrix}$，$M=\begin{pmatrix}1&0\\0&0\end{pmatrix}$，$X=\begin{pmatrix}0&0\\0&1\end{pmatrix}$：$AM=MB=\begin{pmatrix}2&0\\0&0\end{pmatrix}$ ✓，但 $\det(A-MX)=0\ne6=\det(B-XM)$（$\chi_A=\lambda(\lambda-2)\ne\chi_B=(\lambda-2)(\lambda-3)$）。**根因**：把"交结"当成充分条件。**修正方向**：先核对两特征多项式，再套本定理。
