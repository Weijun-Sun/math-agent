# Fermat 小定理、伪素数与素性边界

## 1. 定理

若 `p` prime 且 `p∤a`：

```text
a^(p-1)≡1 (mod p).
```

对任意整数 `a`，等价形式为

```text
a^p≡a (mod p).
```

证明可将非零 residues 乘以 `a`：乘法是 permutation，约去 `(p-1)!` 得结论。

## 2. 题库计算（ID 5781）

模 7 下 `5^6≡1`、`2^6≡1`。调用前检查 5、2 与 7 互素。直接快速幂可作为核验。

## 3. Exponent reduction

若 `p∤a`，可将 exponent modulo `p-1` 缩减；更精确应 modulo `ord_p(a)`。若 `p|a`，不能把指数简单模 `p-1`，应直接分析 valuation。

## 4. Fermat pseudoprime（ID 5421）

对 base `a`，composite `n` 若 `gcd(a,n)=1` 且

```text
a^(n-1)≡1 (mod n),
```

称 base-`a` Fermat pseudoprime。通过一个 base 的 Fermat test 不能证明 prime。

Carmichael number 是 composite、squarefree 等特殊数，对所有与 `n` 互素的 `a` 都通过 Fermat test。

## 5. Korselt criterion

composite `n` 是 Carmichael 当且仅当：

```text
n squarefree，且对每个 prime p|n 有 p-1 | n-1.
```

这将“对所有 bases”转成 prime-factor divisibility。示例最小 Carmichael number `561=3*11*17`。

## 6. 与素性测试的边界

- Fermat test：必要非充分。
- Miller-Rabin：strong probable-prime test；随机版概率可靠但仍需说明。
- Wilson `(p-1)!≡-1 modp`：充要但计算昂贵。
- Pratt/Pocklington/ECPP：可给可验证 prime certificate。

数学证明中不能把“通过若干 Fermat bases”直接写成 prime。

## 7. Fermat 与组合证明

`a^p≡a modp` 也可由长度 `p` 的字符串在 cyclic rotation 下分轨道证明：constant strings 为固定点，其余轨道大小 p。该思路连接 group action 与同余计数。

## 8. 高难启发

- 指数 tower mod prime：先求 base 是否为 0，再逐层按 order 降幂。
- 证明 composite：找 Fermat witness 足够，但找不到不代表 prime。
- 同余只给 `a^(p-1)=1` 时，可用 order 整除 `p-1` 反推 prime divisors 限制。
- 构造 pseudoprime/Carmichael：CRT + Korselt。

## 9. 常见错误

- modulus 非 prime 仍引用 Fermat conclusion。
- base 被 p 整除却写 `a^(p-1)=1`。
- 指数 reduction 忽略非 unit。
- pseudoprime 定义漏 `gcd(a,n)=1`。
- probable prime 与 proved prime 混淆。

## 10. Agent Router

```text
mod prime 大指数 -> Fermat/order
所有整数形式 -> a^p=a
composite 通过 Fermat -> pseudoprime/Carmichael analysis
证明 Carmichael -> Korselt
需要素性证书 -> stronger primality method
```

## 11. 验证协议

- 调用定理前验证 prime modulus 与 gcd。
- 小值用 binary exponentiation 复算。
- Carmichael 候选 factor、squarefree 与每个 `p-1|n-1` 全检。

## 12. Polynomial 视角

在 field `F_p` 中每个元素满足 `x^p-x=0`，因此

```text
x^p-x=product_{a∈F_p}(x-a).
```

这将 Fermat 连接到“degree d polynomial 在 field 中最多 d 个 roots”。可用于证明有限域元素幂和：`Σa^k` 在 `p-1∤k` 时为 0 mod p，而在 `p-1|k` 时对非零元求和为 `-1`。

composite modulus 下 ring 有 zero divisors，degree-root bound 可能失败，不能照搬。

## 13. Wilson 与 inverse pairing

在非零 residues 中，每个元素与 inverse 配对，只有 `±1` 自逆，得到 Wilson theorem

```text
(p-1)!≡-1 (modp).
```

它给 primality 的充要条件，并能求含 factorial 的模表达式；但复杂度通常不适合大数素性测试。

## 14. Exponent tower 协议

求 `a^(b^c) modp` 时：

1. 若 `p|a`，单独处理 exponent 是否为 0；
2. 否则将上层 exponent modulo `ord_p(a)`，而非盲目 modulo `p-1`；
3. 若 order 仍需模合数计算，递归使用 lambda/prime-power decomposition；
4. 保留 exponent 是否达到周期起点的信息，处理非 unit 情形。
