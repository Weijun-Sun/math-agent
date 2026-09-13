# 微分方程数值解调度中枢 (SKILL.md)

## 一、子域基本信息与边界
- **所属学科域**：`NU_数值分析`
- **二级子域名称**：`微分方程数值解`
- **教材对应单元**：`常微分方程数值解法`
- **核心关键词**：数值分析, 常微分方程, Euler方法, 局部截断误差, Runge-Kutta, 稳定性, 线性多步法, 刚性方程

## 二、基础通法清单 (Base Methods)
- **Euler 方法与局部截断误差**
- **Runge-Kutta 方法（二阶/四阶）**
- **绝对稳定性与绝对稳定域分析**
- **线性多步法（Adams 系列）**
- **刚性方程与 A-稳定性**

## 三、常见解题误区与避坑指南 (Pitfalls)
- 局部截断误差与全局误差的阶差 1（全局 = 局部 − 1）；
- 显式方法对刚性方程步长受稳定性限制（绝对稳定域有限）；
- 线性多步法的收敛需要相容性与零稳定性两者都满足（Dahlquist 等价定理）；
- 改进 Euler/梯形公式为隐式，需迭代求解。

## 四、下属实战解题技能卡清单 (Card Manifest)
| 技能卡文件名 | 核心技能与方法 | 触发关键词/识别特征 |
|---|---|---|
| [`Euler方法与局部截断误差.md`](references/Euler方法与局部截断误差.md) | Euler 方法、局部截断误差、全局误差 | Euler 格式 y_{n+1}=y_n+h f、局部截断误差 O(h^2)、一阶方法 |
| [`Runge-Kutta方法与稳定性.md`](references/Runge-Kutta方法与稳定性.md) | 二阶/四阶 RK、绝对稳定域 | RK4、改进 Euler、Butcher 表、稳定函数 R(z)、绝对稳定域 |
| [`线性多步法与刚性方程.md`](references/线性多步法与刚性方程.md) | 线性多步法、Adams 方法、A-稳定、刚性方程 | Adams-Bashforth/Moulton、零稳定性、A-稳定、刚性、Dahlquist |


## 三、实战技能卡列表 (References)
- [Euler方法与局部截断误差](references/Euler方法与局部截断误差.md)
- [Runge-Kutta方法与稳定性](references/Runge-Kutta方法与稳定性.md)
- [微分方程数值解核心定理与标准化推导](references/微分方程数值解核心定理与标准化推导.md)
- [线性多步法与刚性方程](references/线性多步法与刚性方程.md)
