# Bochner、Hodge 与 Laplace--Beltrami

## 核心恒等式

函数的 Bochner 公式（取 \(\Delta=\operatorname{div}\nabla\) 约定）为
$
\frac12\Delta|\nabla f|^2=|\nabla^2f|^2+\langle\nabla f,\nabla\Delta f\rangle+\operatorname{Ric}(\nabla f,\nabla f).
$
对 1-形式/张量有 Weitzenböck 分解：Hodge Laplacian = 粗 Laplacian + 曲率作用。

## 证明/应用流程

1. 先固定 Laplace 符号，并用协变导数交换公式展开 \(\Delta|\nabla f|^2\)。
2. 在紧致无边流形积分，梯度项通过 Stokes 消失，曲率符号给调和函数/形式的刚性。
3. 若 Ricci ≥0，调和 1-形式满足 \(\nabla\alpha=0\)；正点曲率进一步迫使 α=0，从而控制第一 Betti 数。
4. 对特征值题把 \(\int|\nabla f|^2\) 与 \(\int f^2\) 做 Rayleigh 商，结合 Poincaré/最大原理。

## 边界

有边界时必须指定绝对/相对边界条件；非紧流形需衰减或积分可积。曲率项符号错一次会把“无调和形式”结论完全反过来。

## 识别信号

出现 Bochner 公式、Ricci 符号、调和函数/形式、第一 Betti 数、Laplace--Beltrami 特征值或刚性结论时调用。

## 选择路线

函数问题用梯度 Bochner；1-形式/微分形式用 Weitzenböck；紧致无边时积分消掉 Laplace 项；特征值问题用 Rayleigh 商和第一特征函数。

## 推导/计算骨架

先固定 Laplace 符号，交换协变导数得到 Hessian 平方和 Ricci 项；对调和对象积分，非负项迫使平行或消失；边界则加入法向导数项。

## 检查与失败条件

曲率和 Laplace 号约定必须一致；有边界需绝对/相对条件，非紧需衰减。Ricci 非负只能给刚性/维数控制，不能无条件推出所有调和形式为零。

## 高难题启发

Bochner 法的核心是把二阶 PDE 转为“非负平方项 + 曲率符号”；当目标是唯一性、消失或特征值下界时，优先寻找可积分的平方恒等式。
