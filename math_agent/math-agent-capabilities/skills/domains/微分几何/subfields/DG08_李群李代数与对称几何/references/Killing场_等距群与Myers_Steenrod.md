# Killing 场、等距群与 Myers--Steenrod

## 局部判定

向量场 \(X\) 为 Killing 场当且仅当 \(\mathcal L_Xg=0\)，等价于 Killing 方程
\[
\nabla_iX_j+\nabla_jX_i=0.
\]
由 Cartan 公式可把它解释为流的局部等距。若 \(X\) 是 Killing，沿测地线 \(g(X,\dot\gamma)\) 守恒，并满足 \(\nabla_{\dot\gamma}^2X+R(X,\dot\gamma)\dot\gamma=0\)。

## 解题流程

1. 写度量的 Lie 导数或协变形式，解一阶过定方程。
2. 检查解的完备性；紧流形上的光滑向量场完备，非紧情形需估计流线不逃逸。
3. 等距群 \(\operatorname{Isom}(M,g)\) 在紧致或完备条件下是有限维 Lie 群（Myers--Steenrod）；用其 Lie 代数识别所有 Killing 场。

## 陷阱

一个 Killing 场的局部流可能不能定义全局群作用；等距群的离散分支不能只用 Killing 场看到。证明“所有等距”时需处理群拓扑和光滑结构。

## 识别信号

出现 Killing 方程、等距流、等距群维数、Myers--Steenrod 或“守恒动量”时调用；局部向量场问题不自动给全局群作用。

## 选择路线

坐标度量简单时解 Lie 导数方程；有对称群时从群作用生成场；要证明流完备，使用紧致性或增长估计；要描述全部等距，再处理等距群的离散分支。

## 推导/计算骨架

由 L_X g=0 得协变 Killing 方程；沿测地线求导得到二阶曲率方程，并推出 g(X,gamma') 守恒。完备黎曼流形的等距群是 Lie 群，单位元切空间正是 Killing 场。

## 检查与失败条件

Killing 场的局部解可能爆炸；等距群的离散成分不能由 Lie 代数检测。注意 Lie 导数、协变导数和流的左/右作用约定。

## 高难题启发

把“守恒量”反向解释为 Killing 场；当方程看似没有积分时，先寻找度量的连续对称性，常能把几何 ODE 降阶。
