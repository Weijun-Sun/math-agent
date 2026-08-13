---
name: functional-analysis
description: 泛函分析能力域。用于范数与完备性、Hahn-Banach 与对偶空间、三大基本定理（一致有界/开映射/闭图像）、弱拓扑与弱星紧性、Hilbert 空间与 Riesz 表示、紧算子与 Fredholm 理论、谱理论、经典空间与积分算子。基于 8.12 泛函分析 59 题实测校准。
---

# 泛函分析

处理 functional analysis。先按题目核心目标进入 FA01-FA08 子领域，再读取对应 `references/` 中的具体方法文件。每张方法卡含七板块：适用信号 → 核心解题思想 → 标准流程 → 高难题启发（配例题）→ 易错点 → **报错纠错（实测记录+纠错方法）** → 输出检查。跨类通用方法见 `shared-methods/`。

## 子领域

- [FA01_范数与完备性](subfields/FA01_范数与完备性/SKILL.md)：赋范空间完备性、Banach 空间、两范数等价、等距点集。
- [FA02_Hahn_Banach与对偶空间](subfields/FA02_Hahn_Banach与对偶空间/SKILL.md)：Hahn-Banach 延拓、保范延拓、对偶空间泛函构造、可分性。
- [FA03_三大基本定理](subfields/FA03_三大基本定理/SKILL.md)：一致有界原理（Banach-Steinhaus）、开映射定理、Banach 逆算子定理、闭图像定理、双线性型连续。
- [FA04_弱拓扑与弱星紧性](subfields/FA04_弱拓扑与弱星紧性/SKILL.md)：弱收敛、弱*收敛、Banach-Alaoglu、紧性判断、可分离对偶。
- [FA05_Hilbert空间与Riesz表示](subfields/FA05_Hilbert空间与Riesz表示/SKILL.md)：Riesz 表示、内积与二次型、正交基、最佳逼近、不可分 Hilbert 空间。
- [FA06_紧算子与Fredholm理论](subfields/FA06_紧算子与Fredholm理论/SKILL.md)：紧算子判定、Arzela-Ascoli、对角/加权移位算子、伴随紧、Fredholm 二择一。
- [FA07_谱理论](subfields/FA07_谱理论/SKILL.md)：谱与谱点分类、自伴算子、紧自伴谱定理、谱半径、近似点谱、Cesàro 算子。
- [FA08_经典空间与积分算子](subfields/FA08_经典空间与积分算子/SKILL.md)：C/K/Lp 空间性质、积分算子、Volterra 算子、Lp 对偶、Riesz 表示（Lp 版本）。

## 总路由

- 完备性、范数等价、等距点集：FA01。
- 延拓、泛函存在、对偶构造、可分性：FA02。
- 逐点有界→一致有界、开映射、逆算子、闭图像、双线性连续：FA03。
- 弱/弱*收敛、弱*紧、紧性、判断题：FA04。
- Hilbert 内积、Riesz、正交基、最佳逼近：FA05。
- 紧算子、Fredholm、伴随紧、紧自伴：FA06。
- 谱、特征值、谱半径、近似点谱、谱分解：FA07。
- 具体空间（C、Lp、c0）、积分算子、Volterra：FA08。

## 关键边界

- 一致有界原理 → FA03；弱*紧性 → FA04（Alaoglu）。
- Riesz 表示（Hilbert）→ FA05；Lp 对偶（Riesz 的 Lp 版本）→ FA08。
- 紧算子判定 + Fredholm → FA06；紧自伴谱定理/谱分解 → FA07。
- 谱半径、特征值、谱点分类 → FA07（含 Cesàro 类算子）。
- 判断题（弱收敛保持性、闭包紧性）→ FA04。
- 积分算子（Volterra、Hilbert-Schmidt）→ FA06/FA08。

## 报错纠错总览

实测 59 题暴露的高频错误（详见各方法卡"报错纠错"板块）：
- **Cesàro 算子的特征值漏判**（FA07）：`Au(t)=(1/t)∫_0^t u` 的特征值恰为 `(0,1]`（非无特征值），λ=0 是连续谱。见 [Cesàro与平均算子](subfields/FA07_谱理论/references/Cesàro与平均算子.md)。
- **等距点集→正交系的构造卡死**（FA01）：无穷维 Hilbert 等距点集构造 y 使缩放后正交，需要"平行四边形/减法"构造而非硬解，常因计划不当而 BLOCKED。见 [等距点集与正交化](subfields/FA01_范数与完备性/references/等距点集与正交化.md)。
- **紧算子判定工具选择**（FA06/FA08）：Volterra 用 Arzela-Ascoli（等度连续），对角算子用"有限秩逼近 + 对角线趋于 0"。方法选错会卡住。
- **弱收敛判断题**（FA04）：`fn` 弱收敛不蕴含 `fn²` 弱收敛——需构造反例，勿凭直觉。
