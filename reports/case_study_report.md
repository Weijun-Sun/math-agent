# 智能体数学解题典型案例与错因归因分析报告

> 本报告自动抽样 10 组代表性错题案例，按“运行摘要”与“调试数据”双层架构进行归因分析。

## 案例 1: [DISCRETE-HELL-000] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$\\frac{179}{250}$']`
- **模型预测 (Pred)**: `\frac{179}{250}`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> execute -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize`
- **工具调用汇总**: `工具 [definite_integral] -> 状态: success, 结果: 1/3000; 工具 [definite_integral] -> 状态: success, 结果: 9/250`

### 2. 案例分析与优化建议
**原题文本**:
> The taxicab distance between points $\left(x_{1}, y_{1}, z_{1}\right)$ and $\left(x_{2}, y_{2}, z_{2}\right)$ is given by

$$
d\left(\left(x_{1}, y_{1}, z_{1}\right),\left(x_{2}, y_{2}, z_{2}\right)\right)=\left|x_{1}-x_{2}\right|+\left|y_{1}-y_{2}\right|+\left|z_{1}-z_{2}\right| .
$$

The region $\mathcal{R}$ is obtained by taking the cube $\{(x, y, z): 0 \leq x, y, z \leq 1\}$ and removing every point whose taxicab distance to any vertex of the cube is less than $\frac{3}{5}$. Compute the volume of $\mathcal{R}$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> execute -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 2: [DISCRETE-HELL-001] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$-(n-1) / 2$']`
- **模型预测 (Pred)**: `$-\frac{n-1}{2}$`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> An integer $n \geqslant 3$ is given. We call an $n$-tuple of real numbers $\left(x_{1}, x_{2}, \ldots, x_{n}\right)$ Shiny if for each permutation $y_{1}, y_{2}, \ldots, y_{n}$ of these numbers we have

$$
\sum_{i=1}^{n-1} y_{i} y_{i+1}=y_{1} y_{2}+y_{2} y_{3}+y_{3} y_{4}+\cdots+y_{n-1} y_{n} \geqslant-1
$$

Find the largest constant $K=K(n)$ such that

$$
\sum_{1 \leqslant i<j \leqslant n} x_{i} x_{j} \geqslant K
$$

holds for every Shiny $n$-tuple $\left(x_{1}, x_{2}, \ldots, x_{n}\right)$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 3: [DISCRETE-HELL-002] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$\\sqrt{\\frac{25-5 \\sqrt{5}}{2}}$']`
- **模型预测 (Pred)**: `UNKNOWN`
- **答案来源**: `answer_unavailable`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> 已知集合

$$
\begin{aligned}
& M=\left\{(x, y) \mid y \geqslant \frac{1}{4} x^{2}\right\}, \\
& N=\left\{(x, y) \mid y \leqslant-\frac{1}{4} x^{2}+x+7\right\}, \\
& D_{r}\left(x_{0}, y_{0}\right)=\left\{(x, y) \mid\left(x-x_{0}\right)^{2}+\left(y-y_{0}\right)^{2} \leqslant r^{2}\right\} .
\end{aligned}
$$

试求最大的 $r$, 使得 $D_{r}\left(x_{0}, y_{0}\right) \subset M \cap N$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 4: [DISCRETE-HELL-003] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['2']`
- **模型预测 (Pred)**: `UNKNOWN`
- **答案来源**: `answer_unavailable`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> For a sequence $x_{1}, x_{2}, \ldots, x_{n}$ of real numbers, we define its price as

$$
\max _{1 \leqslant i \leqslant n}\left|x_{1}+\cdots+x_{i}\right|
$$

Given $n$ real numbers, Dave and George want to arrange them into a sequence with a low price. Diligent Dave checks all possible ways and finds the minimum possible price $D$. Greedy George, on the other hand, chooses $x_{1}$ such that $\left|x_{1}\right|$ is as small as possible; among the remaining numbers, he chooses $x_{2}$ such that $\left|x_{1}+x_{2}\right|$ is as small as possible, and so on. Thus, in the $i^{\text {th }}$ step he chooses $x_{i}$ among the remaining numbers so as to minimise the value of $\left|x_{1}+x_{2}+\cdots+x_{i}\right|$. In each step, if several numbers provide the same value, George chooses one at random. Finally he gets a sequence with price $G$.

Find the least possible constant $c$ such that for every positive integer $n$, for every collection of $n$ real numbers, and for every possible sequence that George might obtain, the resulting values satisfy the inequality $G \leqslant c D$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> recover -> fallback_reason_4 -> fallback_reason_4 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 5: [DISCRETE-HELL-004] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['15, 35, 70, 126']`
- **模型预测 (Pred)**: `For n=1: 15; for n=2: 35; for n=3: 70; for n=4: 126.`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize`
- **工具调用汇总**: `工具 [combination_count] -> 状态: success, 结果: 6; 工具 [combination_count] -> 状态: success, 结果: 21; 工具 [combination_count] -> 状态: success, 结果: 56; 工具 [combination_count] -> 状态: success, 结果: 126`

### 2. 案例分析与优化建议
**原题文本**:
> The arrangement of numbers known as Pascal's Triangle has fascinated mathematicians for centuries. In fact, about 700 years before Pascal, the Indian mathematician Halayudha wrote about it in his commentaries to a then-1000-year-old treatise on verse structure by the Indian poet and mathematician Pingala, who called it the Meruprastāra, or "Mountain of Gems". In this Power Question, we'll explore some properties of Pingala's/Pascal's Triangle ("PT") and its variants.

Unless otherwise specified, the only definition, notation, and formulas you may use for PT are the definition, notation, and formulas given below.

PT consists of an infinite number of rows, numbered from 0 onwards. The $n^{\text {th }}$ row contains $n+1$ numbers, identified as $\mathrm{Pa}(n, k)$, where $0 \leq k \leq n$. For all $n$, define $\mathrm{Pa}(n, 0)=\operatorname{Pa}(n, n)=1$. Then for $n>1$ and $1 \leq k \leq n-1$, define $\mathrm{Pa}(n, k)=\mathrm{Pa}(n-1, k-1)+\mathrm{Pa}(n-1, k)$. It is convenient to define $\mathrm{Pa}(n, k)=0$ when $k<0$ or $k>n$. We write the nonzero values of $\mathrm{PT}$ in the familiar pyramid shown below.



As is well known, $\mathrm{Pa}(n, k)$ gives the number of ways of choosing a committee of $k$ people from a set of $n$ people, so a simple formula for $\mathrm{Pa}(n, k)$ is $\mathrm{Pa}(n, k)=\frac{n !}{k !(n-k) !}$. You may use this formula or the recursive definition above throughout this Power Question.
For $n=1,2,3,4$, and $k=4$, find $\mathrm{Pa}(n, n)+\mathrm{Pa}(n+1, n)+\cdots+\operatorname{Pa}(n+k, n)$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 6: [DISCRETE-HELL-005] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['6700']`
- **模型预测 (Pred)**: `6700`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize`
- **工具调用汇总**: `工具 [rule_combinatorics_counting] -> 状态: failed, 结果: None`

### 2. 案例分析与优化建议
**原题文本**:
> A permutation of a list of numbers is an ordered arrangement of the numbers in that list. For example, $3,2,4,1,6,5$ is a permutation of $1,2,3,4,5,6$. We can write this permutation as $a_{1}, a_{2}, a_{3}, a_{4}, a_{5}, a_{6}$, where $a_{1}=3, a_{2}=2, a_{3}=4, a_{4}=1, a_{5}=6$, and $a_{6}=5$.
Determine the average value of

$$
\left|a_{1}-a_{2}\right|+\left|a_{3}-a_{4}\right|+\cdots+\left|a_{197}-a_{198}\right|+\left|a_{199}-a_{200}\right|
$$

over all permutations $a_{1}, a_{2}, a_{3}, \ldots, a_{199}, a_{200}$ of $1,2,3,4, \ldots, 199,200$. (The sum labelled (*) contains 100 terms of the form $\left|a_{2 k-1}-a_{2 k}\right|$.)

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 7: [DISCRETE-HELL-006] - 科目: 几何

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$7564$']`
- **模型预测 (Pred)**: `UNKNOWN`
- **答案来源**: `answer_unavailable`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> reroute -> reason_5 -> recover -> fallback_reason_5 -> fallback_reason_5 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> Adithya is launching a package from New York City $\left(40^{\circ} 43^{\prime} \mathrm{N}\right.$ and $\left.73^{\circ} 56^{\prime} \mathrm{W}\right)$ to Guam $\left(13^{\circ} 27^{\prime} \mathrm{N}\right.$ and $\left.144^{\circ} 48^{\prime} \mathrm{E}\right)$. Find the minimal launch velocity $v_{0}$ from New York City to Guam. Ignore the rotation of the earth, effects due to the atmosphere, and the gravitational force from the sun. Additionally, assume the Earth is a perfect sphere with radius $R_{\oplus}=6.37 \times 10^{6} \mathrm{~m}$ and mass $M_{\oplus}=5.97 \times 10^{24} \mathrm{~kg}$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> reroute -> reason_5 -> recover -> fallback_reason_5 -> fallback_reason_5 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 8: [DISCRETE-HELL-007] - 科目: 几何

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$-2 a^{\\prime} N / V$', '$-2\\cdot \\frac{2 \\pi d^{3} \\epsilon N}{3V}$']`
- **模型预测 (Pred)**: `\boxed{-\dfrac{2 a' N}{V}}`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize`
- **工具调用汇总**: `工具 [probability_from_pdf] -> 状态: success, 结果: -4*pi*d**3*epsilon/3`

### 2. 案例分析与优化建议
**原题文本**:
> a. Consider an atom in the interior of this container of volume $V$. Suppose the potential energy of the interaction is given by


$$

u(r)= \begin{cases}0 & r<d \\ -\epsilon\left(\frac{d}{r}\right)^{6} & r \geq d\end{cases}

$$



where $d \ll V^{1 / 3}$ is the minimum allowed distance between two atoms. Assume the gas is uniformly distributed within the container, what is the average potential energy of this atom? Write your answer in terms of $a^{\prime}=\frac{2 \pi d^{3} \epsilon}{3}, N$, and $V$.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> execute -> reason_1 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 9: [DISCRETE-HELL-008] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$\\left(\\sqrt{3},\\frac{\\pi }{6}\\right)，\\left(\\sqrt{3},\\frac{\\pi }{3}\\right)，\\left(\\sqrt{3},\\frac{2\\pi }{3}\\right)，\\left(\\sqrt{3},\\frac{5\\pi }{6}\\right)$']`
- **模型预测 (Pred)**: `点 P 的所有可能的极坐标为 $(\sqrt{3},\frac{\pi}{6})$、$(\sqrt{3},\frac{\pi}{3})$、$(\sqrt{3},\frac{2\pi}{3})$、$(\sqrt{3},\frac{5\pi}{6})$。`
- **答案来源**: `formatted_answer`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> $如图，在极坐标系Ox中，A(2，0)，B(\sqrt{2},\frac{\pi }{4})，C(\sqrt{2},\frac{3\pi }{4})，D(2，\pi )，弧\overset{\LARGE{\frown}}{AB}，\overset{\LARGE{\frown}}{BC}，\overset{\LARGE{\frown}}{CD}所在圆的圆心分别是(1，0)，\left(1,\frac{\pi }{2}\right)，(1，\pi )，曲线M_1是弧\overset{\LARGE{\frown}}{AB},曲线M_2是弧\overset{\LARGE{\frown}}{BC}，曲线M_3是弧\overset{\LARGE{\frown}}{CD}.$

$曲线M由M_1，M_2，M_3构成，若点P在M上，且|OP|= \sqrt{3}，求P的所有可能的极坐标.$

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

## 案例 10: [DISCRETE-HELL-009] - 科目: 离散数学

### 1. 运行摘要 (Executive Summary)
- **标准答案 (Gold)**: `['$x_{1}(\\theta_{0})=2 z_{0} \\cot \\theta_{0}$']`
- **模型预测 (Pred)**: `UNKNOWN`
- **答案来源**: `answer_unavailable`
- **首个失败原因**: <font color='red'>**答案提取或文本格式差异 (Match Type: text)**</font>
- **节点路径**: `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> reroute -> reason_5 -> recover -> fallback_reason_5 -> fallback_reason_5 -> format_answer -> finalize`
- **工具调用汇总**: `无工具调用`

### 2. 案例分析与优化建议
**原题文本**:
> B.1 Consider a single ray emitted by the earthquake that makes an initial angle $0<\theta_{0}<\pi / 2$ with the $z$-axis and travels in the $x-z$ plane. What is the horizontal coordinate $x_{1}\left(\theta_{0}\right) \neq 0$ at which this ray can be detected at the surface of the planet? It is known that the ray path is an arc of a circle. Write your answer in the form $x_{1}\left(\theta_{0}\right)=A \cot \left(b \theta_{0}\right)$, where $A$ and $b$ are constants to be found.

**归因解读**:
该题目在流经 `entry -> input -> extract -> workflow_select -> route -> context -> reason_0 -> recover -> reason_1 -> recover -> reason_2 -> recover -> reason_3 -> recover -> reason_4 -> reroute -> reason_5 -> recover -> fallback_reason_5 -> fallback_reason_5 -> format_answer -> finalize` 时，首个引发异常的节点为验证器捕获的 `答案提取或文本格式差异 (Match Type: text)`。说明模型在解题策略与公式表达式对齐上需要强化 Prompt 格式约束。

---

