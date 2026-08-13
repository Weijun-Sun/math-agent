# 正交基与Fourier展开

## 适用信号

- 证可分 Hilbert 存在可数标准正交基
- Fourier 展开 `x=Σ⟨x,e_n⟩e_n`、Parseval 等式
- Gram-Schmidt 正交化 + 稠密子集

**特征判据**：看到"separable + orthonormal basis + Fourier expansion / Parseval"就进入本技能。核心方法：取可数稠密子集 → Gram-Schmidt 正交化 → 证基（稠密子集张成的闭包 = H）→ Fourier 展开用 Bessel + 完备性。

## 核心解题思想

**本质**：
1. **基的存在**：可分 H 有可数稠密子集 `{x_n}`。删去线性相关者，Gram-Schmidt 得标准正交系 `{e_n}`。`span{e_n}` 含原稠密子集 → `cl(span{e_n})=H` → `{e_n}` 是基（完备标准正交系）。
2. **Fourier 展开**：对 x，`Σ⟨x,e_n⟩e_n` 是 x 在 `cl(span{e_n})` 上的投影，基完备 → 等于 x。**Parseval**：`‖x‖²=Σ|⟨x,e_n⟩|²`。

## 标准流程

**Step 1** — 取稠密子集
- `{x_n}` 可数稠密（可分）
- 输出：稠密集

**Step 2** — Gram-Schmidt
- 删相关、正交化、归一化 → `{e_n}`
- 输出：标准正交系

**Step 3** — 完备性
- `cl(span{e_n})⊇cl(span{x_n})=H`
- 输出：基

**Step 4** — Fourier + Parseval
- `x=Σ⟨x,e_n⟩e_n`，`‖x‖²=Σ|⟨x,e_n⟩|²`
- 输出：展开

## 高难题启发（配针对性例题）

**难度升级 1：可分 Hilbert 的基 + Fourier**
- 触发信号：证存在可数标准正交基使 Fourier 展开成立
- 针对性例题：可分无穷维 H，证存在 `{e_n}` 使 `x=Σ⟨x,e_n⟩e_n`
- 具体解答流程：
  1. 可分 → 可数稠密 `{x_n}`
  2. 从 `{x_n}` 删线性相关、Gram-Schmidt → 标准正交系 `{e_n}`
  3. `span{e_n}=span{x_n}`（正交化保持张成）→ `cl(span{e_n})=H`
  4. `{e_n}` 是标准正交基（完备）
  5. 对 x：`x-Σ_{n≤N}⟨x,e_n⟩e_n⊥span{e_n}` → 由完备性 `lim‖x-Σ⟨x,e_n⟩e_n‖=0`
  6. `x=Σ⟨x,e_n⟩e_n`，`‖x‖²=Σ|⟨x,e_n⟩|²`（Parseval，取范数平方）
- 关键：**Gram-Schmidt 保持张成 + 完备性给收敛**。实测 recovered 正确。

**难度升级 2：非标准正交系的 Fourier（Riesz 基）**
- 触发信号：非正交但逼近性好的系
- 针对性例题：说明 Parseval 的双向不等式（Riesz 基）条件
- 具体解答流程：
  1. Riesz 基：存在 A,B 使 `A‖x‖²≤Σ|⟨x,f_n⟩|²≤B‖x‖²`
  2. 与标准正交系的 Parseval（A=B=1）对比
- 关键：**Parseval 等式是 A=B=1 的特例**。

**通用启发**：基 = 稠密子集 + Gram-Schmidt + 完备性；Fourier = 投影 + 完备性；Parseval = 范数平方展开。

## 易错点（据实测总结）

- [ ] 可分性（稠密子集）与基的关系
- [ ] Gram-Schmidt 保持张成（span 不变）
- [ ] 完备性 ⟹ 投影等于自身（收敛论证）
- [ ] Parseval 的系数（平方绝对值）
- [ ] 无穷级数收敛（Bessel → 收敛）

## 报错纠错（实测记录 + 纠错方法）

**实测案例：基的存在性与展开收敛**

**实际出现的错误**：可分 Hilbert 基证明，模型若只说"可分存在基"而**不构造**（稠密子集 + Gram-Schmidt），或 Fourier 展开不证收敛（漏完备性推投影=自身的步骤），证明不完整。

**纠错方法**：
1. **构造链**：稠密 `{x_n}` → Gram-Schmidt `{e_n}` → `span` 不变 → 完备基。**构造而非断言**。
2. **收敛论证**：`x-Σ⟨x,e_n⟩e_n ⊥ span{e_n}`，完备 ⟹ 该向量为 0（正交于稠密子空间）。写清。
3. **Parseval 推导**：`‖Σ⟨x,e_n⟩e_n‖²=Σ|⟨x,e_n⟩|²`（正交），取极限 = ‖x‖²。

**通用纠错口诀**：正交基 = 稠密 + Gram-Schmidt（span 不变）→ 完备 → Fourier 投影收敛 → Parseval。**完备性是展开收敛的开关**。

## 输出检查

稠密子集、正交化过程、完备性、Fourier 展开收敛、Parseval 等式。
