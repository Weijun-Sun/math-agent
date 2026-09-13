# 技能卡：有限域置换多项式与HermiteDickson判据

## 板块 1：核心公理与参数化闭式公式
1. **置换多项式定义与计数**：
   设 $\mathbb{F}_q$ 为有限域（$q=p^k$）。若多项式映射 $f: \mathbb{F}_q 	o \mathbb{F}_q$（$c \mapsto f(c)$）是双射，则称 $f(x)$ 为**置换多项式（Permutation Polynomial）**。
   - 在模 $x^q - x$ 意义下（次数 $\le q-1$），$\mathbb{F}_q$ 上所有置换多项式的总数严格等于全排列数：
     $$N_{	ext{perm}} = q!$$

2. **Hermite-Dickson 判别准则（核心公理）**：
   多项式 $f(x) \in \mathbb{F}_q[x]$ 是 $\mathbb{F}_q$ 上的置换多项式，当且仅当满足以下两个条件：
   1. $f(x)$ 在 $\mathbb{F}_q$ 中有且仅有一个根；
   2. 对于所有满足 $1 \le s \le q-2$ 且 $s 
ot\equiv 0 \pmod p$ 的整数 $s$，多项式 $[f(x)]^s \pmod{x^q-x}$ 中 $x^{q-1}$ 的系数为 $0$（等价于幂和 $\sum_{c \in \mathbb{F}_q} [f(c)]^s = 0$）。

3. **常用置换多项式经典类型**：
   - 单项式 $f(x) = x^n$ 是置换多项式 $\iff \gcd(n, q-1) = 1$。
   - 线性分式变换 $f(x) = ax + b$（$a 
e 0$）。
   - Dickson 多项式 $D_n(x, a)$ 当且仅当 $\gcd(n, q^2-1) = 1$ 时为置换多项式。

## 板块 2：特征触发信号与模式识别
- 题干包含 "smallest set of polynomials containing $x$ and closed under..." 或求 $\mathbb{F}_p$ 上的所有双射多项式 $	o$ 100% 对应所有置换多项式，数量为 $p!$。

## 板块 3：标准化推导思维链（CoT 骨架）
- **步骤 1【映射双射性确立】**：证明集合中的操作（复合、加常数等）生成了对称群 $S_q$ 的所有置换映射。
- **步骤 2【拉格朗日插值多项式对应】**：对 $S_q$ 中的任意置换 $\sigma$，利用 Lagrange 插值 $P(x) = \sum_{a \in \mathbb{F}_q} \sigma(a) (1 - (x-a)^{q-1})$ 构造次数 $\le q-1$ 的多项式。
- **步骤 3【唯一对应与计数】**：证明每个置换对应唯一的次数 $\le q-1$ 多项式，总数严格为 $q!$。

## 板块 4：典型陷阱与反例避坑指南
- ❌ 陷阱 1：$f(x)=x^2$ 在 $\mathbb{F}_p$（$p>2$）上绝不是置换多项式（因非零二次剩余与非剩余 $2:1$ 多对一）。

## 板块 5：真题推演演练
- **真题**：Let $W$ be smallest set of polynomials in $\mathbb{F}_p[x]$ of degree $\le p-1$ closed under composition. Find $|W|$.
- **解答**：生成元包含恒等置换与移位交换，在有限域函数空间中生成了所有 $p!$ 个置换函数。每个置换对应唯一的模 $x^p-x$ 多项式，因此 $|W| = p!$。

## 板块 6：SymPy 符号验算脚本
```python
import math
p = 5
print(f"F_{p} 上的置换多项式总数:", math.factorial(p)) # 120
```
