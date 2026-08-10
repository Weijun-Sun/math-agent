# 多复变与复Monge_Ampere基础

## 适用信号

- 多复变函数（n≥2 变量）的全纯性、拟凸域、plurisubharmonic 函数
- 复 Monge-Ampère 方程/算子的写出与应用
- 多变量全纯、psh 判定、Monge-Ampère 测度

**特征判据**：看到"多复变 + 全纯性 / 拟凸域 / plurisubharmonic（psh）/ 复 Monge-Ampère 算子"就进入本技能。判定树：①多变量全纯 → 多变量幂级数；②psh 判定 → 复 Hessian 半正定；③Monge-Ampère → det(∂²u/∂z_i∂z̄_j)；④域的性质 → 拟凸性。核心识别：多复变全纯性比单变量约束强得多（多变量 Cauchy 积分）；psh 是多复变的"凸"替代（复 Hessian 半正定）；复 Monge-Ampère 算子 (dd^c u)^n=det(u_{ij̄})·(i/2)^n dz∧dz̄ 研究 psh 函数的体积与极值。

## 核心解题思想

**本质**：多复变全纯函数——F:Ω→ℂ（Ω⊂ℂⁿ）在每点邻域内可展成多变量幂级数 Σa_α(z-z₀)^α。**多变量全纯性比单变量约束强得多**——Cauchy 积分沿每对变量，分离全纯 → 联合全纯（Hartogs 定理）。

**Plurisubharmonic（psh）函数**：多复变中"凸"的替代。u 是 psh ⟺ u∘φ 对所有全纯曲线 φ:ℂ→Ω 是次调和的。等价刻画：复 Hessian（∂²u/∂z_i∂z̄_j）半正定。psh 是"次调和"的多变量版——上调和族、Lelong 数等都基于它。

**复 Monge-Ampère 算子**：(dd^c u)^n=det(∂²u/∂z_i∂z̄_j)·(i/2)^n dz₁∧dz̄₁∧…∧dzₙ∧dz̄ₙ。它把 psh 函数映射到测度（Monge-Ampère 测度），是研究 psh 函数体积、极值问题、复几何中测度的核心工具。

**拟凸域**：多复变的"全纯域"——存在 psh 穷竭函数的域。单复变中任意域都有全纯函数；多复变中"可测"的域（拟凸）是特殊的。

**本子类型的形态梯度**（题目演化的常见形态）：
| 形态 | 对象 | 关键点 |
|------|------|--------|
| 全纯性 | n≥2 多变量 | 多变量幂级数 |
| psh 判定 | 复 Hessian | 半正定 |
| Monge-Ampère | det(u_ij̄) | 行列式/测度 |
| 拟凸域 | Levi 条件 | 边界正定 |
| Hartogs | 紧洞 | 自动延拓 |

## 标准流程

**Step 1 — 确认变量维数 n≥2**
- 单变量用不上这些工具
- 输出：维数确认

**Step 2 — 判断对象类型**
- 全纯性 → 多变量 Cauchy 积分
- psh → 复 Hessian 正定性
- Monge-Ampère → 复 Hessian 行列式
- 域 → 拟凸性
- 输出：对象类型

**Step 3 — 应用对应工具**
- 算复 Hessian（∂²u/∂z_i∂z̄_j）
- 验证半正定（psh）或算行列式（Monge-Ampère）
- 输出：判定结果或算子值

**Step 4 — 落到结论**
- psh 判定 / Monge-Ampère 测度 / 拟凸结论
- 输出：最终结论

## 高难题启发

**难度升级 1：写出复 Monge-Ampère 方程**
- 触发信号：要求写出复 Monge-Ampère 方程
- 处理：(dd^c u)^n=det(u_{ij̄})(i/2)^n dz∧dz̄——u 光滑时 det(u_{ij̄})=g（给定密度）；psh 一般用测度论定义
- 关键：**光滑情形是行列式方程、一般 psh 是测度**——"光滑/一般"的分界是 Monge-Ampère 的核心

**难度升级 2：psh 的复 Hessian 判定**
- 触发信号：判断 u 是否 psh
- 处理：算复 Hessian (∂²u/∂z_i∂z̄_j)，验证 Hermitian 半正定
- 关键：**复 Hessian 是 Hermitian 半正定，不是实 Hessian**——别用实分析直觉

**难度升级 3：Monge-Ampère 与复几何**
- 触发信号：Monge-Ampère 方程在几何中的角色
- 处理：det(u_{ij̄})=g 是复几何/相对论的核心方程——u 的 Hessian 行列式决定"体积测度"
- 关键：Monge-Ampère 把"psh 函数的曲率"编码进行列式——几何量（体积、Kähler 度量）都从这里来

**难度升级 4：拟凸域与 Levi 条件**
- 触发信号：判断域是否全纯域（拟凸）
- 处理：域 Ω={ρ<0}，边界 Levi 形式正定 → 拟凸 → 全纯域
- 关键：**拟凸性 = 边界 Levi 正定**——多复变的"凸性"是边界的几何条件，决定域能否容纳丰富全纯函数

**通用启发**：
- 多复变全纯强于单变量（Hartogs 定理、多变量 Cauchy 积分）
- psh = 复 Hessian 半正定；Monge-Ampère = Hessian 行列式
- 拟凸域 = 边界 Levi 正定——多复变的"全纯域"分类

## 易错点

- [ ] psh 的复 Hessian 是 Hermitian 半正定，不是实 Hessian
- [ ] Monge-Ampère 算子对光滑 u 才是行列式——一般 psh 用测度论定义
- [ ] 拟凸域 ≠ 任意域：多复变中"全纯函数多的域"有几何限制
- [ ] n≥2 才有多复变的特殊性——别把单变量直觉搬过来
- [ ] 分离全纯 → 联合全纯不显然（Hartogs 定理是结论不是假设）
- [ ] Levi 形式正定是边界条件，不是内部条件

## 输出检查

维数说明、psh 判定（复 Hessian 正定性）、Monge-Ampère 若算则给出行列式或测度形式。写出复 Monge-Ampère 方程题给出 det(u_{ij̄}) 与 (dd^c u)^n 的完整形式。
