# 乘积测度与Fubini (MT08)

> L1 域：MT_测度积分 | 教材单元：乘积测度与Fubini

## 一、子域能力边界 (Boundary Scope)
- **核心定位**：乘积σ代数, 乘积测度, Fubini定理, Tonelli正部定理, 截面可测性
- **边界声明**：极限交换与参数积分族归入 MT05；二重积分数值计算（重积分技巧）归入 MA L2_08。

## 二、默认基础方法层 (Base Methods)
```
基础工具提醒：乘积σ代数构造, 截面可测性与截面定理, Fubini-Tonelli 正部交换, 可积性回推(固定一条截面), 测度有限性检查
```

## 三、常见解题反模式与陷阱 (Anti-Patterns / Pitfalls)
- ❌ **陷阱**：对带符号函数直接用 Fubini（必须先用 Tonelli 验证正部可积）
- ❌ **陷阱**：截面定理给出"几乎每条截面可测"，误当"每条"使用
- ❌ **陷阱**：二重积分交换次序时忽略测度有限性条件
- ❌ **陷阱**：从 f(x,y) 可积回推 g(x) 可积时，忘记利用固定 y0 的截面

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Fubini定理与可积性回推.md`](references/Fubini定理与可积性回推.md) | 截面L1回推原函数可积 | 二元可积推出单变元可积、固定截面 |
| [`Fubini-Tonelli正部定理与参数积分族.md`](references/Fubini-Tonelli正部定理与参数积分族.md) | Tonelli 正部交换 | 非负函数二重积分交换、参数积分族 |
| [`乘积测度构造与截面可测性.md`](references/乘积测度构造与截面可测性.md) | 乘积测度与截面定理 | 乘积σ代数、截面可测、测度完备化 |


## 三、实战技能卡列表 (References)
- [Fubini-Tonelli正部定理与参数积分族](references/Fubini-Tonelli正部定理与参数积分族.md)
- [Fubini定理与可积性回推](references/Fubini定理与可积性回推.md)
- [乘积测度与Fubini核心定理与标准化推导](references/乘积测度与Fubini核心定理与标准化推导.md)
- [乘积测度构造与截面可测性](references/乘积测度构造与截面可测性.md)
