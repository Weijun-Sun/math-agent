---
name: d10-coding-information
description: 离散数学 D10 子领域。用于编码表示、Huffman 最优码、前缀码、Kraft 不等式、唯一可译码、有限译码延迟、信息下界与压缩、Hamming 距离、检错纠错、奇偶校验、校验和、球填充与 Hamming 界、数字图像/视频存储编码等题目。
---

# D10 编码与信息

本子领域处理“信息如何表示、压缩、校验、纠错以及需要多少符号/比特”的题目。不要把这类题只当成普通计数；核心通常是码字树、译码唯一性、决策树信息下界、距离球、校验约束或媒体采样格式。

## 方法文件

- [编码表示](references/编码表示.md)
- [信息下界与压缩](references/信息下界与压缩.md)
- [Huffman](references/Huffman.md)
- [前缀码与Kraft](references/前缀码与Kraft.md)
- [唯一可译码](references/唯一可译码.md)
- [Hamming距离](references/Hamming距离.md)
- [检错与纠错](references/检错与纠错.md)
- [奇偶校验](references/奇偶校验.md)
- [球填充与Hamming界](references/球填充与Hamming界.md)

## 快速路由

- RGB/YCbCr、像素、帧大小、比特率、链码、简单替换编码：读 `编码表示`。
- 问“至少多少个问题/比特/符号”、压缩极限、决策树下界：读 `信息下界与压缩`。
- 给概率分布求最小平均码长、判断是否可能为 Huffman 码：读 `Huffman`。
- 前缀条件、码长是否存在前缀码、Kraft 等式/不等式：读 `前缀码与Kraft`。
- 非前缀码但可能唯一译码、有限译码延迟、Sardinas-Patterson：读 `唯一可译码`。
- 比较码字差异、最小距离、码空间几何：读 `Hamming距离`。
- 已知最小距离问能检几错纠几错、综合错误模型：读 `检错与纠错`。
- 单/双/总体奇偶校验、IPv4 checksum 类校验：读 `奇偶校验`。
- Hamming 界、球填充、完美码、码字数量上界：读 `球填充与Hamming界`。
