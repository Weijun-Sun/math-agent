# 面向书生大模型数学推理与自动化评测 Harness 全景架构与分支操作规范 (v1.4)

> **项目名称**：基于书生·浦语大模型（InternLM-Math）的高阶数学推理与自动化评测 Harness 系统  
> **适用场景**：全国大学生课外学术科技作品竞赛（挑战杯 2026） / 高阶数学竞赛与专业评测  
> **核心设计哲学**：准确率优先 · 实体锚定 · 意图驱动 · 自适应注入 · 动态调卡 · 符号闭环验算  

---

## 一、 全景框架架构图 (Architecture Overview)

```mermaid
flowchart TD
    %% 样式定义
    classDef inputNode fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#01579b;
    classDef processNode fill:#ffffff,stroke:#37474f,stroke-width:1.5px,color:#263238;
    classDef decisionNode fill:#fff8e1,stroke:#f57f17,stroke-width:2px,color:#e65100;
    classDef branch1Node fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20;
    classDef branch2Node fill:#e0f2f1,stroke:#00695c,stroke-width:2px,color:#004d40;
    classDef branch3Node fill:#fbe9e7,stroke:#d84315,stroke-width:2px,color:#bf360c;
    classDef reactNode fill:#ede7f6,stroke:#512da8,stroke-width:2px,color:#311b92;
    classDef outputNode fill:#f3e5f5,stroke:#4a148c,stroke-width:2px,color:#4a148c;

    %% 阶段 1：输入与归一化
    A(["<b>【原始数学题目输入】</b><br/>LaTeX / Unicode / 纯文本<br/>(含单问 / 多问引导式结构)"]):::inputNode
    --> B["<b>【第 0 步 符号与同义组归一化】</b><br/>• 消除格式差异：≡→同余, det→行列式, tr→迹, W_t→布朗运动<br/>• 概念对齐：i.i.d.→独立同分布, 充要条件→等价证明"]:::processNode

    %% 阶段 2：两阶段高精度分流
    B --> C["<b>【① TF-IDF 快速粗筛】</b><br/>• 扫描全库 132 子域关键词 / 触发词特征<br/>• 耗时 < 5ms，零 Token 消耗<br/>• 输出 Top-10 候选子域清单"]:::processNode

    C --> D["<b>【② LLM 语义精排 & 三元组生成】</b><br/>• <b>7 意图判别 (intent)</b>：求值/证明/构造/判定/求所有/分类/极值<br/>• <b>实体锚定原则</b>：以最终求解目标实体直出 18 域 L1 → 132 子域 L2<br/>• <b>大定理优先权</b>：多问复合题中理论大定理获最高 Primary 权<br/>• <b>双重交叉支持</b>：原生支持跨 L1 学科及同 L1 跨 L2 子域协作"]:::processNode

    %% 阶段 3：Uncertain 门控与四大执行分支
    D --> E{"<b>【③ Uncertain 条件检测门控】</b><br/>1. intent == '构造' 或 '反例'<br/>2. 多子域 / 多学科深层交叉题<br/>3. 参数分类 / 分歧 / 反问题<br/>4. conf < 0.60 或 前二差 < 15%"}:::decisionNode

    %% 分支 3：Uncertain 容错分支
    E -- "命中任意硬指标 (触发 Uncertain)" --> F["<b>【分支三：3 次独立采样计票与容错分支】</b><br/>• Temperature=0.7 独立采样 3 次抽取 Top-3<br/>• 计票校准：得票数 / 3 = 最终置信度<br/>• <b>双候选卡注入 (Top-1 主卡 + Top-2 竞争卡)</b>"]:::branch3Node

    %% 正常高置信分流检测
    E -- "未触发 (正常高置信 conf≥0.6 且 差≥15%)" --> G{"<b>【④ 自适应注入模式判定】</b><br/>检查 support 数组是否为空"}:::decisionNode

    %% 分支 1：纯单子域分支
    G -- "support 为空 (纯单子域题)" --> H1["<b>【分支一：纯单子域极致纯净分支】</b><br/>• <b>仅注入 1 张 Primary 主卡</b><br/>• 杜绝无关辅卡干扰，Context 保持零噪声"]:::branch1Node

    %% 分支 2：明确交叉题分支
    G -- "support 非空 (明确交叉题)" --> H2["<b>【分支二：多子域/多学科协同分支】</b><br/>• <b>注入 1 张 Primary 主卡 + 1 张 Support 辅卡</b><br/>• 主卡攻坚核心实体，辅卡提供工具支持"]:::branch2Node

    %% 阶段 4：单模型 ReAct 推理与动态调卡闭环
    F --> I["<b>【⑤ 书生大模型 (InternLM-Math) ReAct 推理引擎】</b><br/>• 加载题面与初始自适应技能卡<br/>• 展开严密思维链 (CoT) 逐步推导与证明"]:::reactNode
    H1 --> I
    H2 --> I

    I --> J{"<b>【⑥ 推导中途状态检测】</b>"}:::decisionNode

    %% 分支 4：动态调卡与代码闭环分支
    J -- "遇到跨领域引理 / 定理盲区" --> K1["<b>【分支四-A：动态调卡工具链 (Tool-Use)】</b><br/>1. 调用 search_math_skills(query) 粗查<br/>2. 调用 get_math_skill_card(card_name) 取卡<br/>3. 六板块知识作为 Observation 动态回灌"]:::reactNode
    K1 --> I

    J -- "涉及高阶代数 / 特征值 / 展开式" --> K2["<b>【分支四-B：Python/SymPy 代数闭环验算】</b><br/>• 自动生成 SymPy 脚本沙箱执行<br/>• 符号断言通过 → 继续主干推导<br/>• 断言报错/反例 → 触发局部回溯 (≤2轮)"]:::reactNode
    K2 --> I

    J -- "推导走通，得出完整解答" --> L["<b>【⑦ 终态自检与格式规范化】</b><br/>• 端点/特值自洽性检验<br/>• 格式化为标准 LaTeX 严密题解"]:::processNode

    %% 阶段 5：自动化评测与归因
    L --> M(["<b>【⑧ 自动化分级评分与错误归因】</b><br/>• 对标金标评分细则 (Grading Criteria) 步骤打分<br/>• 细粒度归因诊断：路由偏差 / 定理缺失 / 计算失误<br/>• 导出 Pass@1 评测报告与能力雷达图"]):::outputNode
```

---

## 二、 四大核心分支的详细操作规范 (Branch Operation Guidelines)

### 🟢 分支一：纯单子域极致纯净分支（Pure Single-Subfield Fast Track）

* **触发判定**：
  $$\text{Uncertain} = \text{False} \quad \land \quad \text{Support 数组为空 } (\text{support} = [])$$
* **典型题型**：
  - 纯极限计算、纯级数敛散性判别、二次型配方法求惯性指数、线性方程组求解等考点单一的高置信题目。
* **核心操作步骤**：
  1. **单卡精准锁定**：直接从 Primary 对应的 L2 子域中提取 **1 张最匹配的「黄金六板块」技能卡**；
  2. **零噪声注入**：仅将这 1 张主卡注入 Prompt，**严禁强行拼凑辅卡**，最大程度降低上下文 Token 冗余，避免无关信息干扰书生大模型的注意力；
  3. **直通求解**：书生大模型借助卡片中的定理闭式与 CoT 推导骨架，一步直达最终解答。

---

### 🔵 分支二：多子域/多学科协同分支（Multi-Subfield / Inter-Domain Cross Track）

* **触发判定**：
  $$\text{Uncertain} = \text{False} \quad \land \quad \text{Support 数组非空 } (\text{support} \ne [])$$
* **典型题型**：
  - **同 L1 跨 L2 交叉**：如数分中“非线性递推数列求二阶渐近阶”（极限 L2_01 × Taylor展开 L2_02）；
  - **跨 L1 学科交叉**：如“用 Fourier 变换求解热传导偏微分方程”（偏微分方程 PDE × 复分析 CA）。
* **核心操作步骤**：
  1. **实体锚定分工**：
     - `Primary` 主卡：锁定最终求解实体所在的子域；
     - `Support` 辅卡：锁定解题所依赖的关键变换方法或辅助引理所在子域；
  2. **1 主 + 1 辅协同注入**：将 Primary 主卡与 Support 辅卡联合挂载至 Prompt；
  3. **协同推导**：模型优先依据 Primary 确立解题大纲，在中途借助 Support 完成关键一步的化简与变换。

---

### 🔴 分支三：3 次独立采样计票与容错分支（Uncertain Fallback & 3-Sample Voting Track）

* **触发判定（满足 4 大硬指标之一强制激活）**：
  1. `intent` 为「构造」或「反例」（极易偏离常规证明路径）；
  2. 复杂的深层交叉问题（跨多学科或同域 $\ge 3$ 个子域深度耦合）；
  3. 参数分类讨论与反问题（如分类所有参数 $\alpha$ 下局部解的唯一性）；
  4. 模型分类置信度不足（$\text{conf} < 0.60$ 或 $\text{Top}_1 - \text{Top}_2 < 0.15$）。
* **核心操作步骤**：
  1. **3 次独立采样计票**：设置 $\text{Temperature}=0.7$，由分类器发起 3 次独立推理，统计各子域得票数，以 $\frac{\text{得票数}}{3}$ 作为最终校准置信度；
  2. **双候选卡容错注入**：**强制注入 Top-1 主候选卡与 Top-2 竞争候选卡**；
  3. **双向分支探索**：书生大模型同时获得两种解题路径的信息输入（例如“正向证明卡”与“反例构造卡”），自主尝试并在第一步证伪错误分支，极大提升对高难怪题的容错率。

---

### 🟣 分支四：推导中途动态调卡与 SymPy 闭环验算分支（Dynamic ReAct & Verification Track）

* **定位**：解决静态注入无法应对长链条、多步难题的终极武器，贯穿于书生大模型的所有推理过程。
* **核心操作步骤**：
  1. **动态调卡工具调用（Tool-Use）**：
     - 当模型推导到第 3~4 步遇到新引理盲区时，自主输出 Tool Call：
       - `search_math_skills(query="对数缓慢衰减级数 Bertrand")` $\to$ 粗查候选卡；
       - `get_math_skill_card(card_name="Kummer与Bertrand精细正项级数判别法")` $\to$ 取出完整卡片；
     - 系统将该卡的六板块内容作为 `Observation` 动态回灌上下文，模型吸收后继续推导；
  2. **SymPy 代数沙箱闭环验算**：
     - 当推导涉及高阶特征值、留数积分、复杂泰勒展开或边界特值时，系统自动生成 SymPy 代码并在本地沙箱运行：
     - **断言成功** $\implies$ 继续主干严密证明；
     - **断言报错 / 发现反例** $\implies$ **立即触发局部回溯（Backtracking $\le 2$ 轮）**，放弃错误推导路线并重新选路，彻底杜绝符号算错导致的整题失分。

---

## 三、 全库 18 学科域与 132 核心子域标准组织表

| L0 学部归档大仓        | L1 一级学科域 (18 域)                               | 域码                                             | L2 子域数                     | 核心覆盖范围与考纲对标                                                                             |
| ---------------- | --------------------------------------------- |:----------------------------------------------:|:--------------------------:| --------------------------------------------------------------------------------------- |
| **L0_A 代数与离散结构** | 高等代数<br>抽象代数<br>离散数学                          | `HA`<br>`AA`<br>`DM`                           | 8<br>10<br>11              | 多项式、矩阵与行列式、特征值、Jordan形、二次型、群环域模、Galois理论、图论、组合生成函数、初等数论。                                |
| **L0_B 分析与方程**   | 数学分析<br>常微分方程<br>复分析<br>偏微分方程<br>泛函分析<br>测度积分 | `MA`<br>`ODE`<br>`CA`<br>`PDE`<br>`FA`<br>`MT` | 9<br>7<br>6<br>7<br>7<br>9 | 实数极限、中值定理、反常积分、级数敛散、Fourier级数、多元微分、含参积分、曲线曲面积分、ODE初值与相图、留数定理、调和函数、Hilbert空间、Lebesgue积分。 |
| **L0_C 几何与拓扑**   | 微分几何<br>拓扑学                                   | `DG`<br>`TOP`                                  | 8<br>7                     | 曲线曲面局部论、光滑流形、切空间、微分形式与de Rham、Riemann度量、点集拓扑、紧致连通、同伦基本群、同调。                             |
| **L0_D 概率与统计**   | 概率论<br>随机过程<br>统计推断<br>线性回归                   | `PR`<br>`SP`<br>`SI`<br>`LR`                   | 10<br>5<br>5<br>4          | 组合概率、多维随机变量、特征函数、大数定律与中心极限定理、Markov链、鞅论、布朗运动与SDE、参数估计、假设检验、线性模型。                        |
| **L0_E 计算与应用**   | 数值分析<br>运筹学<br>非基础进阶                          | `NA`<br>`OR`<br>`ADV`                          | 8<br>6<br>5                | 误差与求根、插值逼近、数值微积分、线性规划对偶、动态规划、网络流、动力系统与遍历论、变分法、调和分析、代数几何。                                |
| **全库总计**         | **18 门核心学科**                                  | -                                              | **132 子域**                 | **全面覆盖 Putnam、CMC、丘成桐数学竞赛、考研压轴及博士资格考**                                                  |

---
