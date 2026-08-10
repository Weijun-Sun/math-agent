# 矩阵指数e^{At}

## 适用信号

- 线性常系数系统 x'=Ax 的求解——矩阵指数 e^{At} 及其计算
- 题目问"e^{At} 是多少"、"矩阵指数计算"
- 用对角化 / Jordan / Laplace / Cayley-Hamilton 计算

**特征判据**：看到"矩阵指数 e^{At} / x'=Ax + 指数"就进入本技能。核心定义：e^{At}=Σ(At)^k/k!，d/dt e^{At}=Ae^{At}（基本解矩阵）、e^{A·0}=I、e^{A(t+s)}=e^{At}e^{As}。计算四法：对角化（P diag(e^{λᵢt})P⁻¹）、Jordan（Pe^{Jt}P⁻¹）、Laplace（L⁻¹{(sI-A)⁻¹}）、Cayley-Hamilton（有限项）。

## 核心解题思想

**本质**：矩阵指数是标量指数 e^{at} 的矩阵版——它既是 x'=Ax 的基本解矩阵（d/dt e^{At}=Ae^{At}）也是"演化算子"（x(t)=e^{At}x₀）。计算核心 = 特征结构——对角化时 e^{At}=P diag(e^{λᵢt})P⁻¹（特征值指数化）、Jordan 时含 t 幂（重根）、Laplace / Cayley-Hamilton 是替代路径。

**为什么计算选法看特征结构**：可对角化 → 对角化最直接（e^{λᵢt} 干净）；不可对角化 → Jordan（t 幂，见 Jordan 卡）；矩阵结构特殊 → Laplace（(sI-A)⁻¹ 逆变换）或 Cayley-Hamilton（有限项求和）——"特征结构决定方法"。

**本子类型的形态梯度**（题目演化的常见形态）：
| 形态 | 特征结构 | 方法 |
|------|---------|------|
| 可对角化 | n 个特征向量 | P diagP⁻¹ |
| 不可对角化 | Jordan | Pe^{Jt}P⁻¹ |
| Laplace | (sI-A)⁻¹ | L⁻¹ |
| Cayley-Hamilton | 有限项 | Σαₖ(t)Aᵏ |
| 初值 | x(t₀) | e^{A(t-t₀)} |

## 标准流程

**Step 1** — 选计算方法
- 可对角化（对角化）/ 不可对角化（Jordan）/ 其他（Laplace / CH）
- 输出：方法

**Step 2** — 计算 e^{At}
- 对角化：A=PDP⁻¹ → P diag(e^{λᵢt})P⁻¹
- Jordan：Pe^{Jt}P⁻¹（块含 t 幂）
- Laplace：L⁻¹{(sI-A)⁻¹}
- 输出：e^{At}

**Step 3** — 解表达式
- 通解 x(t)=e^{At}c
- 初值 x(t)=e^{A(t-t₀)}x₀
- 输出：解

**Step 4** — 验证
- e^{A·0}=I（t=0 恒等）
- 输出：验证

## 高难题启发

**难度升级 1：Laplace 方法的矩阵版**
- 触发信号：用 Laplace 求 e^{At}
- 处理：L{e^{At}}=∫e^{At}e^{-st}dt=(sI-A)⁻¹（矩阵 Laplace）——e^{At}=L⁻¹{(sI-A)⁻¹}——(sI-A)⁻¹ 的元素做逆变换
- 关键：e^{At} 的 Laplace = (sI-A)⁻¹（矩阵预解式）——"逐元素逆变换"把矩阵指数归为标量 Laplace 逆（(sI-A)⁻¹ 的分母 = 特征多项式，部分分式给 e^{λᵢt}），是计算 e^{At} 的代数路径

**难度升级 2：Cayley-Hamilton 有限项**
- 触发信号：避免对角化 / Jordan
- 处理：Cayley-Hamilton（A 满足特征多项式）→ e^{At}=Σ_{k=0}^{n-1}αₖ(t)Aᵏ（n 阶矩阵有限项）——αₖ(t) 由特征值条件（标量等式）解出
- 关键：CH 把 e^{At} 压到 n-1 次多项式——Aⁿ 以上被特征多项式消去，αₖ(t) 从"特征值处的标量等式"（e^{λᵢt}=Σαₖλᵢᵏ）解出——"有限项 + 标量定系数"是 CH 的计算骨架，免特征向量

**难度升级 3：性质与矩阵运算**
- 触发信号：e^{At} 的代数性质
- 处理：e^{A·0}=I、e^{A(t+s)}=e^{At}e^{As}（指数律，A、e^{At} 可交换）、(e^{At})⁻¹=e^{-At}、d/dt e^{At}=Ae^{At}——指数律在矩阵成立（因 A 与其幂可交换）
- 关键：e^{At} 满足标量指数的代数律——d/dt 给基本解矩阵、加性给演化半群、逆给反向演化——"A 与 e^{At} 可交换"（幂结构）是这些性质的基础，也是 x'=Ax 解（e^{At}x₀）的合法性

**难度升级 4：不可对角化时的组合**
- 触发信号：Jordan + 特征值混合
- 处理：不可对角化 → Jordan 块（e^{λt}×t 幂）+ 可对角化部分（e^{λᵢt}）混合——e^{At}=Pe^{Jt}P⁻¹ 统一（J 含对角块与 Jordan 块）——t 幂因子来自广义特征向量
- 关键：Jordan 统一处理——J 块对角（对角块 e^{λᵢt} + Jordan 块 e^{λt}ΣN^kt^k/k!），Pe^{Jt}P⁻¹ 给完整 e^{At}——"t 幂因子只在 Jordan 块"是重根的印记，与标量 ODE 重根解一致

**通用启发**：
- e^{At} 四步：选方法（特征结构定）→ 计算（对角化 / Jordan / Laplace / CH）→ 解表达式 → 验证（t=0=I）
- "d/dt e^{At}=Ae^{At} + 特征结构定方法"是核心——对角化 e^{λᵢt}、Jordan t 幂、Laplace / CH 是替代路径，指数律给演化与逆

## 易错点

- [ ] e^{At} 是对矩阵指数（Σ(At)^k/k!，不是逐元素指数）
- [ ] 不可对角化时需 Jordan 或 Cayley-Hamilton（不能直接对角化）
- [ ] 初值解用 e^{A(t-t₀)}（不是 e^{At}——t₀ 位置）
- [ ] e^{A·0}=I（t=0 恒等验证）
- [ ] Laplace 用 (sI-A)⁻¹（矩阵，非标量）

## 输出检查

e^{At} 的计算结果 + 解表达式。给出方法选择、e^{At} 计算（对角化 / Jordan / Laplace / CH）、解 x(t)。Jordan 题给 t 幂；Laplace 题给 (sI-A)⁻¹；CH 题给有限项 + αₖ 求解。
