# 欧几里得整环ED_主理想整环PID与唯一分解整环UFD包含链

## 板块 1：核心定理与公式闭式
1. **整环核心层级包含链**：
   $$\text{域 (Field)} \subsetneq \text{欧几里得整环 (ED)} \subsetneq \text{主理想整环 (PID)} \subsetneq \text{唯一分解整环 (UFD)} \subsetneq \text{整环 (Integral Domain)}$$
2. **定义与特征**：
   - **ED**：存在范数 $d: R \setminus \{0\} \to \mathbb{N}$ 使得对任意 $a, b \ne 0$ 可做带余除法 $a = qb + r$ 且 $r=0$ 或 $d(r) < d(b)$；
   - **PID**：整环中每个理想都是主理想（由单个元素生成 $I = \langle a \rangle$）；
   - **UFD**：每个非零非可逆元均可唯一分解为不可约元的乘积。
3. **素元与不可约元定理**：
   - 在任意整环中，**素元必为不可约元**；
   - 在 **UFD**（特别是 PID 与 ED）中，**不可约元必为素元**（两者完全等价！）。
4. **PID 上的极大素理想定理**：
   在 PID 中，所有非零素理想必为**极大理想**。

## 板块 2：判定条件与触发特征
- 题面要求判断 Gauss 整数环 $\mathbb{Z}[i]$、多项式环 $\mathbb{Z}[x]$ 或二次代数整数环的层级归属；
- 证明某个不可约元不是素元从而证伪 UFD。

## 板块 3：标准推导/证明骨架 (CoT)
1. **构造非唯一因式分解**：找到 $a b = c d$；
2. **利用范数 $N(\alpha)$ 证明因子均为不可约元**；
3. **证明因子非相伴**：得出分解不唯一，排除 UFD；
4. **若是 PID 证明**：利用主理想升链条件 (ACCP) 与不可约元生成极大理想证明。

## 板块 4：反例与边界陷阱
- **UFD 但非 PID 反例**：$\mathbb{Z}[x]$ 是 UFD（由 Gauss 引理），但**不是 PID**（例如理想 $\langle 2, x \rangle$ 不能由单元素生成）；
- **PID 但非 ED 反例**：虚二次整数环 $\mathbb{Z}[\frac{1+\sqrt{-19}}{2}]$ 是 PID 但不是 ED。

## 板块 5：经典竞赛范例
**题目**：证明整环 $R = \mathbb{Z}[\sqrt{-5}] = \{a + b\sqrt{-5} \mid a, b \in \mathbb{Z}\}$ 不是唯一分解整环 (UFD)。
**解析**：
定义范数 $N(a + b\sqrt{-5}) = a^2 + 5b^2$（具有乘法性 $N(\alpha\beta) = N(\alpha)N(\beta)$）。
1. 考虑分解：$6 = 2 \times 3 = (1 + \sqrt{-5})(1 - \sqrt{-5})$；
2. 计算范数：$N(2)=4, N(3)=9, N(1\pm\sqrt{-5})=6$；
3. 因为方程 $a^2 + 5b^2 = 2$ 与 $a^2 + 5b^2 = 3$ 无整数解，故范数不能进一步拆分，说明 $2, 3, 1+\sqrt{-5}, 1-\sqrt{-5}$ 均为 $R$ 中的不可约元；
4. 又 2 与 $1 \pm \sqrt{-5}$ 不相伴（相伴元素范数相等），故 6 在 $R$ 中存在两种本质不同的不可约分解；
5. 因此 $\mathbb{Z}[\sqrt{-5}]$ 不是 UFD。

## 板块 6：SymPy 验证断言代码
```python
# 验证 Z[sqrt(-5)] 中 6 的非唯一不可约分解范数
def norm(a, b): return a**2 + 5*b**2
assert norm(2, 0) == 4
assert norm(3, 0) == 9
assert norm(1, 1) == 6
# 验证无范数为 2 或 3 的元素
has_2 = any(a**2 + 5*b**2 == 2 for a in range(-2, 3) for b in range(-2, 3))
has_3 = any(a**2 + 5*b**2 == 3 for a in range(-2, 3) for b in range(-2, 3))
assert not has_2 and not has_3
print("✅ Z[sqrt(-5)] 非 UFD 反例断言成立")
```
