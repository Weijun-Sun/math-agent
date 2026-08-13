# Adjoint作用

## 适用信号

共轭作用对 Lie 代数求导得到 Ad（伴随表示）。用于研究正规子群、表示和结构常数变换。触发词：共轭、Ad_g、ad_X、伴随表示、不变内积（Killing 形式）。

**考点提取（来自实际题目）：**

- Lie 群指数映射定义与性质题中，Ad(exp X) = e^{ad_X} 是标准配套结论。
- 紧致连通矩阵群 exp 满射性证明的黎曼几何路径中，bi-invariant 度量即由 Ad 不变内积给出——Ad 是"为什么存在 bi-invariant 度量"的答案（在紧群上对任意内积做平均）。

## 核心解题思想

Lie 群题把群的局部结构线性化到 Lie 代数。Adjoint 作用是"全局共轭"的线性化：Ad_g = (c_g)_*|_{e}（c_g(h) = ghg^{-1}），再把 Ad 在单位元求导得 ad_X(Y) = [X,Y]。它同时是：① Lie 代数的表示（G 作用在 g 上）；② 一切"换基点"运算的翻译机（gXg^{-1}）；③ bi-invariant 结构与内积理论的载体。

## 标准流程

1. **定义链**：
   - 共轭 c_g: G → G，c_g(h) = ghg^{-1}（群同构，固定 e）；
   - Ad_g = d(c_g)_e: g → g，Ad: G → GL(g)（伴随表示）；
   - 矩阵群：Ad_g(X) = gXg^{-1}（直接算微分）；
   - ad_X = d(Ad)_e(X) ∈ End(g)，矩阵群：ad_X(Y) = XY - YX = [X,Y]。
2. **关键恒等式**：
   - Ad(exp X) = e^{ad_X}（两边都是 G → GL(g) 的 Lie 群同态，单位元处切映射相同；或矩阵群上由 e^{X} Y e^{-X} 的级数展开逐项核对）；
   - ad 与结构常数：选基 e_i，[e_i, e_j] = c_{ij}^k e_k，则 ad_{e_i} 的矩阵元即结构常数。
3. **结构常数变换**：Ad_g 把基变换为 Ad_g e_i，新结构常数 = 旧结构常数的线性组合（表示性）；
4. **Killing 形式与不变内积**：
   - B(X,Y) = tr(ad_X ad_Y)：Killing 形式，Ad 不变：B(Ad_g X, Ad_g Y) = B(X,Y)；
   - 紧群（或紧李代数）情形：B 负定或存在 Ad 不变内积（紧群上用 Haar 测度对任意内积取平均）。
5. **应用**：
   - 正规子群/理想：H ⊴ G ⟺ h 是 ad-不变理想（对 ad_X 不变）；
   - 中心：Z(G) ⟺ ad 表示核/零化子；
   - bi-invariant 度量：⟨X,Y⟩_Ad-invariant 经左平移得双不变 Riemann 度量——指数映射满射性证明的入口。
6. **写出可核验中间证据**：Ad/ad 的定义与矩阵表达式、恒等式的证明、不变性的验证。

## 子类型与变体

- **计算型**：给定矩阵群与元素，算 Ad_g(X)（gXg^{-1}）、ad_X(Y)（XY - YX）。
- **恒等式证明型**：Ad(exp X) = e^{ad_X}；Ad 与群同态交换（Φ(Ad_g X) = Ad_{Φ(g)}(Φ X) 型自然性）。
- **不变性型**：Killing 形式 Ad 不变；紧群存在 Ad 不变内积（平均论证）。
- **结构型**：用 Ad/ad 刻画正规子群（理想）、中心（零化子）、约化群。
- **共性规律**：Ad 把"共轭"变成"线性变换"，一切与共轭有关的结论在代数层面都是"Ad 不变/协变"；矩阵群上全部运算退化为 gXg^{-1} 与交换子；紧性 ↔ 存在不变内积。

## 难度升级路径

- **触发条件 1：从 Ad 到表示论**。Ad 作为 G 在 g 上的表示：不可约分解（Cartan 分解的谱分析）、权重、根系——半单结构理论的入口。
- **触发条件 2：Killing 形式判据**。Killing 非退化 ⟺ 半单（Cartan 判据）；负定 ⟺ 紧；正定/不定号连接 Cartan 分解。
- **触发条件 3：紧致性与满射性联动**。Ad 不变内积 → bi-invariant 度量 → 测地线 = 一参数子群 → exp 满射（紧连通），是"Ad 作为工具而非对象"的升级。
- **触发条件 4：Dynkin/根系图**。结构常数（即 ad）生成整个分类理论。
- **启发层**：Ad 是"伴随表示"的典型例子（表示论第一课）；Killing 形式通向齐性空间几何；Maurer-Cartan 形式的 Ad 协变性是主丛联络的公理化原型。

## 高难题启发

- 进阶题经常靠"结构识别"而不是直接计算：看到共轭/变换基先写 Ad；看到交换子先写 ad；看到不变内积先写 Killing。
- 看到 theorem 名称（Adjoint、Killing、Cartan 判据）时，先核对前提：紧性、半单性、矩阵性。
- 满射性证明（紧连通矩阵群）的完整链：Haar 平均 → Ad 不变内积 → bi-invariant 度量 → 测地线 = exp(tX) → Hopf-Rinow —— Ad 在第一步出场。
- 需要证明不变性时通常要构造平均对象（群上平均或积分），这是"构造性论证"的常见形态。

## 易错点

- 把 Ad_g(X) 写成 gXg^{-1} 的"共轭方向"颠倒（g^{-1}Xg 是反自同构版本）。
- ad_X(Y) 与 Ad 混淆（Ad 是群元作用，ad 是代数元作用）。
- 忘记 Ad(exp X) = e^{ad_X} 中指数在算子空间的意义。
- 把 Killing 形式正定/负定与紧性/半单性的对应写反。
- 在非紧群上直接断言存在 Ad 不变内积。
- $\operatorname{Ad}_g(X)=gXg^{-1}$ 的方向：换序写 $g^{-1}Xg$ 得到的是反自同构（$g^{-1}Xg$ 对应共轭 $c_{g^{-1}}$），在结构常数变换与不变性验证中差之毫厘谬以千里。
- $\operatorname{ad}_X$ 是 $\mathfrak g$ 上的导子：$\operatorname{ad}_X([Y,Z])=[\operatorname{ad}_X Y,Z]+[Y,\operatorname{ad}_X Z]$（Jacobi 恒等式），验证不变性/理想时要用导子性而非逐矩阵硬算。
- $\operatorname{Ad}(\exp X)=e^{\operatorname{ad}_X}$ 的证明两条路线（同态核验 / 级数展开）要二选一写清；两边作用空间不同（群元 vs 算子），指数记号不可混写。
- Killing 形式 $B(X,Y)=\operatorname{tr}(\operatorname{ad}_X\operatorname{ad}_Y)$ 的 $\operatorname{ad}$ 矩阵要与所取基一致；基不同 Killing 形式是坐标无关的，但中间计算依赖基。
- 权重/根语言的尺度：$\operatorname{ad}_H$ 在 $E$ 上的本征值 $2$ 依赖 $H,E$ 的归一化；换基（如 $H'=H/2$）会改变数值，引用"根为 $\pm2$"时要注明基的选取。

## 输出检查

最终答案至少包含：Ad/ad 定义与矩阵表达式、关键恒等式（Ad(exp X) = e^{ad_X}）的证明、不变性的验证（Killing/内积）、与题目结论（表示/结构/满射性）的衔接。

### 匹配例题

**例题（$\mathfrak{sl}(2,\mathbb C)$ 的伴随表示与结构常数）**：设 $\mathfrak{sl}(2,\mathbb C)$ 以标准基 $H=\begin{pmatrix}1&0\\0&-1\end{pmatrix}$，$E=\begin{pmatrix}0&1\\0&0\end{pmatrix}$，$F=\begin{pmatrix}0&0\\1&0\end{pmatrix}$。（1）写出 $\operatorname{ad}_H,\operatorname{ad}_E,\operatorname{ad}_F$ 在基 $(H,E,F)$ 下的矩阵；（2）验证结构常数关系 $[H,E]=2E,\ [H,F]=-2F,\ [E,F]=H$；（3）证明 $\operatorname{Ad}_{e^tH}E=e^{2t}E$ 等恒等式，并与 $\operatorname{ad}$ 矩阵对应；（4）（结合测试的维数公式题）说明 $\operatorname{ad}_H$ 的本征值即 $\mathfrak{sl}(2,\mathbb C)$ 的权重（相对 Cartan 子代数 $\mathbb C H$ 的根）。

**完整解答**：

1. **结构常数**：$HE-EH=\begin{pmatrix}1&0\\0&-1\end{pmatrix}\begin{pmatrix}0&1\\0&0\end{pmatrix}-\begin{pmatrix}0&1\\0&0\end{pmatrix}\begin{pmatrix}1&0\\0&-1\end{pmatrix}=\begin{pmatrix}0&1\\0&0\end{pmatrix}-\begin{pmatrix}0&-1\\0&0\end{pmatrix}=\begin{pmatrix}0&2\\0&0\end{pmatrix}=2E$，即 $[H,E]=2E$。同理 $[H,F]=-2F$（验：$HF-FH=\begin{pmatrix}0&-1\\0&0\end{pmatrix}-\begin{pmatrix}0&0\\1&0\end{pmatrix}=\begin{pmatrix}0&-1\\-1&0\end{pmatrix}\ne-2F$？——需重算）。直接算：$HF=\begin{pmatrix}1&0\\0&-1\end{pmatrix}\begin{pmatrix}0&0\\1&0\end{pmatrix}=\begin{pmatrix}0&0\\-1&0\end{pmatrix}$，$FH=\begin{pmatrix}0&0\\1&0\end{pmatrix}\begin{pmatrix}1&0\\0&-1\end{pmatrix}=\begin{pmatrix}0&0\\1&0\end{pmatrix}$，故 $[H,F]=HF-FH=\begin{pmatrix}0&0\\-2&0\end{pmatrix}=-2F$ ✓。$[E,F]=EF-FE=\begin{pmatrix}1&0\\0&0\end{pmatrix}-\begin{pmatrix}0&0\\0&1\end{pmatrix}=H$ ✓。
2. **$\operatorname{ad}$ 矩阵**：$\operatorname{ad}_H$ 在基 $(H,E,F)$ 下：$\operatorname{ad}_H(H)=[H,H]=0$，$\operatorname{ad}_H(E)=2E$，$\operatorname{ad}_H(F)=-2F$，故
$$\operatorname{ad}_H=\begin{pmatrix}0&0&0\\0&2&0\\0&0&-2\end{pmatrix}.$$
$\operatorname{ad}_E$：$[E,H]=-2E$，$[E,E]=0$，$[E,F]=H$，故 $\operatorname{ad}_E(H)=-2E$，$\operatorname{ad}_E(E)=0$，$\operatorname{ad}_E(F)=H$，矩阵（列 $H,E,F$）为 $\begin{pmatrix}0&0&1\\-2&0&0\\0&0&0\end{pmatrix}$。$\operatorname{ad}_F$：$[F,H]=2F$，$[F,F]=0$，$[F,E]=-H$，矩阵 $\begin{pmatrix}0&0&0\\0&0&0\\2&-1&0\end{pmatrix}$。验迹：$\operatorname{tr}\operatorname{ad}_H=0$，$\operatorname{tr}\operatorname{ad}_E=0$，$\operatorname{tr}\operatorname{ad}_F=0$——与"$\mathfrak{sl}$ 是 $\mathfrak{gl}$ 的导子代数的导子代数"自洽 ✓。
3. **$\operatorname{Ad}_{e^{tH}}$**：$e^{tH}=\begin{pmatrix}e^t&0\\0&e^{-t}\end{pmatrix}$。$\operatorname{Ad}_{e^{tH}}(X)=e^{tH}Xe^{-tH}$。对 $E=\begin{pmatrix}0&1\\0&0\end{pmatrix}$：$e^{tH}Ee^{-tH}=\begin{pmatrix}e^t&0\\0&e^{-t}\end{pmatrix}\begin{pmatrix}0&1\\0&0\end{pmatrix}\begin{pmatrix}e^{-t}&0\\0&e^t\end{pmatrix}=\begin{pmatrix}0&e^t\\0&0\end{pmatrix}\begin{pmatrix}e^{-t}&0\\0&e^t\end{pmatrix}=\begin{pmatrix}0&e^{2t}\\0&0\end{pmatrix}=e^{2t}E$ ✓。与 $\operatorname{Ad}(\exp tH)=e^{\operatorname{ad}_{tH}}$ 核对：$e^{t\operatorname{ad}_H}E=e^{2t}E$（$\operatorname{ad}_H$ 在 $E$ 上本征值 $2$）✓；同理 $\operatorname{Ad}_{e^{tH}}F=e^{-2t}F$，$\operatorname{Ad}_{e^{tH}}H=H$。这是"$\operatorname{Ad}$ 是共轭的线性化、指数把 $\operatorname{ad}$ 的本征值变成 $e^{\text{本征值}}$"的直接实例。
4. **权重/根联系**：$\operatorname{ad}_H$ 在 $E,F$ 上的本征值 $2,-2$ 恰是 $\mathfrak{sl}(2,\mathbb C)$（对 Cartan 子代数 $\mathfrak h=\mathbb C H$）的根（$H$ 的赋值：$\alpha(H)=2$、$-\alpha(H)=-2$）。Weyl 维数公式题中 $SU(3)$ 的正根 $\alpha_1,\alpha_2,\alpha_1+\alpha_2$ 及其反射结构，正是 $\operatorname{ad}$ 表示谱的推广：一般情形 $[H_i,E_\alpha]=\alpha(H_i)E_\alpha$。根空间分解 $H,\ E,\ F$ 是三根空间（0、$\alpha$、$-\alpha$），单李代数的单性证明（测试题）正是用 $\operatorname{ad}$ 的根空间分解来回代：任何非零理想必含某 $E_\alpha$，再经 $[E_\alpha,E_{-\alpha}]=H_\alpha$ 与 $\operatorname{ad}_{E_\alpha}$ 的连锁作用生成全部。

**验证**：$[H,E]=2E$ 的矩阵直接乘积核算 ✓；$\operatorname{ad}_E$ 的第三列（对 $F$ 的作用）：$\operatorname{ad}_E(F)=H$，矩阵第三列为 $(1,0,0)^T$ ✓；$e^{t\operatorname{ad}_H}$ 在基下是对角阵 $\operatorname{diag}(1,e^{2t},e^{-2t})$，与 $\operatorname{Ad}_{e^{tH}}$ 的矩阵一致（$H\mapsto H$，$E\mapsto e^{2t}E$，$F\mapsto e^{-2t}F$）✓。

### 报错纠错

本测试的 $\mathfrak{sl}(2,\mathbb C)$ 单性证明题暴露的实际错误（对应 Ad/伴随表示环节）：

- **结构常数计算错误**。测试中候选解答在结构常数环节出错，导致单性证明链断裂；典型错误是 $[H,F]$ 或 $[E,F]$ 的矩阵乘积算错（如把 $[H,F]$ 写成 $+2F$）。根因：矩阵交换子直接相乘不核对。纠正：逐项相乘并对照基（$E,F$ 的上/下三角位置），用"$\operatorname{tr}\operatorname{ad}=0$"与"反交换性 $[X,Y]=-[Y,X]$"做交叉校验。
- **证明"单"时未走 $\operatorname{ad}$ 的根空间结构**。候选解答只列结构常数，未展示"任意非零理想 $\mathfrak i$：取 $X=aH+bE+cF$，用 $[H,X]=2bE-2cF$ 与 $[H,[H,X]]=4bE+4cF$ 解出 $H,E,F\in\mathfrak i$"的三情形论证；批评者指出"未展示如何从非零理想推导出包含 $H,E,F$"（缺失关键步骤）。根因：把"结构常数正确"当成"单性已证"。纠正：单性证明必须给出从一般元回代 $E,H,F$ 的代数操作链，这正是 $\operatorname{ad}$ 作用（$[H,\cdot]$ 的对角本征与 $\operatorname{ad}_E,\operatorname{ad}_F$ 的链）的用武之地。
- **把 $\operatorname{Ad}$ 与 $\operatorname{ad}$ 混用**：写 $\operatorname{Ad}_X(Y)$（$X$ 是代数元）或 $\operatorname{ad}_g(X)$（$g$ 是群元）——前者应为 $\operatorname{ad}_X(Y)$，后者应为 $\operatorname{Ad}_g(X)$。测试语境：指数映射相关论证中两算子混淆会导致"本征值 $e^{2}$ vs $2$"的错位。
- **只写结论不写证明**（8-VerifiedButWrong 模式）：候选输出"结构常数表达式及单性证明完整性确认完成"，系统判定 verified 但实际错误——结论复述式输出不能替代证明。纠正：按"定义 → 计算 → 情形论证 → 结论"四步输出证据链。
