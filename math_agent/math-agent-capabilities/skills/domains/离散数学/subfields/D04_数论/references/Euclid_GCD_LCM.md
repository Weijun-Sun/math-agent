# Euclidean Algorithm、GCD、LCM 与 Bézout

## 1. Euclidean algorithm

对 `a=bq+r, 0<=r<|b|`：

```text
gcd(a,b)=gcd(b,r).
```

反复取余直到余数 0，最后非零余数是 gcd。每一步严格减小余数，算法终止。

## 2. Extended Euclid 与 Bézout

回代 Euclidean divisions 得

```text
gcd(a,b)=ax+by.
```

题库 ID `5249`：

```text
gcd(252,198)=18=4*252-5*198.
```

该表示证明任意 `252u+198v` 都是 18 的倍数，并给线性丢番图解的基础。

## 3. Modular inverse（ID 5285）

`a` 在模 `m` 下可逆当且仅当 `gcd(a,m)=1`。若 `ax+my=1`，则 `x` 是 inverse。`17*6=102≡1 (mod101)`，故 inverse 为 6。

扩展 Euclid 比使用 Fermat/Euler 更通用，模数不必 prime。

## 4. GCD/LCM exponent view

若 `a=product p^alpha_p`、`b=product p^beta_p`：

```text
gcd(a,b)=product p^min(alpha_p,beta_p),
lcm(a,b)=product p^max(alpha_p,beta_p),
gcd(a,b)lcm(a,b)=|ab|.
```

多整数时最后一个乘积恒等式不直接推广；应逐 prime 取 min/max。

## 5. Linear Diophantine

`ax+by=c` 有整数解当且仅当 `d=gcd(a,b)` 整除 `c`。若 `(x_0,y_0)` 是一组解：

```text
x=x_0+(b/d)t,
y=y_0-(a/d)t.
```

正整数/非负解再由 inequalities 限制参数 `t`。

## 6. GCD 恒等式启发

常用变换：

```text
gcd(a,b)=gcd(a,b-ka);
gcd(a,b)=gcd(a mod b,b);
gcd(a^m-1,a^n-1)=a^gcd(m,n)-1;
gcd(F_m,F_n)=F_gcd(m,n).
```

后两条需证明相应 sequence/divisibility property，不能当普遍幂式规则。

## 7. Continued fractions

Euclidean quotients 生成 `a/b` 的 continued fraction；convergents 给最佳有理逼近。涉及 `|ax-by|` 最小、Pell equations 或逼近下界时，可从 gcd 算法升级到 continued fractions。

## 8. 高难题方法

- gcd 条件集合题（如 ID `9362`）：把每个整数映射到 prime-support set，互素对应 disjoint support，共因子对应 intersecting support，转组合集合问题。
- 大量 gcd queries：prefix/suffix gcd 或 sparse table。
- 证明 gcd=1：构造 Bézout combination 等于 1，或排除所有可能 common primes。
- LCM 最小化：按 prime exponent 覆盖需求，而不是盲目乘数。

## 9. 常见错误

- Bézout 系数符号回代错。
- `gcd*lcm=ab` 忘记绝对值。
- inverse 存在性未检查 gcd。
- 线性方程只给一组解，未参数化全部解。
- 多个整数的 gcd/lcm 用二数公式错误扩展。

## 10. Agent Router

```text
求 gcd -> Euclidean algorithm
求 inverse/Bézout -> extended Euclid
ax+by=c -> gcd divisibility + parameterization
gcd of powers/sequences -> Euclid on indices
逼近/Pell -> continued fractions
多 LCM 条件 -> prime exponent maxima
```

## 11. 验证协议

- 检查 gcd 同时整除输入且任意 common divisor 整除 gcd。
- Bézout 直接乘回验证。
- inverse 检查 `(ax) mod m=1`。
- 丢番图通解代回原式并检查参数步长。
