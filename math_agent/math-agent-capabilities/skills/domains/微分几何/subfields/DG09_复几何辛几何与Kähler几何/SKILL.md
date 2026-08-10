---
name: dg09-complex-symplectic-kahler-geometry
description: 复结构、(p,q) 形式、黎曼曲面、Riemann--Roch、Riemann--Hurwitz、辛形式、Darboux、Hamilton 流、动量映射、辛约化、Lagrange 子流形、Kähler 恒等式和 Calabi--Yau 特殊 Holonomy 能力卡。用于解决复/辛/Kähler 几何的结构判定、局部标准形、拓扑约束和变分问题。
---

# DG09 复几何、辛几何与 Kähler 几何

## 统一分流

看到 (J^2=-I) 先问“几乎复还是可积复”；看到闭非退化二形式先走辛路线；若 (g,J,\omega) 相容且 (d\omega=0)，可同时使用 Kähler 的 Hodge 与复分析工具。复曲线问题优先度数/亏格和 Riemann--Roch，而非局部坐标硬算。

## 路由

- 可积性：`复结构与可积性判定.md`；类型分解：`pq型微分形式分解.md`。
- 曲线：`黎曼曲面与复曲线.md`、`Riemann_Hurwitz.md`、`Riemann_Roch.md`。
- 辛：`辛形式判定.md`、`Darboux定理.md`、`Hamilton向量场与Hamilton流.md`、`动量映射与辛约化.md`、`Lagrange子流形.md`。
- Kähler/Calabi–Yau：`Kähler结构与Kähler恒等式.md`、`Calabi_Yau_特殊Holonomy与J全纯方法.md`。

## 解题协议

1. 写清维数、正则性、定向、紧致性、边界和复/辛符号约定。
2. 结构判定先验证代数条件，再验证微分闭性或 Nijenhuis 张量；不要从坐标形式直接猜全局结构。
3. 对群作用先验证保持结构，再计算动量映射的常数约定和约化正则值。
4. 对积分/维数结论说明紧致无边或适当衰减；对 Calabi–Yau 结论区分“存在全纯体积形式”“Ricci 平坦”“Holonomy 恰为 SU(n)”。

## 失败保护

- (d\omega=0) 只定义辛结构，不保证存在复结构；Kähler 还需可积的 (J) 和正定兼容度量。
- Riemann--Roch 的 (h^0-h^1) 不等于 (h^0)；需用 Serre 对偶或度数消失判据。
- Hamilton 向量场的符号 (\iota_X\omega=\pm dH) 会改变流方向，必须声明。

## 方法卡执行协议

先用“识别信号”判定走复、辛或 Kähler 分支，再按“选择路线 → 推导/计算骨架 → 检查与失败条件 → 高难题启发”完成。凡涉及约化、Riemann--Roch 或 Calabi--Yau，必须显式核对正则值、紧致性、度数和 Holonomy 的额外假设。
