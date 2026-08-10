# Radon–Nikodym 链式法则

## 结论

若 \(\nu\ll\mu\ll\lambda\)，则
\[
\frac{d\nu}{d\lambda}
=\frac{d\nu}{d\mu}\frac{d\mu}{d\lambda}
\quad\lambda\text{-a.e.}
\]

## 自包含证明

令 \(f=d\nu/d\mu\)、\(g=d\mu/d\lambda\)。对任意可测 \(E\)，
\[
\nu(E)=\int_Ef\,d\mu
=\int_Efg\,d\lambda.
\]
右侧给出 \(\nu\) 相对于 \(\lambda\) 的表示；若 \(h=d\nu/d\lambda\)，则
\(\int_Eh\,d\lambda=\int_Efg\,d\lambda\) 对所有 \(E\) 成立。由 RN 唯一性，\(h=fg\) \(\lambda\)-a.e.

## 零密度区域

若 \(g=0\)，则该区域对 \(\mu\) 不承载质量；\(f\) 在那里如何定义不影响 \(\nu\)。因此链式法则是 a.e. 等式，不应改写成处处点态相除。

## 多层与失败边界

若 \(\nu\ll\mu_1\ll\mu_2\ll\cdots\ll\lambda\)，可逐层相乘。若中间测度含相对于 \(\lambda\) 的奇异部分，\(d\mu/d\lambda\) 不存在，必须先分解，只对绝对连续部分使用链式规则。

## 迁移

概率密度换参考测度、权测度和条件密度计算都可按“先写三种测度的集合积分表示，再用唯一性”处理。
