# Cauchy序列与收敛

## 适用信号

- 证序列在 Banach 空间收敛、Cauchy
- 利用 Banach-Steinhaus 推序列有界（弱 Cauchy 序列有界）
- 最佳逼近序列收敛（Hilbert 空间）

**特征判据**：看到"weakly Cauchy + bounded"、"minimizing sequence converges"就进入本技能。核心方法：**Cauchy ⟹ 有界**（基本事实）；弱 Cauchy 用一致有界原理推有界；极小化序列用平行四边形恒等式证 Cauchy。

## 核心解题思想

**本质**：
1. **Cauchy 序列必有界**：取 N 使 `‖x_n-x_m‖<1`（n,m≥N），`‖x_n‖≤‖x_N‖+1`。
2. **弱 Cauchy 序列有界**：`φ(x_n)` 对每个 φ Cauchy（实/复收敛）→ 逐点有界 → Banach-Steinhaus（把 `x_n` 看作 `H→K` 的有界线性泛函族）→ 一致有界。
3. **极小化序列收敛**（Hilbert）：`‖x-y_n‖→d`，用平行四边形恒等式证 `(y_n)` 是 Cauchy → 收敛于唯一最佳逼近。

## 标准流程

**Step 1** — 判断类型
- 强 Cauchy → 直接有界
- 弱 Cauchy → 一致有界原理
- 极小化序列 → 平行四边形
- 输出：方法

**Step 2** — 应用对应工具
- 逐点有界 → 一致有界（Banach-Steinhaus）
- 平行四边形 → Cauchy
- 输出：有界/收敛

**Step 3** — 结论
- 有界或收敛到极限
- 输出：结论

## 高难题启发（配针对性例题）

**难度升级 1：弱 Cauchy 序列有界（Hilbert）**
- 触发信号：`φ(x_n)` 对每个 φ Cauchy
- 针对性例题：Hilbert H 中弱 Cauchy 序列 `(x_n)` 证有界
- 具体解答流程：
  1. 对每个 φ∈H^*，`φ(x_n)` 是复数 Cauchy → 收敛 → 有界：`sup_n|φ(x_n)|<∞`
  2. 把 `x_n` 视为 `H^*` 上的泛函（Hilbert 自反）：`⟨x_n,φ⟩` 或 Riesz 后
  3. 对每个 φ，`sup_n|J(x_n)(φ)|<∞`（逐点有界）
  4. Banach-Steinhaus：`sup_n‖J(x_n)‖<∞` → `sup_n‖x_n‖<∞`
  5. 故 `(x_n)` 有界
- 关键：**弱 Cauchy → 逐点有界 → 一致有界（Steinhaus）**。实测 verified 正确。

**难度升级 2：极小化序列收敛（最佳逼近）**
- 触发信号：`‖x-y_n‖→dist(x,Y)=d`，Y 闭子空间
- 针对性例题：Hilbert 空间，证 `(y_n)` 收敛
- 具体解答流程：
  1. 平行四边形恒等式：`‖y_n-y_m‖²=2‖y_n-x‖²+2‖y_m-x‖²-4‖(y_n+y_m)/2-x‖²`
  2. `(y_n+y_m)/2∈Y`，`‖(y_n+y_m)/2-x‖≥d`
  3. 代入：`‖y_n-y_m‖²≤2‖y_n-x‖²+2‖y_m-x‖²-4d²`
  4. n,m→∞：右端 → 2d²+2d²-4d²=0 → `(y_n)` Cauchy
  5. Y 闭（完备）→ 收敛到 y*∈Y，`‖x-y*‖=d`（唯一最佳逼近）
- 关键：**平行四边形恒等式是极小化序列 Cauchy 的标准工具**。实测 recovered 正确。

**通用启发**：收敛/有界题 = 分类（强/弱/极小化）→ 对应工具（三角/Steinhaus/平行四边形）→ 结论。**平行四边形恒等式是 Hilbert 极值问题的万能钥匙**。

## 易错点（据实测总结）

- [ ] 弱 Cauchy 与弱收敛混淆（Cauchy 更强？不，弱 Cauchy + 弱完备 = 弱收敛）
- [ ] Banach-Steinhaus 的应用对象（把 x_n 当泛函）
- [ ] 平行四边形恒等式展开的系数（2、2、4）
- [ ] 极小化序列收敛需 Y 闭（完备）
- [ ] 唯一性（两点都达最小 → 平行四边形 → 相等）

## 报错纠错（实测记录 + 纠错方法）

**实测案例：弱 Cauchy 与 Banach-Steinhaus 的衔接**

**实际出现的错误**：弱 Cauchy 序列有界题，模型常见错误是：不说明"对每个 φ，`φ(x_n)` 有界"为何能推出"整体有界"——直接断言"弱 Cauchy 所以有界"跳过了 **Banach-Steinhaus 的逐点有界→一致有界**这一步。

**纠错方法**：
1. **三步链写全**：`φ(x_n)` 对每 φ 有界（逐点）→ 把 `x_n` 视为 X^* 上泛函族 → Banach-Steinhaus 给一致界。**中间"视为泛函"是关键跳板**。
2. **Hilbert 情形用 Riesz**：`J(x_n):φ↦⟨x_n, y_φ⟩`，逐点有界 → 一致有界 → `‖x_n‖` 有界。
3. **区分强/弱**：弱收敛序列也有界（更强结论），但弱 Cauchy 需 Steinhaus；别混。

**通用纠错口诀**：弱 Cauchy 有界 = 逐点有界（每 φ）→ 当泛函族 → Banach-Steinhaus → 一致有界。**跳板是"当泛函"**。

## 输出检查

分类依据、应用工具（Steinhaus/平行四边形）、有界/收敛结论。极小化序列给平行四边形展开与 Cauchy 论证。
