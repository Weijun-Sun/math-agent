# Riemann 曲率张量计算

## 定义

\[
R(X,Y)Z
=\nabla_X\nabla_YZ-\nabla_Y\nabla_XZ-\nabla_{[X,Y]}Z.
\]
它同时描述协变导数不交换、平行移动路径依赖和测地线二阶偏离。

## 坐标公式

\[
R^\ell{}_{ijk}
=\partial_i\Gamma^\ell_{jk}-\partial_j\Gamma^\ell_{ik}
+\Gamma^m_{jk}\Gamma^\ell_{im}
-\Gamma^m_{ik}\Gamma^\ell_{jm}.
\]
降指标
\[
R_{ijkl}=g_{\ell m}R^m{}_{ijk}.
\]
不同文献可能整体取负，解答开头需声明约定。

## 计算流程

1. 先算非零 \(\Gamma\)；
2. 只计算独立指标组合；
3. 利用曲率张量对称性消去重复项；
4. 在正规坐标点使用 \(\Gamma(p)=0\) 简化，但保留 \(\partial\Gamma(p)\)；
5. 缩并得到 Ricci 或截面曲率；
6. 用常曲率模型和 Bianchi 检查。

## 几何捷径

二维只需一个独立曲率分量；常截面曲率 \(K\) 满足
\[
R(X,Y)Z=K\bigl(g(Y,Z)X-g(X,Z)Y\bigr)
\]
（按符号约定调整）。乘积度量中跨因子平面常有零曲率。

## 指标路线的稳健写法

先固定
\[
R_{ijkl}=g\!\left(R(\partial_i,\partial_j)\partial_k,\partial_l\right).
\]
在此约定下，第一对指标和第二对指标分别反对称，并有成对交换对称性。实际计算推荐：

1. 列出 \(\Gamma^a{}_{bc}\) 的非零表；
2. 对目标 \(R^a{}_{bcd}\) 分开计算导数项与二次项；
3. 立即用 \(R_{abcd}=-R_{bacd}=-R_{abdc}=R_{cdab}\) 生成其余分量；
4. 只在最后一次缩并得到 Ricci 和标量曲率；
5. 用第一 Bianchi 检查循环和，用第二 Bianchi 检查协变导数循环。

若只求点 \(p\) 的曲率，正规坐标令 \(g_{ij}(p)=\delta_{ij}\)、\(\Gamma(p)=0\)，曲率只由度量的二阶 jet 决定；但不能删掉 \(\partial\Gamma(p)\)。这比求整个坐标邻域的联络更高效。

## 结构化度量的路线选择

- **共形平面度量**：先用共形变换公式，通常只需计算 \(\Delta u\)；
- **旋转对称或 warped product**：用活动标架，径向与切向截面分开算；
- **乘积度量**：先分解切空间，混合曲率为零，因子内曲率保留；
- **齐性空间**：在一点利用群不变性确定曲率，再由对称性推广。

## 从曲率到目标量

\[
\operatorname{Ric}_{jk}=g^{i\ell}R_{ijk\ell},\qquad
S=g^{jk}\operatorname{Ric}_{jk},
\]
\[
K(\sigma)=
\frac{R(X,Y,Y,X)}
{g(X,X)g(Y,Y)-g(X,Y)^2}.
\]
若题目要求 Einstein，比较 \(\operatorname{Ric}\) 与 \(g\) 的张量，不要只比较一个坐标分量；若要求常截面曲率，需验证完整的 \(R=K(g\owedge g)\)，单凭标量曲率常数不够。

## 失败保护

- 混用不同教材的曲率指标顺序或整体符号；
- 在正规坐标点把 \(\Gamma(p)=0\) 错当成 \(\partial\Gamma(p)=0\)；
- 只算一个二维分量就断言高维所有截面曲率相同；
- 忽略乘积度量中“因子内平面”和“混合平面”的区别；
- 把 Ricci-flat、标量平坦和 Riemann-flat 混为同一条件。
