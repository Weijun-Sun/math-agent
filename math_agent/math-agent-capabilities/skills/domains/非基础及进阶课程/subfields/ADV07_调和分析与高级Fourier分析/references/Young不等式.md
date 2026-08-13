# Young不等式

## 适用信号

- 卷积的 Young 不等式：f∈ L^p(ℝ^n)、g∈ L^q(ℝ^n)、frac1p+frac1q=1+frac1r ⟹ |f*g|_rle|f|_p|g|_q。
- 特殊情形 (1,p,p) 用 Minkowski 积分不等式；证明或应用；最优常数与光滑化估计。
- 考点提取：指数条件 1/p+1/q=1+1/r、三次 Hölder 拆分法、L^1 因子版本（Minkowski）、r=∞ 的连续版本、与 Riesz-Thorin 插值的关系、最优常数 C_{p,q}le 1（等号由高斯型渐近）。

## 核心解题思想

Young 卷积不等式是卷积分析的基石，两条证明路线：

1. **三次 Hölder 拆分**（1<p,q<∞ 的一般情形）：把 |f(x-y)g(y)| 写成三个因子的乘积，指数设计为 p,q,r 的共轭组合。标准拆分：设 1/p'=1-1/p、1/q'=1-1/q（共轭指数），利用 1/p+1/q+1/γ=1（γ 由 r 决定：1/γ=1-1/r）：
   |f(x-y)g(y)|=(|f(x-y)|^p|g(y)|^q)·|f(x-y)|^{a}·|g(y)|^{b},
   其中 a,b 按 Hölder 把三因子配给指数 r,;?,?——最终对每个 x 用 Hölder，再对 x 积分并用 Fubini/平移不变性收尾。
2. **插值法**：固定 g∈ L^q，算子 T_g:f↦ f*g 是 (1,q) 型与 (p',∞) 型（1/p+1/q=1+1/r 时 r 由端点决定）——用 Riesz-Thorin 或直接层分解得全部 r。

特殊情形 (1,p,p)：|f*g|_ple|f|_1|g|_p 由 Minkowski 积分不等式一步完成（见 Lp 卷积估计条目）。常数：|f*g|_rle|f|_p|g|_q 的最优常数 le 1（r=1 时恰好为 1；等号在极限意义下由高斯函数达到）。

共性规律：Young 题的固定开头是**先验指数**（1/p+1/q=1+1/r）；(1,p,p) 走 Minkowski，其余走三次 Hölder 或插值；r=∞ 情形给出"f∈ L^p,g∈ L^q ⟹ f*g 一致连续且有界"的连续化结论。

## 标准流程

1. 检查指数：1le p,q,rle∞ 且 1/p+1/q=1+1/r；rge 1 才成立（r<1 时结论失败）。
2. 若 p=1（或 q=1）：用 Minkowski 积分不等式直接证（范数移入积分 + 平移不变性）。
3. 一般情形：按 1/p+1/q+1/γ=1 设计三因子拆分 |f(x-y)g(y)|=A(x,y)· B(x,y)· C(x,y)，使对 x 固定时对 y 的积分可用 Hölder 配指数 r 的目标（∫|f(x-y)|^p|g(y)|^q,dy 作为 A 的部分）。
4. 对 x 积分：利用 ∫|f(x-y)|^p dx=|f|_p^p（平移）与 ∫|g(y)|^q dy=|g|_q^q（Fubini）。
5. 或改走插值：验证 T_g 在两个端点上的型，引用 Riesz-Thorin。
6. 特例：r=∞：|f*g|_∞le|f|_p|g|_q（1/p+1/q=1）+ 一致连续性（g 的 L^q 平移连续 + 磨光）。
7. 应用：磨光算子/平滑核的范数估计、正则化论证（f*varphi_ε 的估计）。

## 子类型与变体

- L^1 因子版：(1,p,p)，Minkowski 一步（见 Lp 卷积估计条目）。
- r=∞：卷积的一致连续性与有界性（1/p+1/q=1）。
- 分数次卷积：Riesz 位势 I_α（指数 1/p+1/q=1+α/n 型）——Hardy-Littlewood-Sobolev 不等式是 Young 的"分数次"推广。
- 离散版本：序列空间 ell^p 的卷积不等式（同样的指数条件）。
- 带权/多线性版本：幂权推广与双线性情形。

## 高难题启发

- 指数条件是第一关：1/p+1/q=1+1/r（不是 =1/r）。
- (1,p,p) 永远先试 Minkowski；一般指数再上 Hölder 拆分。
- 拆分的秘诀是"给 A 留 ∫|f|^p|g|^q（对 x 方向），B,C 分别吸收到 p,q 模"。
- 最优常数题（很少）走 r=1 情形的 =1 与高斯渐近极值。

## 难度升级路径

- 第 1 级：检查指数条件并套用不等式（直接代入）。
- 第 2 级：证明 (1,p,p) 版本（Minkowski 完整步骤）或一般版本（三次 Hölder）。
- 第 3 级：触发条件——题目出现"用 Riesz-Thorin 证明 Young""最优常数""r=∞ 连续版本"，需要插值或精细常数处理。
- 第 4 级：Hardy-Littlewood-Sobolev 推广、加权/多线性 Young、与振荡积分衔接。

## 易错点

- 指数条件写成 1/p+1/q=1/r（少 1）。
- p,q,r 含 ∞ 时 Hölder 的退化处理（取上确界路径）。
- r<1 时 Young 不成立（无三角形不等式基础）。
- 拆分时把 ∫|f|^p|g|^q 的指数配错导致 Hölder 无法收敛。
- 忘记平移不变性与 Fubini 的先后顺序（先 Hölder 后积分）。
- $r<1$ 时 Young 不成立（无三角不等式基础）——$r\ge1$ 是硬前提。
- $p,q,r$ 含 $\infty$ 时的退化处理：$r=\infty$ 对应 $1/p+1/q=1$，走 Hölder 直接给出 $|f*g(x)|\le\|f\|_p\|g\|_q$ 点态估计，再加一致连续性（磨光 + 平移连续）。
- 先 Hölder 后积分（换序）的顺序不能倒：先积分再 Hölder 会把 $x,y$ 纠缠在同一个积分里。
- 最优常数问题（$r=1$ 时恰为 $1$，高斯渐近达到）与一般 $r$ 的 $C\le1$：等号不在有限函数上达到，勿断言有限等号。
- 分数次卷积（Riesz 位势）的指数公式 $1/p+1/q=1+\alpha/n$ 与 Young 不同，别混用。

## 输出检查

最终答案至少包含：指数条件验证、证明路线（Minkowski/Hölder/插值）与关键步骤（拆分或端点）、范数不等式与常数、特例（如 r=∞ 连续性）结论、应用（平滑核估计）说明。

### 匹配例题

**题目**：设 $f\in L^p(\mathbb R^n)$，$g\in L^q(\mathbb R^n)$，$\frac1p+\frac1q=1+\frac1r$，$1<p,q<\infty$。证明 Young 卷积不等式 $\|f*g\|_r\le\|f\|_p\|g\|_q$。

**完整解答**：

第 1 步（指数准备）：由 $\frac1p+\frac1q=1+\frac1r$ 得 $\frac1{p'}+\frac1{q'}=1-\frac1r$（$p'=\frac{p}{p-1}$）。构造三因子拆分。取

$$A=|f(x-y)|^p|g(y)|^q,\qquad B=|f(x-y)|^{p(1-\frac1r)},$$

则需 $\frac1r+\frac{p'}{p?}$ 类配比——标准选法是直接给出三指数 $\alpha,\beta,\gamma$ 满足 $\frac1\alpha+\frac1\beta+\frac1\gamma=1$：

$$|f(x-y)g(y)|=\bigl(|f(x-y)|^p|g(y)|^q\bigr)^{1/r}\cdot|f(x-y)|^{p(\frac1p-\frac1r)}\cdot|g(y)|^{q(\frac1q-\frac1r)}.$$

核对指数：$p(\frac1p-\frac1r)=1-\frac pr$ 需为正（即 $r>p$ 侧由对称性处理）；$\frac1\alpha=\frac1r$，$\frac1\beta=1-\frac pr$，$\frac1\gamma=1-\frac qr$，且 $\frac1r+(1-\frac pr)+(1-\frac qr)=2-\frac{p+q}{r}$。由 $1/p+1/q=1+1/r$ 有 $\frac{p+q}{r}=1$，故三指数倒数之和恰为 $1$——Hölder 可用。

第 2 步（固定 $x$ 的 Hölder）：

$$|f*g(x)|\le\int |f(x-y)g(y)|\,dy\le\left(\int|f(x-y)|^p|g(y)|^q\,dy\right)^{1/r}\|f\|_p^{1-\frac pr}\|g\|_q^{1-\frac qr}.$$

第 3 步（对 $x$ 积分）：对两边取 $r$ 次幂并对 $x$ 积分：

$$\int|f*g(x)|^r\,dx\le\|f\|_p^{r-p}\|g\|_q^{r-q}\int\int|f(x-y)|^p|g(y)|^q\,dx\,dy.$$

换序（Fubini）并用平移不变性 $\int|f(x-y)|^p\,dx=\|f\|_p^p$：

$$\int\int|f(x-y)|^p|g(y)|^q\,dx\,dy=\|f\|_p^p\|g\|_q^q.$$

第 4 步（合并）：

$$\|f*g\|_r^r\le\|f\|_p^{r-p}\|g\|_q^{r-q}\cdot\|f\|_p^p\|g\|_q^q=\|f\|_p^r\|g\|_q^r,$$

开 $r$ 次方得 $\|f*g\|_r\le\|f\|_p\|g\|_q$。

第 5 步（验证）：(a) 指数条件 $1/p+1/q=1+1/r$ 在拆分指数倒数之和中的核对；(b) 三个 Hölder 指数均为正的要求（$p,q<r$ 情形由对称拆分另一侧处理，即当 $r$ 小于 $p$ 时把 $B$ 因子给 $g$ 方向）；(c) Fubini 换序与平移不变性的先后核对；(d) 退化为 $(1,p,p)$ 时与 Minkowski 路线的结果一致。

### 报错纠错

1. **错误**：指数条件写成 $\frac1p+\frac1q=\frac1r$（少了 $1$）——正确的 Young 条件是 $\frac1p+\frac1q=1+\frac1r$；写错后拆分指数无法归一到 $\sum\frac1{\text{指数}}=1$。
   **根因**：指数公式机械记忆错误。
   **纠正**：用特例核对：$p=q=2,r=1$ 时 $\frac12+\frac12=1+1$ 成立，而"缺 1"版本给出 $\frac12+\frac12=\frac11$ 恒等式反而恒真——因此用 $(2,2,1)$ 与 $(1,p,p)$ 两例核对公式。

2. **错误**：拆分时把 $\int|f|^p|g|^q$ 的指数配错导致 Hölder 无法收敛（如把 $B$ 因子指数写为 $p/r$ 而不是 $p(\frac1p-\frac1r)=1-\frac pr$）。
   **根因**：三因子拆分的指数配比未按 $\frac1\alpha+\frac1\beta+\frac1\gamma=1$ 自洽设计。
   **纠正**：先写出三个因子的倒数指数并验证求和为 $1$，再动手积分；不满足则重配。

3. **错误**：结论重述当证明——测试中证明类题多次仅输出结论句而无推导/验证过程。
   **根因**：把断言当证明。
   **纠正**：交付链为：指数条件验证 → 三因子拆分（指数自洽）→ 固定 $x$ 的 Hölder → Fubini + 平移不变性 → 合并开方 → 特例对照（$(1,p,p)$ 走 Minkowski）。
