# Pontryagin 类

## 定义

实丛 (E) 的 Pontryagin 类用复化 (E_\mathbb C) 定义：
$
p_i(E)=(-1)^i c_{2i}(E_\mathbb C).
$
它位于 (H^{4i}(M;\mathbb Z))，有 Whitney 乘法和拉回自然性。

## 计算策略

把结构群约化到 (SO(r))，在 Chern--Weil 层用 (\operatorname{tr}(F^{2i})) 或不变多项式表达；低阶时 (p_1) 与 (-\frac1{8\pi^2}\operatorname{tr}(F\wedge F))（按约定）相关。分裂原理下形式根成对出现，奇次 Chern 类消失。

## 用法

四维题常把 (p_1) 与交叉形式、Signature 定理或 Yang--Mills 能量联系；先确认闭定向四流形和归一化。Pontryagin 类是光滑结构不变量但一般不是完整分类不变量。

## 维数与归一化检查

只有 4i 次上同调能承载 pi，在低维题中许多类因维数原因自动为零。四维闭定向流形可用 Hirzebruch Signature 公式把 p1 与交叉形式的 signature 联系；这要求光滑定向和正确的 8pi^2 归一化。将实丛复化时要记住共轭根成对出现，因此奇次 Chern 类消失。

## 识别信号

出现实丛、四次上同调、交叉形式、signature、实丛复化或 SO 结构群时调用；不要把 p_i 与 mod-2 的 w_i 混算。

## 选择路线

低维优先算 p1；曲率给出时走 Chern--Weil；给拓扑四流形时走分裂原理/Signature 定理；给总类关系时使用 Whitney 乘法和自然性。

## 推导/计算骨架

先复化 E 得 c_{2i}(E_C)，乘以 (-1)^i；或用 tr(F^(2i)) 的不变多项式。检查次数后与基本类配对，最后用交叉形式或能量恒等式解释积分。

## 检查与失败条件

Pontryagin 类只在 4i 次出现；8pi^2 的系数受曲率矩阵约定影响。p1=0 不能推出平坦或可平凡化，Signature 公式还需闭定向四流形。

## 高难题启发

看到四维 Yang--Mills 能量时，先拆 (F=F^++F^-)，拓扑项给下界，p1 负责记录无法由局部规范消除的全局扇区。
