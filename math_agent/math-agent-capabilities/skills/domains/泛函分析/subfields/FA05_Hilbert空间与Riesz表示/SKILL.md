---
name: fa05-hilbert-riesz
description: 泛函分析 FA05 子领域。用于 Riesz 表示定理、内积与二次型、正交基与 Fourier 展开、最佳逼近、不可分 Hilbert 空间。基于 8.12 实测校准。
---

# FA05_Hilbert空间与Riesz表示

本子领域包含 4 个方法族。具体方法文件名不加编号前缀。

## 方法文件

- [Riesz表示定理](references/Riesz表示定理.md)
- [正交基与Fourier展开](references/正交基与Fourier展开.md)
- [最佳逼近与投影](references/最佳逼近与投影.md)
- [不可分Hilbert空间](references/不可分Hilbert空间.md)

## 使用方式

先判断题目目标：证 Riesz 表示、证正交基展开、证最佳逼近、证不可分。**Riesz 表示是 Hilbert 对偶的钥匙**；正交基用 Gram-Schmidt + 稠密子集。

## 实测覆盖

| 题目类型 | 结果 |
|----------|------|
| Riesz 表示定理证明 | verified/recovered 正确 |
| 可分 Hilbert 可数正交基 + Fourier 展开 | recovered 正确 |
| 最佳逼近（极小化序列收敛）| recovered 正确 |
| 调和函数生成空间不可分 | verified 正确 |
| 自伴算子二次型 ‖q‖=‖A‖ | verified 正确 |

**关键经验**：Riesz 表示与正交基证明较稳定；最佳逼近用平行四边形恒等式。见 [最佳逼近与投影](references/最佳逼近与投影.md) 报错纠错。
