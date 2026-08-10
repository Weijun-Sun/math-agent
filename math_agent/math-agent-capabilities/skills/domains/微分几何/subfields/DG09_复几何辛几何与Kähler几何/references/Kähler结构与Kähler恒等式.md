# Kähler 结构与 Kähler 恒等式

## 结构判定

Hermitian 流形 ((M,J,g)) 的基本二形式 ω(X,Y)=g(JX,Y)。Kähler 条件为 (J) 可积且 (d\omega=0)，等价于 Levi--Civita 联络满足 \(\nabla J=0)。

## 工具链

定义 (L(\alpha)=\omega\wedge\alpha) 及其伴随 Λ；在完备/紧致 Kähler 流形上利用
$
[\Lambda,\partial]=i\bar\partial^*,qquad [\Lambda,\bar\partial]=-i\partial^*
$
得到 Laplace 恒等式 Δd=2Δ∂=2Δ∂̄，并推出 Hodge 分解和 (h^{p,q}=h^{q,p})。

## 解题流程

先验证兼容性，再用闭性做积分分部；涉及调和形式时说明紧致性。若题目要求 Hard Lefschetz，需使用紧致 Kähler 与 sl(2) 表示结构，不能从 (d\omega=0) 单独推出。

## 识别信号

出现 Hermitian 度量、基本二形式闭、∇J=0、Hodge 数、Kähler 恒等式或 Hard Lefschetz 时调用。

## 选择路线

先验证 J、g、ω 相容和 dω=0；调和形式问题用 Kähler Laplacian 恒等式；上同调维数问题用 Hodge 分解、共轭和 Lefschetz sl(2)。

## 推导/计算骨架

定义 L=ω wedge 和 Λ，利用联络保持 J 推导交换子恒等式，再把 d、∂、∂bar 的 Laplacian 联系起来。紧致性使积分分部和调和代表存在。

## 检查与失败条件

dω=0 不自动保证复结构可积；非紧流形的 Hodge 分解需完备/边界条件。Hard Lefschetz 不能从局部闭性推出，需紧致 Kähler。

## 高难题启发

Kähler 条件把复分析、辛形式和黎曼 Laplace 三套工具锁定在一起；看到其中任意两套结构，先检查是否能升级到第三套。
