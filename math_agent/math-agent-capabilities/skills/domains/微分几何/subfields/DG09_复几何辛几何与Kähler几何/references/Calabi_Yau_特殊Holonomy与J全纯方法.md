# Calabi--Yau、特殊 Holonomy 与 J-全纯方法

## 结构分层

Calabi--Yau 常指紧致 Kähler 流形 (c_1=0)（等价于典范丛平凡的附加条件需说明），Yau 定理在给定 Kähler 类中解复 Monge--Ampère 方程得到 Ricci 平坦度量。Holonomy 包含于 SU(n) 还需平行复结构和全纯体积形式；Holonomy 恰为 SU(n) 要排除进一步分解。

## 解题流程

1. 先从 (c_1)、Ricci 形式和典范丛判断是否具备 Calabi--Yau 入口。
2. 写 Kähler 势 (\omega'=\omega+i\partial\bar\partial\varphi)，把 Ricci 平坦化转成 Monge--Ampère 方程，并检查积分归一化。
3. J-全纯曲线满足 (du\circ j=J\circ du)；能量等于辛面积时得到正性与紧性工具。
4. 特殊 Holonomy 题用平行张量/旋量的存在说明 holonomy 降低，再检查不可约性。

## 边界

“c1=0”不自动给单连通或 Holonomy 恰为 SU(n)；平坦复环面、乘积和有限商是重要例外。非紧情形需额外增长和边界条件。

## 识别信号

出现 c1=0、Ricci 平坦、SU(n) Holonomy、全纯体积形式、复 Monge--Ampere 或 J-全纯曲线时调用。

## 选择路线

先判典范丛/第一 Chern 类；给定 Kähler 类时用势函数和 Yau 方程；Holonomy 问题寻找平行张量并排除乘积；J-全纯曲线用能量-辛面积恒等式。

## 推导/计算骨架

写 omega'=omega+i d dbar phi，把 Ricci 形式等于零转为 Monge--Ampere，并满足积分归一化。J-全纯条件是 du∘j=J∘du，二阶线性化后使用椭圆估计。

## 检查与失败条件

c1=0 不等于 Holonomy 恰为 SU(n)，也不保证单连通；非紧情形需增长/边界条件。J-全纯曲线正则性和紧性不是形式定义自动给出。

## 高难题启发

把“特殊 Holonomy”视为平行张量存在问题；把 Ricci 平坦化视为一个有归一化的椭圆 PDE，而不是只引用结论。
