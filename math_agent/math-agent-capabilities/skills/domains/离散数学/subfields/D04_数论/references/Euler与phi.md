# Euler 函数与 Euler 定理

## 1. Totient 定义与公式

`phi(n)` 是 `1<=a<=n` 中与 `n` 互素的整数数目。若

```text
n=product p^alpha,
```

则

```text
phi(n)=n product_{p|n}(1-1/p)
      =product p^(alpha-1)(p-1).
```

证明用 Inclusion-Exclusion 排除被各 distinct prime divisors 整除的数。

## 2. Multiplicativity

若 `gcd(m,n)=1`：

```text
phi(mn)=phi(m)phi(n).
```

可由 CRT 解释 units group 分解。非互素时不能直接相乘。

prime `p` 满足 `phi(p)=p-1`；prime power `p^k` 满足 `p^k-p^(k-1)`。题库中多道 `f(p)` 题应先确认 `f` 的定义确为 Euler phi，而非仅凭符号猜测。

## 3. Euler theorem（ID 5284）

若 `gcd(a,n)=1`：

```text
a^phi(n)≡1 (mod n).
```

证明：乘法 `r -> ar modn` permutation reduced residue system；乘积比较并约消所有 units。

Fermat 是 `n=p` prime 的特例。若不互素，定理不能直接使用。

## 4. Divisor-sum identity

```text
Σ_{d|n} phi(d)=n.
```

组合解释：将 `1,...,n` 按 `gcd(k,n)=n/d` 分类，每类有 `phi(d)` 个。Möbius inversion 可反推出

```text
phi(n)=n Σ_{d|n} mu(d)/d.
```

## 5. Carmichael lambda

`lambda(n)` 是 unit group exponent，满足所有 units `a^lambda(n)=1`，且通常小于 `phi(n)`。大指数模合数时优先用 `lambda(n)` 或实际 multiplicative order。

prime powers：odd `p` 下 `lambda(p^k)=phi(p^k)`；2 的高次幂有特殊公式 `lambda(2^k)=2^(k-2)` for `k>=3`。

## 6. Inverse totient 与约束

解 `phi(n)=m` 时：若 prime `p|n`，则 `p-1|m`。先枚举 `p=d+1` prime（`d|m`），再分配 exponents。`phi(n)` 对 `n>2` 为偶数，可先做 parity obstruction。

## 7. 高难数论函数题（ID 7434）

表达式 `phi(d(n))/d(phi(n))` 同时嵌套 totient 与 divisor-count。应设计 prime-power families 让 numerator 大而 denominator 小，或反之；先用 exponent-vector 写 `d(n)`，再控制 `phi(n)` 的 factorization。题库结论为不存在统一上界，需要给显式参数族并证明比值无界，不能只做数值试验。

## 8. Average 与 probability

`phi(n)/n=product_{p|n}(1-1/p)` 是随机 residue 与 `n` 互素的比例。若 `n` 含许多小 primes，该比例小；若 `n` prime 则接近 1。该视角有助于 extremal construction，但不是独立性概率证明。

## 9. 常见错误

- `phi` 被误认为完全乘法函数。
- Euler theorem 漏 gcd 条件。
- 指数只可 mod `phi(n)` 的前提未检查 base 为 unit。
- `Σ_{d|n}phi(d)` 下标或参数写反。
- inverse-totient 只枚举 prime n，漏合数解。

## 10. Agent Router

```text
计算 phi -> prime factor formula
coprime product -> multiplicativity/CRT
unit 大指数 -> Euler/lambda/order
divisor sum with phi -> sum phi(d)=n/Mobius inversion
solve phi(n)=m -> p-1 divisibility + exponent search
nested phi,d -> build prime-power families
```

## 11. 验证协议

- 小 n 枚举 gcd 直接核对 phi。
- factor formula 重算并检查整数。
- Euler congruence 用 modular exponentiation 核验候选。
- 无界性结论给参数趋于无穷的显式 family 与严格下界。
