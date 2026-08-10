# Lucas、Kummer 与组合数模素数

## 1. Lucas theorem

对 prime `p`，写 base-`p` expansions：

```text
n=n_0+n_1p+...,
k=k_0+k_1p+...,
```

则

```text
C(n,k)≡product_i C(n_i,k_i) (modp).
```

若某位 `k_i>n_i`，该位组合数为 0，整体立即为 0。

## 2. 题库样本

### ID 5353

`10=(13)_7`、`3=(03)_7`：

```text
C(10,3)≡C(1,0)C(3,3)=1 (mod7).
```

### ID 5689

`7=(12)_5`、`3=(03)_5`，最低位 `3>2`：

```text
C(7,3)≡0 (mod5).
```

不能把十进制 digits 直接逐位代 Lucas。

## 3. Proof insight

在 characteristic `p`：

```text
(1+x)^p≡1+x^p (modp).
```

因此

```text
(1+x)^n=product_i(1+x^(p^i))^(n_i),
```

比较 `x^k` coefficient 得 Lucas。这个证明展示 base-p digits 为何自然出现。

## 4. Kummer theorem

```text
v_p(C(n,k))
```

等于 base `p` 加法 `k+(n-k)` 的 carries 数。于是：

- 无 carry 当且仅当组合数不被 p 整除；
- carries 数给 p 的精确 exponent；
- Lucas 的“某位超出”正对应至少一次 borrow/carry。

特别地

```text
v_2(C(2n,n))=s_2(n).
```

## 5. Mod 2 结构

`C(n,k)` 为 odd 当且仅当 `k` 的每个 1-bit 都出现在 `n` 的对应 bit，即

```text
k & (~n)=0.
```

Pascal triangle mod 2 形成 Sierpiński pattern。区间内 odd coefficients 数为 `2^(s_2(n))`。

## 6. Factorial method for n<p

若 `n<p`，可预计算 factorial 与 inverse factorial：

```text
C(n,k)=fact[n] invfact[k] invfact[n-k] modp.
```

当 `n>=p` 时 factorial 含 p 因子，不能直接求 inverse；使用 Lucas 或 valuation/unit-part 方法。

## 7. Prime powers 与 composite modulus

Lucas 只直接给 mod prime。mod `p^q` 需跟踪：

1. `v_p`；
2. 去掉 p factors 的 factorial unit parts；
3. generalized Lucas/Granville 或递归 factorial；
4. 若 valuation `>=q`，结果为 0。

composite modulus 先 factor 为 prime powers，分别求解后 CRT 合并。

## 8. 高难启发

- 组合数整除最大 p 次方：Kummer/Legendre。
- 大 `n,k` mod small p：Lucas digit DP。
- 求多少 `k` 使 `C(n,k)` 非零 modp：每位 `k_i` 有 `n_i+1` 选择，答案 `product(n_i+1)`。
- 多项式 coefficient modp：Freshman's dream + Lucas。
- 多个 prime modulus：local Lucas then CRT。

## 9. 常见错误

- modulus 合数仍直接用 Lucas。
- base-p digit 顺序或转换错误。
- `n>=p` 时对 `n!` 直接求 modular inverse。
- Lucas 只给 residue，却用来声称精确 valuation。
- 标准 valuation `v_2` 与 bitcount `s_2` 混淆。

## 10. Agent Router

```text
C(n,k) mod prime, n large -> Lucas
是否被 p 整除 -> digit comparison/Kummer
精确 p-adic exponent -> Kummer/Legendre
mod p^q -> valuation + unit factorial/Granville
mod composite -> prime powers + CRT
统计非零 coefficients -> product(n_i+1)
```

## 11. 验证协议

- base-p digits 重构原 `n,k`。
- 小值直接 exact binomial 后取模。
- Kummer carries 与 Legendre valuation 交叉验证。
- prime-power 结果检查 valuation 与 unit part 分离正确。
