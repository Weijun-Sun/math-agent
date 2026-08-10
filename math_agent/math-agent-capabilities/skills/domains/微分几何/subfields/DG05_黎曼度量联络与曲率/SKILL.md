---
name: dg05-riemannian-metrics-connections-curvature
description: 黎曼度量、联络与曲率的完整解题能力卡。用于处理黎曼度量的长度/面积/体积、Christoffel符号、Koszul公式、Levi-Civita联络、协变导数、平行移动、测地线、Riemann曲率、Ricci/标量/截面/Weyl曲率、Cartan活动标架、Bianchi恒等式和Ricci恒等式。遇到度量计算、测地线方程、曲率张量、比较几何或联络结构方程时使用。
---

# DG05 黎曼度量、联络与曲率

## 一条贯通主线

黎曼几何的解题链不是“先背 Christoffel 公式，再硬算曲率”，而是：

\[
g
\longrightarrow
\nabla
\longrightarrow
\text{测地线/平行移动}
\longrightarrow
R
\longrightarrow
\operatorname{Ric},\ S,\ K,\ W.
\]

度量 \(g\) 给出长度、角度和体积；Levi-Civita 联络 \(\nabla\) 是唯一与 \(g\) 相容且无挠的微分规则；曲率 \(R\) 衡量协变导数交换失败、平行移动的路径依赖和测地线发散。解题时要始终说明自己处于这条链的哪一层。

## 题面路由

- 长度、面积、体积、诱导度量 → `黎曼度量_长度_面积与体积.md`
- \(\Gamma^k_{ij}\)、坐标计算 → `Christoffel符号计算.md`
- 无挠、度量相容、唯一性 → `Koszul公式.md`、`Levi_Civita联络.md`
- \(\nabla_XY\)、平行移动、测地线 → `协变导数与平行移动.md`
- \(R(X,Y)Z\)、坐标曲率 → `Riemann曲率张量计算.md`
- 截面、Ricci、标量、Weyl、Einstein → `截面_Ricci_标量_Weyl曲率.md`
- 曲率对称性、Ricci 恒等式 → `曲率张量对称性与Ricci恒等式.md`
- Bianchi、结构方程、活动标架 → `Bianchi恒等式.md`、`Cartan结构方程与活动标架.md`
- Jacobi 场、共轭点、Bonnet–Myers、Cartan–Hadamard、Rauch、Bishop–Gromov 的完整比较证明 → 转交 DG06；本卡只提供曲率/联络输入。

## 统一计算流程

### 坐标路线

给定
\[
g=g_{ij}(x)\,dx^i dx^j,
\]
按顺序：

1. 写矩阵 \(G=(g_{ij})\) 和逆矩阵 \(G^{-1}=(g^{ij})\)；
2. 用 Christoffel 公式求 \(\Gamma^k_{ij}\)；
3. 测地线用
\[
\ddot x^k+\Gamma^k_{ij}\dot x^i\dot x^j=0;
\]
4. 曲率用
\[
R^\ell{}_{ijk}
=\partial_i\Gamma^\ell_{jk}-\partial_j\Gamma^\ell_{ik}
+\Gamma^m_{jk}\Gamma^\ell_{im}
-\Gamma^m_{ik}\Gamma^\ell_{jm};
\]
5. 缩并得到 Ricci、标量和截面曲率；
6. 用对称性、常曲率模型或 Bianchi 恒等式检查。

### 几何/活动标架路线

若度量有对称性或坐标很复杂，选局部正交标架 \(\{e_i\}\)，求联络 1-形式 \(\omega^i{}_j\)，再用 Cartan 方程计算曲率 2-形式。活动标架路线的优势是避免大量坐标指标，并直接暴露曲率的几何结构。

### 证明/计算模式切换

- **只求定义或单个分量**：固定符号约定，使用最短坐标或正规坐标路线；
- **证明存在唯一性**：使用 Koszul 公式和非退化性，不要展开坐标；
- **出现对称性、乘积或旋转结构**：先分解切空间/选活动标架，再计算代表分量；
- **出现二阶协变导数交换**：直接调用 Ricci 恒等式；
- **出现“守恒”“散度为零”**：优先检查第二 Bianchi 的缩并；
- **出现紧致性与 Ricci 符号**：把曲率输入交给 Bochner/比较几何路线，并显式检查边界与完备性。

## 关键概念的分流

- \(\nabla_{\dot\gamma}\dot\gamma=0\)：测地线；
- \(\nabla_{\dot\gamma}V=0\)：沿曲线平行移动；
- \(R=0\)：局部平坦，但全局可能有非平凡拓扑；
- 所有截面曲率相同：常截面曲率空间；
- \(\operatorname{Ric}=\lambda g\)：Einstein 条件；
- \(W=0\)（维数至少 4）：共形平坦的曲率障碍消失。

不要把 \(R=0\)、\(\operatorname{Ric}=0\)、\(S=0\)、\(K=0\) 混为一谈；它们是不同强度的条件。

## 证明主线

- **Levi-Civita 唯一性**：由度量相容和无挠反复置换内积，推出 Koszul 公式，从而唯一确定 \(\nabla\)；
- **平行移动保长度**：对 \(g(V,V)\) 沿曲线求导；
- **Riemann 曲率对称性**：利用度量相容、无挠和 Bianchi；
- **Ricci 恒等式**：二阶协变导数交换的误差就是曲率作用；
- **Bianchi**：把曲率定义展开，利用 Jacobi 恒等式和无挠性；
- **比较几何**：将 Jacobi 场方程与模型空间 ODE 比较，得到长度、共轭点、直径或体积控制。

## 高难题启发

1. 先找坐标/标架对称性；不要默认坐标法是最短的。
2. 只问某点曲率时，可选正规坐标使 \(\Gamma(p)=0\)，但不能把曲率也误当成零；曲率还依赖 \(\partial\Gamma(p)\)。
3. 产品度量题先分解切空间，混合二维平面的截面曲率常为零。
4. Einstein/常曲率题先做张量缩并和特征值比较，不要逐分量蛮算。
5. 平行移动和 holonomy 题，把闭曲线平行移动看作曲率累积的整体效应。
6. 正 Ricci 下界、非正截面曲率等整体结论必须同时检查完备性。
7. 曲率张量的数值结果必须通过至少一种独立检查：对称性、Bianchi、模型空间、坐标变换或长度守恒。

## 常见错误

- 忘记 \(g^{ij}\) 是 \(g_{ij}\) 的逆矩阵；
- Christoffel 上下标位置混乱；
- 把 \(\Gamma=0\) 在一点误读为流形平坦；
- 把测地线的普通二阶导数当作协变二阶导数；
- 只写曲率定义，不说明缩并约定；
- 忽略 Riemann 张量不同教材的符号约定；
- 使用 Bonnet–Myers、Cartan–Hadamard 等定理时漏掉完备性。

## 输出要求

最终答案应明确度量矩阵、坐标/标架选择、联络约定、曲率张量符号、缩并方式、完备性或维数假设，以及计算结果的几何含义。
