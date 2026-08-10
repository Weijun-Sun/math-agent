# 中国剩余定理（Chinese Remainder Theorem）

## 1. Pairwise coprime 形式

若 `m_1,...,m_k` 两两互素，则系统

```text
x≡a_i (mod m_i)
```

模 `M=product m_i` 有唯一解。构造：

```text
M_i=M/m_i,
y_i=M_i^(-1) mod m_i,
x≡Σ a_i M_i y_i (mod M).
```

## 2. Generalized CRT

两个同余

```text
x≡a (mod m), x≡b (mod n)
```

有解当且仅当

```text
a≡b (mod gcd(m,n)).
```

有解时模 `lcm(m,n)` 唯一。多个 congruences 可逐个 merge；每次先做 compatibility check。

## 3. 题库样本

### ID 5250

```text
x≡2 (mod3), x≡3 (mod5), x≡2 (mod7)
```

解为 `x≡23 (mod105)`。

### ID 5450

`x≡2 (mod4)` 与 `x≡3 (mod6)` 在 gcd 2 上分别为 0、1，不兼容，因此无解。非互素 modulus 不能直接乘成 24 后套 coprime 公式。

### ID 5782

`x≡3 (mod5),x≡2 (mod7)` 得 `x≡23 (mod35)`，最小正解 23。

## 4. Prime-power decomposition

模 `m=product p_i^(e_i)` 的问题可分别在每个 prime power 上求解，再 CRT 合并。适合：

- polynomial congruence roots；
- modular exponentiation；
- factorial/binomial unit parts；
- counting solutions modulo composite。

总解数通常是各 prime-power 解数乘积，但需每个局部系统独立且 CRT 前提成立。

## 5. 构造与信息恢复

CRT 将 residue vector 与 `Z/MZ` 元素建立 ring isomorphism。谜题中若多次询问不同 modulus 的余数，能唯一确定 `0<=N<M`；超过范围则只确定 residue class。

题库 ID `709` 的信息策略应比较累计 modulus product 与 N 的可能范围，并考虑 queries 是否互素/自适应。

## 6. 高难组合题边界

题库 ID `9385`、`9437` 含 CRT 标签，但核心还包括从无限集合选不同元素、zero-sum 和线性代数 mod `m`。CRT 只负责把 coprime modulus 条件拼接；不能替代 subset-selection/zero-sum existence proof。

Agent 应先完成“各局部 congruence 可由同一选择满足”的组合步骤，再调用 CRT。

## 7. 算法形式

- 逐对 merge：易实现 generalized CRT。
- Garner algorithm：适合多模重构和避免大中间数。
- Non-coprime merge：解线性同余 `m t≡b-a (mod n)`。

## 8. 常见错误

- modulus 不互素仍用简单乘积唯一性。
- compatibility 只检查相邻方程，未在逐步 merge 后检查。
- 最后 modulus 写成 product 而非 lcm。
- 求最小正解未 normalize。
- 局部有解就宣称原整数方程有解；CRT 只解决 congruences。

## 9. Agent Router

```text
pairwise coprime system -> constructive CRT
non-coprime system -> gcd compatibility + lcm modulus
composite modulus polynomial -> prime powers + CRT
余数信息恢复 -> modulus product vs range
subset sum 同时满足多模 -> combinatorial selection first, CRT second
```

## 10. 验证协议

- 输出解代入每个原 congruence。
- 检查 final period 是 lcm。
- 小 modulus 枚举完整区间确认解数。
- generalized merge 每步记录 gcd compatibility。
