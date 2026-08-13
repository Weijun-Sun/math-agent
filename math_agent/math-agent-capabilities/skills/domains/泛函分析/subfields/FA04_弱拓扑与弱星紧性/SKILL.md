---
name: fa04-weak-topology-weak-star
description: 泛函分析 FA04 子领域。用于弱收敛、弱*收敛、Banach-Alaoglu、紧性判断、可分离对偶、弱收敛保持性判断题。基于 8.12 实测校准。
---

# FA04_弱拓扑与弱星紧性

本子领域包含 4 个方法族。具体方法文件名不加编号前缀。

## 方法文件

- [Banach_Alaoglu与弱星紧性](references/Banach_Alaoglu与弱星紧性.md)
- [弱收敛与弱星收敛](references/弱收敛与弱星收敛.md)
- [紧性判断](references/紧性判断.md)
- [弱收敛保持性判断题](references/弱收敛保持性判断题.md)

## 使用方式

先判断题目目标：证弱*紧、判弱/弱*收敛、判紧性、判断题（运算是否保弱收敛）。**弱*紧用 Tychonoff 乘积；紧性判断用 Arzela-Ascoli 或定义；判断题构造反例**。

## 实测覆盖

| 题目类型 | 结果 |
|----------|------|
| Banach-Alaoglu（对偶单位球弱*紧）| verified 正确 |
| L∞ 中 S 的闭包 norm 紧（判断题）| forced 正确（False）|
| fn 弱收敛 ⟹ fn² 弱收敛？（判断题）| forced 正确（False）|
| Lp 对偶的弱*收敛构造 | forced 正确 |

**关键经验**：判断题（weak convergence 保持性、闭包紧性）是易错点——需构造反例，不能凭直觉。见 [弱收敛保持性判断题](references/弱收敛保持性判断题.md) 报错纠错。
