# Liouville体积保持

## 适用信号

- 证明 Hamilton 流保持相空间体积（Liouville 测度 dqwedge dp），或一般系统"体积是否保持"的判定。
- 题目要求用散度为零论证：∇·(dot q,dot p)=0。
- 考点提取：散度计算、速度场 V=(∂ H/∂ p,-∂ H/∂ q) 的 V=0、辛形式保持 L_{X_H}ω=0 蕴含体积形式 ω^n/n! 保持、流映射 Jacobian 的 Liouville 公式、非 Hamilton 系统散度非零时的扩张/收缩。

## 核心解题思想

Liouville 定理（体积保持）有三个等价入口，选最省力的：

1. **散度为零**：V=sum_i(frac{∂ dot q_i}{∂ q_i}+frac{∂ dot p_i}{∂ p_i})=sum_i(frac{∂^2 H}{∂ q_i∂ p_i}-frac{∂^2 H}{∂ p_i∂ q_i})=0——二阶混合偏导相等，逐项相消。散度为零 ⟺ 体积流不可压缩。
2. **辛形式保持**：L_{X_H}ω=0（Cartan 公式：L_{X_H}ω=d(iota_{X_H}ω)=d(-dH)=0），从而体积形式 ω^n/n! 沿流不变。
3. **Liouville 公式**：流映射 Jacobian 满足 frac{d}{dt}det Dvarphi_t=V·det Dvarphi_t，由散度为零得 det Dvarphi_t≡ 1。

共性规律："证明流保某测度"的统一动作是**先算速度场散度**：散度为零 ⟹ 体积保持；散度非零 ⟹ 体积指数扩张/收缩（det Dvarphi_t=e^{t,V}）。散度的符号语言与平面系统的 Bendixson-Dulac 判据共享（闭轨不存在性）。

## 标准流程

1. 写出速度场 V(q,p)=(dot q,dot p)=(∂ H/∂ p,,-∂ H/∂ q)。
2. 计算散度：V=sum_i(∂^2H/∂ q_i∂ p_i-∂^2H/∂ p_i∂ q_i)；由 H∈ C^2（混合偏导相等）得 V=0。
3. 结论（散度版本）：Liouville 测度 dq_1⋯ dq_n dp_1⋯ dp_n 沿流不变：μ(varphi_t(A))=μ(A)。
4. 若用辛版本：iota_{X_H}ω=-dH，L_{X_H}ω=diota_{X_H}ω=0，体积形式保持。
5. 若题目给一般（非 Hamilton）系统：算 V 的符号，写体积变化率（det Dvarphi_t=e^{t,V} 型），或用于 Bendixson-Dulac 无闭轨判定。
6. 若为遍历理论铺垫：明确写"T_t 保测（μ(varphi_t^{-1}A)=μ(A)）"，为 Birkhoff/Poincaré 返回定理提供前提。

## 子类型与变体

- 非 Hamilton 保测：一般流（如可测变换）体积保持但无辛结构——用 Jacobian 直接验证。
- 离散映射：面积保持映射 det Df=± 1（如标准映射、双曲环面自同构）。
- 带耗散：V<0 时体积收缩（吸引子方向），>0 时膨胀（排斥子方向）；与稳定/不稳定流形配合。
- 有界能量面上的归一化：若能量面 H=E 紧且流保体积，可在其上诱导有限不变测度，供遍历定理使用。

## 高难题启发

- "证明 Liouville 定理"只需两行：Hamilton 方程 + 混合偏导相消；先写散度再下结论。
- 若题目给一般系统，把 V 的定号当作核心信息：定号非零 ⟹ 无闭轨（Dulac/Bendixson），这正是平面极限环问题的入口。
- 辛版本适合抽象流形题目：L_{X_H}ω=0 是内蕴表述，不依赖坐标。
- 有界能量面 + 体积保持 ⟹ 可归一化为概率测度，之后 Birkhoff 定理可直接用。

## 难度升级路径

- 第 1 级：具体 Hamilton 函数算散度、证体积保持。
- 第 2 级：用辛形式/流映射 Jacobian 给出内蕴或定量版本（det Dvarphi_t=1）。
- 第 3 级：触发条件——题目出现"非 Hamilton 系统""面积保持映射""耗散系统的体积变化率"，需要 Jacobian 计算或散度符号分析。
- 第 4 级：与遍历理论组合（Poincaré 返回定理、能量面遍历性）、辛流形上的几何测度（Gromov 型体积不变量）。

## 易错点

- 散度必须对 (q,p) 全部 2n 个变量取：只对 q 或只对 p 求会得错号。
- Hamilton 方程方向写反（p 前负号）则散度不为零。
- 混淆 Liouville 体积保持定理与 Liouville-Arnold 可积性定理。
- Jacobian 论证中 det Dvarphi_t 在 t=0 处为 1，随时间导数为 V（不要忘记初始条件）。
- 有界性前提：体积有限才能归一化（无限体积时遍历定理需要 σ-有限处理）。
- 散度必须对 $(q,p)$ 全部 $2n$ 个变量取：只对 $q$ 或只对 $p$ 求会得错号。
- Hamilton 方程方向写反（$p$ 前负号）则散度不为零，体积保持失效——先用 $\dot H=0$ 自检符号。
- Jacobian 论证要写初始条件 $\det D\varphi_0=1$，其导数为散度乘自身。
- 体积有限才能归一化：无限体积时遍历定理需 $\sigma$-有限处理。
- 混淆 Liouville 体积保持与 Liouville–Arnold 可积性：同姓不同定理。

## 输出检查

最终答案至少包含：速度场与散度的逐项计算（混合偏导相消）、体积保持结论（μ(varphi_t(A))=μ(A) 或 Jacobian 恒等）、所用版本（散度/辛/流映射）的说明，及若有后续用途（返回定理/遍历）的接口说明。

### 匹配例题

**题目**：设 $H(q,p)=\dfrac{p^2}{2}+\dfrac{q^4}{4}$（四次势能谐振子）。验证 Hamilton 流保持相空间 Liouville 测度，并计算流映射的 Jacobian。

**完整解答**：

第 1 步（速度场）：$\dot q=H_p=p$，$\dot p=-H_q=-q^3$，故 $V(q,p)=(p,-q^3)$。

第 2 步（散度为零）：$\nabla\cdot V=\dfrac{\partial p}{\partial q}+\dfrac{\partial(-q^3)}{\partial p}=0+0=0$。更一般地，对任意 $H\in C^2$：

$$\nabla\cdot(\dot q,\dot p)=\frac{\partial^2 H}{\partial q\partial p}-\frac{\partial^2 H}{\partial p\partial q}=0,$$

混合偏导相等逐项相消——这是散度路线的一般结论。

第 3 步（体积保持）：由散度为零，Liouville 公式给出

$$\frac{d}{dt}\det D\varphi_t=\nabla\cdot V\cdot\det D\varphi_t=0,\qquad \det D\varphi_0=1,$$

故 $\det D\varphi_t\equiv 1$，即 $\mu(\varphi_t(A))=\mu(A)$ 对任意可测集 $A$。

第 4 步（辛版本核对）：标准辛形式 $\omega=dp\wedge dq$，$\iota_{X_H}\omega=-dH$，Cartan 公式：

$$L_{X_H}\omega=d(\iota_{X_H}\omega)=d(-dH)=0,$$

故 $\omega$（从而体积形式 $\omega^n/n!$）沿流不变——内蕴表述与散度计算一致。

第 5 步（验证）：(a) 混合偏导相消逐项核对；(b) $\det D\varphi_0=1$ 初始条件核对；(c) 用具体轨道验证：$\varphi_t$ 在能量面 $H=E$ 上保持 $q^4/2+p^2=2E$ 型不变量，测度保持自洽。

### 报错纠错

1. **错误**：只对部分变量求散度——测试中分段函数/分变量计算里漏掉某支或某变量的贡献导致结果错误；散度语境对应"只对 $q$ 或只对 $p$ 求导"。
   **根因**：散度必须对 $(q,p)$ 全部 $2n$ 个变量取，漏项即错号。
   **纠正**：写成 $\nabla\cdot V=\sum_i(\partial\dot q_i/\partial q_i+\partial\dot p_i/\partial p_i)$ 逐项列出再相消。

2. **错误**：把特例推导当一般结论——测试中一般参数题仅在特殊取值下验证（如把某支斜率在 $c=1/2$ 时的值当一般公式），导致归纳基础不成立。
   **根因**：参数依赖表达式未保留符号。
   **纠正**：散度/混合偏导计算保留一般 $H$ 或一般参数符号；特殊取值仅作验算。

3. **错误**：结论重述当证明——测试中证明类题多次仅输出结论句而无推导过程。
   **根因**：把断言当证明。
   **纠正**：交付链为：速度场 → 散度逐项计算（混合偏导相消）→ 体积保持结论 → 所用版本（散度/辛/Jacobian）说明。
