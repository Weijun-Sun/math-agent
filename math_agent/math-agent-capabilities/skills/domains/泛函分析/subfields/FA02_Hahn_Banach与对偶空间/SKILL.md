---
name: fa02-hahn-banach-dual
description: 泛函分析 FA02 子领域。用于 Hahn-Banach 延拓定理、保范延拓、对偶空间泛函构造、距离泛函、可分性传递。基于 8.12 实测校准。
---

# FA02_Hahn_Banach与对偶空间

本子领域包含 4 个方法族。具体方法文件名不加编号前缀。

## 方法文件

- [Hahn_Banach延拓定理](references/Hahn_Banach延拓定理.md)
- [距离泛函与分离](references/距离泛函与分离.md)
- [对偶空间与可分性](references/对偶空间与可分性.md)
- [泛函构造技巧](references/泛函构造技巧.md)

## 使用方式

先判断题目目标：证延拓存在、构造保范泛函、证距离泛函、证对偶可分。**Hahn-Banach 是"延拓 + 控制"的万能工具**，距离泛函用"商空间 + 保范延拓"。

## 实测覆盖

| 题目类型 | 结果 |
|----------|------|
| Hahn-Banach 延拓定理证明 | verified 正确 |
| 闭子空间 E 外点 x，证存在 φ（‖φ‖=1, φ\|E=0, φ(x)=dist(x,E)）| recovered 正确 |
| Y 真子空间，等价于 Y 闭 | recovered 正确 |
| T 逐泛函连续 → T 有界（对偶传递）| forced 正确 |
| Y^* 可分 → X^* 可分（T 核零）| recovered 正确 |

**关键经验**：距离泛函题需两步——商空间 Hahn-Banach + 保范延拓；对偶传递题用"二次对偶"或 Steinhaus。见 [距离泛函与分离](references/距离泛函与分离.md) 报错纠错。
