# 公平组合博弈Sprague-Grundy定理与SG函数Nim和

## 板块 1：核心定理与公式闭式
1. **公平组合博弈 (Impartial Game)**：
   两名玩家轮流行动，规则完全对称，最终无法移动者判负（常规赛制 Normal Play Convention）。
2. **mex 运算与 SG 函数定义**：
   对非负整数集合 $S$，$\text{mex}(S) = \min(\mathbb{N}_0 \setminus S)$（最小未出现的非负整数）。
   对博弈状态图中的顶点 $u$：
   $$g(u) = \text{mex}\{g(v) \mid u \to v \text{ 为合法转移步}\}$$
   - 终止状态（无法移动）：$g(\text{terminal}) = \text{mex}(\emptyset) = 0$。
3. **Sprague-Grundy 定理 (Bouton-Sprague-Grundy Theorem)**：
   任何公平无偏组合博弈均**等价于一堆大小为 $g(u)$ 的 Nim 堆**。
   多个独立子博弈的复合博弈 $G = G_1 + G_2 + \dots + G_k$ 的总 SG 值为各分量 SG 值的 **Nim 和（按位异或 $\oplus$）**：
   $$g(u_1, u_2, \dots, u_k) = g_1(u_1) \oplus g_2(u_2) \oplus \dots \oplus g_k(u_k)$$
4. **胜负判定法则**：
   - **P 态 (Previous-player-win / 必败态)**：$g(u) = 0$（后手必胜）；
   - **N 态 (Next-player-win / 必胜态)**：$g(u) > 0$（先手必胜，必存在合法移动使转移后 $g=0$）。

## 板块 2：判定条件与触发特征
- 题面给出两人轮流从若干堆石子中按规则取石子、翻硬币或在棋盘上移动棋子；
- 求解先手是否有必胜策略并求第一步必胜落子。

## 板块 3：标准推导/证明骨架 (CoT)
1. **画出小规模状态转移 DAG 并计算基础 $g(x)$ 值**；
2. **寻找单堆 SG 函数的周期性或通项规律**（如 $g(x) = x \bmod (k+1)$）；
3. **计算复合博弈的总异或和**：$S = g_1 \oplus g_2 \oplus \dots \oplus g_k$；
4. **判别胜负与构造必胜走法**：若 $S \ne 0$，寻找满足 $g_i \oplus S < g_i$ 的子堆，将其数量调整为 $g_i \oplus S$。

## 板块 4：反例与边界陷阱
- **反常赛制 (Misère Play) 陷阱**：在最后走棋者“判负”的反常赛制下，SG 定理只在至少有一堆大小 $>1$ 时成立，当全为 1 堆时需反转奇偶性。

## 板块 5：经典竞赛范例
**题目**：三堆石子大小分别为 3, 4, 5。每次可从任意一堆取走任意数量（至少 1 颗）。判断先手还是后手必胜。
**解析**：
1. 标准 Nim 堆的 SG 函数为 $g(x) = x$；
2. 计算总 SG 值的异或和：
   $S = 3 \oplus 4 \oplus 5 = (011)_2 \oplus (100)_2 \oplus (101)_2 = (010)_2 = 2$；
3. 因为 $S = 2 \ne 0$，当前状态为 **N 态，先手必胜**；
4. 必胜走法：取第 1 堆，使其变为 $3 \oplus 2 = 1$ 颗（即从第一堆拿走 2 颗，使三堆变为 1, 4, 5，其异或和为 $1 \oplus 4 \oplus 5 = 0$）。

## 板块 6：SymPy 验证断言代码
```python
# 验证 Nim 和异或运算与必胜态
s1, s2, s3 = 3, 4, 5
total_sg = s1 ^ s2 ^ s3
assert total_sg == 2
# 验证必胜转移: 3 -> (3 ^ 2) = 1
s1_next = s1 ^ total_sg
assert (s1_next ^ s2 ^ s3) == 0
print(f"✅ Nim 博弈先手必胜验算成立: 总SG={total_sg}, 第一步转移后总SG=0")
```
