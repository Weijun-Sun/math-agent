---
name: pde08-weak-variational-sobolev-spectral
description: 偏微分方程 PDE08 子领域。用于弱解、变分法、Sobolev 与谱问题等题型；根据具体题目信号读取 references 中的方法文件。
---

# PDE08_弱解变分与谱理论

本子领域包含 9 个方法/定理族。具体方法文件名不加 `M01_` 等编号前缀。

## 方法文件

- [乘测试函数并积分](references/乘测试函数并积分.md)
- [Green公式_分部积分得到弱形式](references/Green公式_分部积分得到弱形式.md)
- [选择H_0^1或H^1测试空间](references/选择H_0^1或H^1测试空间.md)
- [构造双线性型a(u,v)](references/构造双线性型a(u,v).md)
- [双线性型有界性证明](references/双线性型有界性证明.md)
- [强制性coercivity证明](references/强制性coercivity证明.md)
- [Lax_Milgram存在唯一性](references/Lax_Milgram存在唯一性.md)
- [Rayleigh商变分刻画](references/Rayleigh商变分刻画.md)
- [Laplace第一特征值基本性质](references/Laplace第一特征值基本性质.md)

## 使用方式

先判断 PDE 类型、区域、初始/边界条件和题目目标，再只加载主方法和必要辅助方法。输出时必须检查初边值条件、相容性和唯一性边界。
