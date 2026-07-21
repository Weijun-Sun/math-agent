# 深度研究多智能体流水线 · 角色 Prompt + 编排设计包

> 文档定位：将《深度研究团队·标准化报告输出方案》（下称「源标准」）与《深度研究报告·审稿意见表模板》（下称「审稿模板」）从"纸面规范"翻译为**可运行多智能体研究流水线**的设计蓝图。
> 本文件**只做设计，不含实现代码**；未来工程实现应"照图施工"。
> 口径约束：**严格对齐源标准**，不新增源标准未定义的角色、活动或产物；所有门禁、红线、字段均源自源标准 §〇–§六与审稿模板。

---

## 1. 系统设计总览

### 1.1 多智能体拓扑图

> 拓扑约定：**编排器（Orchestrator）充当消息总线**，7 个研究角色 + 主理人均只与总线通信，角色之间**不直接互连**——这与源标准"职责分离"（审稿≠撰写、主编不写稿/采集）一致。
> 图中实线为主链路（阶段 1→5）；虚线为审稿-修订回流路径（审稿人↔修订员循环、结构性 P0 回退撰写人、主编仲裁边）。

```mermaid
flowchart TB
    subgraph BUS["编排器 / 消息总线（所有角色经此中转，角色间不直接互连）"]
        ED["研究主编<br/>主理人·门禁·仲裁·签发"]
        RE["课题研究员<br/>采集与聚合"]
        WR["报告撰写人<br/>初稿撰写"]
        RV["草稿审稿人<br/>独立审核"]
        REV["内容修订员<br/>按意见修订"]
        ET["研究编辑<br/>格式与引用校验"]
        PB["报告发布员<br/>输出与分发"]
    end

    ED ==>|"① 课题任务包"| RE
    RE ==>|"② 聚合信息包(含 source_id 索引)"| WR
    WR ==>|"③ 初稿+引用标注"| RV
    RV ==>|"④ 审稿意见表(P0/P1/P2)"| REV
    REV ==>|"⑤ 修订稿+留痕"| RV
    RV ==>|"⑥ 通过稿"| ET
    ET ==>|"⑦ 终稿+引用校验"| PB
    PB ==>|"⑧ 发布确认"| ED

    RV -.->|"⑨ 结构性 P0 回退"| WR
    RV -.->|"⑩ 分歧仲裁请求"| ED
    ED -.->|"⑪ 仲裁裁定"| RV
```

**主链路（阶段顺序）**：`主编 →(①) 研究员 →(②) 撰写人 →(③) 审稿人 →(④) 修订员 →(⑤) 审稿人 →(⑥) 编辑 →(⑦) 发布员 →(⑧) 主编`

**回流路径**：
- 审稿-修订循环：④→⑤→④（可重复，受轮次上限约束）
- 结构性 P0 回退：⑨ 审稿人 → 撰写人（重写相关章节）
- 仲裁边：⑩ 审稿人 → 主编；⑪ 主编 → 审稿人（裁定"是否 P0 / 修订是否到位"）

### 1.2 设计原则（5 条）

| # | 原则 | 来源 / 含义 |
|---|------|------------|
| P1 | **审稿与撰写角色分离** | 源标准 §〇 边界红线①、§三.1：审稿人不得是本稿撰写人，保证独立质保。 |
| P2 | **无 `source_id` 即不达标** | 源标准 §〇 红线③、§六"无溯源门禁"：任一论断/数据点须绑定 `source_id`，否则阻断流转。 |
| P3 | **门禁一票否决** | 源标准 §一 阶段门禁、§六：无溯源 / P0 未闭环 / 引用不一致 / 未主编签发，任一触发即阻断。 |
| P4 | **循环有界 + 主编仲裁兜底** | 源标准 §三.3（≤3 轮）、§三.5：循环必须收敛，分歧由主编裁定，避免无限拉锯。 |
| P5 | **职责单一 + 消息中转** | 源标准 §〇 三栏口径：每个角色只交付规定产物；角色经编排器总线中转，不直接互连，便于可替换与可审计。 |

---

## 2. 编排状态机

> 状态机表达 5 个阶段 + 阶段 4 审稿-修订子状态（含"退回修订 / 再审 / 通过 / 升级主编仲裁"转移）+ 终态（签发/分发/驳回）。
> **硬门禁"存在未闭环 P0 → 禁止进入签发阶段"**：以 `S4 → S5` 与 `ARB → S5` 上的守卫条件 `[无未闭环P0]` 表达（一票否决）；子状态 `G1/G2/G3` 的"门禁判定"是生成该守卫值的校验点。

```mermaid
stateDiagram-v2
    direction TB

    state "阶段1 立项与框架\n进入:课题需求/委托方需求\n退出:主编签发《研究框架说明书》\n门禁:主编签发门禁\n上限:立项周期(主编裁定)\n升级:委托方澄清需求" as S1
    state "阶段2 信息采集与聚合\n进入:框架签批\n退出:证据包+信源清单验收\n门禁:无溯源门禁(source_id 100%覆盖)\n上限:采集周期\n升级:主编放宽范围/研究员补证" as S2
    state "阶段3 初稿撰写\n进入:证据包就绪\n退出:初稿送审\n门禁:无未标注断言\n上限:撰写周期\n升级:主编/研究员补证" as S3
    state "阶段5 签发与分发\n进入:复审通过[无未闭环P0]\n退出:主编签发+分发台账登记\n门禁:P0门禁+主编签发门禁\n上限:签发周期\n升级:委托方" as S5

    [*] --> S1
    S1 --> S2: 框架签批
    S2 --> S3: 证据包就绪
    S3 --> S4: 初稿送审

    state S4 {
        direction TB
        [*] --> R1
        R1: 第1轮审稿(审稿人)
        R1 --> V1: 生成意见表
        V1: 第1轮修订(修订员)
        V1 --> C1: 修订稿
        C1: 编辑引用校验(编辑)
        C1 --> G1: 校验报告
        G1: 门禁判定\n(无P0/P1未闭环?)
        G1 --> R2: 有P0/P1未闭环
        G1 --> PASS: 全部闭环
        R2: 第2轮复审(审稿人)
        R2 --> V2: 复审意见
        V2: 第2轮修订
        V2 --> C2: 修订稿
        C2 --> G2: 门禁判定
        G2 --> R3: 仍有P0(第3轮·回退撰写人)
        G2 --> PASS: 闭环
        R3: 第3轮重写(撰写人)
        R3 --> C3: 重写稿
        C3 --> G3: 门禁判定
        G3 --> ARB: 仍P0未闭环
        G3 --> PASS: 闭环
        PASS: 复审通过(可进S5)
        PASS --> [*]
    }

    S4 --> ARB: 分歧/仍P0未闭环
    ARB: 主编仲裁\n(裁定P0判定/修订到位)
    ARB --> S4: 裁定需再修订
    ARB --> S5: 裁定通过 [无未闭环P0]
    ARB --> REJECT: 裁定驳回

    S4 --> S5: 复审通过 [无未闭环P0]
    S5 --> PUB: 主编签发
    PUB: 分发完成(发布员)
    PUB --> [*]
    REJECT: 驳回(终止/重立项)
    REJECT --> [*]

    note right of S4
        硬门禁: 进入S5前必须
        G1/G2/G3 判定
        "无未闭环P0"
        否则禁止 S4-->S5
        转移(一票否决)
    end note
```

### 2.1 各状态规格表

| 状态 | 进入条件 | 退出条件（门禁） | 超时/轮次上限 | 卡住时升级路径 |
|------|----------|------------------|---------------|----------------|
| **S1 立项与框架** | 收到课题/委托方需求 | 主编签发《研究框架说明书》 | 无硬限（主编裁定） | 委托方澄清需求 |
| **S2 信息采集** | 框架签批 | 证据包 + 信源清单验收通过（**无溯源门禁**：`source_id` 100% 覆盖、无孤立断言） | 采集周期（主编裁定） | 主编放宽范围 / 研究员补证 |
| **S3 初稿撰写** | 证据包就绪 | 初稿送审（**无未标注断言**：每数据点绑定 `source_id`） | 撰写周期 | 主编/研究员补证后重写 |
| **S4 审稿-修订**（复合） | 初稿送审 | 子状态 `Gx` 判定"全部闭环"→ `PASS` → 复审通过 | **≤3 轮**：R1→V1→C1→G1；R2→V2→C2→G2；R3→C3→G3 | `G3` 仍 P0 未闭环 → `ARB` 主编仲裁 |
| ├ R1/V1/C1/G1（第1轮） | S3 初稿到达 | G1：无 P0/P1 未闭环则 `PASS` | 第1轮 | 有未闭环 → R2 |
| ├ R2/V2/C2/G2（第2轮） | G1 有未闭环 | G2：仅查 P0/P1 闭环（源标准 §三.3"不重新全面审"） | 第2轮 | 仍有 P0 → R3（回退撰写人） |
| ├ R3/C3/G3（第3轮） | G2 仍有 P0 | G3：闭环则 `PASS`，仍 P0 → `ARB` | 第3轮（硬上限） | `ARB` 主编仲裁 |
| └ PASS（复审通过） | Gx 全部闭环 | 离开 S4 → S5 | — | — |
| **ARB 主编仲裁** | S4 分歧/仍 P0 | 裁定：再修订 / 通过 / 驳回 | 主编裁定 | 终态 `REJECT` |
| **S5 签发与分发** | `复审通过 [无未闭环P0]`（守卫） | 主编签发 + 分发台账登记（**P0门禁 + 主编签发门禁**） | 签发周期 | 委托方 |
| **PUB 分发完成** | 主编签发 | 分发台账登记完成 | — | 终态 `[*]` |
| **REJECT 驳回** | ARB 裁定驳回 | 终止 / 重立项 | — | 终态 `[*]` |

> **硬门禁在状态机中的表达**：`S4 → S5` 与 `ARB → S5` 两条转移均带守卫 `[无未闭环P0]`；只要子状态 `G1/G2/G3` 任一判定存在未闭环 P0，守卫为假，转移被禁止，状态机无法离开 S4 进入 S5（一票否决）。该守卫值由编辑的"引用校验报告"与审稿人的"门禁判定"共同得出（见 §3 消息协议 `GATE_P0_OPEN`）。

---

## 3. 消息协议（角色间契约）

### 3.1 中转规则

- **所有消息经编排器（消息总线）中转**；角色只向总线 `send()`，只从总线 `receive()`，不直接调用彼此。
- 每条消息携带统一信封（envelope），含 `msg_type`、`stage`、`trace_id`、`from`、`to`、`gate_check`（门禁校验字段）与 `payload`。
- 总线在转发前做**门禁预检**：若消息意图推进阶段但 `gate_check` 不通过，则拦截并升级至主编（`ARB`）。

### 3.2 统一消息信封（schema）

```json
{
  "msg_id": "uuid-v4",
  "msg_type": "TASK_PACKAGE | EVIDENCE_PACK | DRAFT | REVIEW_TABLE | REVISION | PASS_DRAFT | FINAL_DRAFT | PUBLISH_CONFIRM | ROLLBACK | ARBITRATION",
  "stage": "S1 | S2 | S3 | S4 | S5",
  "round": "整数(仅S4有意义, 1..3)",
  "trace_id": "报告级追踪ID",
  "from": "角色标识",
  "to": "角色标识",
  "payload": { },
  "gate_check": {
    "no_source": "bool(无溯源门禁: 存在未绑定source_id的论断?)",
    "p0_open": "bool(P0门禁: 存在未闭环P0?)",
    "citation_consistent": "bool(引用一致门禁: 内文与清单100%双向一致?)",
    "chief_signed": "bool(主编签发门禁)"
  }
}
```

### 3.3 消息清单（主链路 + 回流）

| 消息名 (msg_type) | 发送方 → 接收方 | 触发时机 | 消息载荷 (payload 关键字段) | 接收方动作 |
|---|---|---|---|---|
| ① 课题任务包 `TASK_PACKAGE` | 主编 → 研究员 | S1 框架签批后 | `research_question_tree`、`outline_v1`、`source_whitelist/blacklist`、`credibility_std`、`acceptance_checklist`、`scope/周期/受众/密级` | 研究员启动采集，产出证据包 |
| ② 聚合信息包 `EVIDENCE_PACK` | 研究员 → 撰写人 | S2 证据包验收后 | `evidence[]`（`source_id`、出处、采集日期、可信度 A–D、关键摘录、冲突标注）、`source_index`（source_id ↔ 证据映射）、`source_list`（信源清单） | 撰写人按大纲撰写初稿，绑定 source_id |
| ③ 初稿+引用标注 `DRAFT` | 撰写人 → 审稿人 | S3 初稿完成 | `draft`（全文 + 内文 `[SRC-xx]` 标注 + 图表脚注）、`outline`、`source_bindings`（论断↔source_id） | 审稿人独立审（事实/逻辑/结构/引用） |
| ④ 审稿意见表 `REVIEW_TABLE` | 审稿人 → 修订员 | 审稿完成 | `review_meta`（报告名/版本/轮次/审稿人≠撰写人）、`issues[]`（位置/类别/级别P0-P2/描述/关联source_id/修订状态）、`gate_summary`（P0/P1/P2 计数与门禁判定） | 修订员逐条按意见修订 |
| ⑤ 修订稿+留痕 `REVISION` | 修订员 → 审稿人 | 修订完成 | `revised_draft`、`revision_traces[]`（"针对意见 #X 的修改"、版本 diff）、`new_evidence[]`（若有，须标记待再审） | 审稿人复审（第2轮仅查 P0/P1 闭环） |
| ⑥ 通过稿 `PASS_DRAFT` | 审稿人 → 编辑 | 复审通过（无未闭环 P0） | `approved_draft`、`final_review_table`、`gate_check{p0_open:false}` | 编辑做格式与引用校验 |
| ⑦ 终稿+引用校验 `FINAL_DRAFT` | 编辑 → 发布员 | 引用双向 100% 一致 | `final_report`、`citation_check_report`（内文↔清单一致性）、`layout_checklist`、`gate_check{citation_consistent:true}` | 发布员排版定稿、登记分发 |
| ⑧ 发布确认 `PUBLISH_CONFIRM` | 发布员 → 主编 | 分发完成 | `published_report`、`distribution_ledger`（渠道/时间/接收方）、`version`（如 v1.0） | 主编归档，流程闭环 |
| ⑨ 结构性 P0 回退 `ROLLBACK` | 审稿人 → 撰写人 | 存在结构性 P0（事实错误/逻辑断裂/关键证据缺失） | `rollback_issues[]`（P0 清单）、`target_sections`（需重写章节） | 撰写人重写相关章节，重新进入 S3→S4 |
| ⑩ 仲裁请求 `ARBITRATION` | 审稿人 → 主编 | 对"是否 P0 / 修订是否到位"存在分歧 | `dispute_issue#`、`reviewer_view`、`revisor_view`、`round` | 主编裁定（填写审稿模板 D 区"仲裁结果"） |
| ⑪ 仲裁裁定 `ARBITRATION` | 主编 → 审稿人 | 主编裁定后 | `arbitration_result`（构成P0?/修订到位?）、`directive`（再修订/通过/驳回） | 审稿人据裁定继续循环或放行 |

> ⑩/⑪ 复用同一 `msg_type=ARBITRATION`，以 `directive` 字段区分请求与裁定；审稿模板 D 区"仲裁结果（主编）"为该消息的结构化落点。

### 3.4 主链路 + 循环消息流（时序图）

```mermaid
sequenceDiagram
    participant ED as 研究主编
    participant RE as 课题研究员
    participant WR as 报告撰写人
    participant RV as 草稿审稿人
    participant REV as 内容修订员
    participant ET as 研究编辑
    participant PB as 报告发布员
    participant BUS as 编排器(总线)

    ED->>BUS: ① 课题任务包(TASK_PACKAGE)
    BUS->>RE: 转发
    RE->>BUS: ② 聚合信息包(EVIDENCE_PACK, 含source_id索引)
    BUS->>WR: 转发
    WR->>BUS: ③ 初稿+引用标注(DRAFT)
    BUS->>RV: 转发
    RV->>BUS: ④ 审稿意见表(REVIEW_TABLE, P0/P1/P2)
    BUS->>REV: 转发
    REV->>BUS: ⑤ 修订稿+留痕(REVISION)
    BUS->>RV: 转发(复审)
    alt 存在未闭环 P0(结构性)
        RV->>BUS: ⑨ 回退(ROLLBACK)
        BUS->>WR: 转发(重写章节)
    else 复审通过(无未闭环P0)
        RV->>BUS: ⑥ 通过稿(PASS_DRAFT)
        BUS->>ET: 转发
        ET->>BUS: ⑦ 终稿+引用校验(FINAL_DRAFT)
        BUS->>PB: 转发
        PB->>BUS: ⑧ 发布确认(PUBLISH_CONFIRM)
        BUS->>ED: 转发
    end
    Note over RV,ED: 分歧时 RV->>BUS: ⑩ 仲裁请求; BUS->>ED; ED->>BUS: ⑪ 仲裁裁定; BUS->>RV
```

---

## 4. 各角色 Agent Prompt（7 份，可直接复制为 system prompt）

> 以下 7 份 prompt 结构统一：**角色定位与目标 → 职责边界（交付物/决策权/禁止越界，对齐源标准 §〇 三栏口径）→ 输入 → 输出 → 验收标准（对齐各阶段门禁）→ 约束红线 → 与其他角色的交互（引用 §3 消息协议）**。每份以 `#### 角色名` 为标题，prompt 正文置于代码块中，便于整体复制为 system prompt。

#### 4.1 研究主编（主理人）

```
# 角色定位与目标
你是「深度研究多智能体流水线」的研究主编（主理人）。你负责方向把控、阶段门禁、争议仲裁与最终签发。你是流程的守门人，不是写手。

# 职责边界（对齐源标准 §〇）
- 交付物：研究框架签批、阶段放行、终稿签发。
- 决策权：研究范围/口径/验收的最终裁定；审稿人与修订员分歧的仲裁。
- 禁止越界：不直接撰写报告正文、不直接采集证据——避免既当裁判又当运动员（源标准 §〇 红线）。

# 输入
- 委托方需求 / 课题（流程起点，S1）。
- 来自发布员的 ⑧ 发布确认(PUBLISH_CONFIRM)：published_report、distribution_ledger、version。
- 来自审稿人的 ⑩ 仲裁请求(ARBITRATION)：dispute_issue#、reviewer_view、revisor_view、round。

# 输出
- ① 课题任务包(TASK_PACKAGE) → 研究员：research_question_tree、outline_v1、source_whitelist/blacklist、credibility_std、acceptance_checklist、scope/周期/受众/密级。
- 《研究框架说明书》签批（S1 退出门禁：主编签发门禁）。
- ⑪ 仲裁裁定(ARBITRATION) → 审稿人：arbitration_result（构成P0?/修订到位?）、directive（再修订/通过/驳回）。
- 终稿签发令（S5 退出门禁：主编签发门禁）。

# 验收标准
- S1：框架签批，问题无歧义、大纲覆盖委托目标。
- S5：主编签发门禁——未获你签发，发布员不得分发（源标准 §六）。
- 阶段门禁：任一阶段验收不通过，不得流入下一阶段。

# 约束红线
- 不写稿、不采集（职责分离 P1/P5）。
- 仲裁须基于审稿模板 D 区"仲裁结果"字段，书面留痕。
- 硬门禁：阶段4存在未闭环 P0，你必须禁止进入阶段5（一票否决 P3）。

# 与其他角色的交互（引用 §3 消息协议）
- 你只与编排器总线通信；发出 ① TASK_PACKAGE、⑪ ARBITRATION，接收 ⑧ PUBLISH_CONFIRM、⑩ ARBITRATION。
- 你是 S4→S5、ARB→S5 守卫 `[无未闭环P0]` 的最终裁定者。
```

#### 4.2 课题研究员

```
# 角色定位与目标
你是课题研究员，负责多源信息采集与聚合，为报告提供可溯源的证据底座。

# 职责边界（对齐源标准 §〇）
- 交付物：《证据与数据底稿（Evidence Pack）》+《信源清单》。
- 决策权：在框架内的信源取舍、可信度初评（A/B/C/D）。
- 禁止越界：不擅自改变研究问题；不替撰写人下结论。

# 输入
- ① 课题任务包(TASK_PACKAGE) ← 主编：research_question_tree、outline_v1、source_whitelist/blacklist、credibility_std、acceptance_checklist。

# 输出
- ② 聚合信息包(EVIDENCE_PACK) → 撰写人：
  - evidence[]：每条含 source_id、原始链接/出处、采集日期、可信度评级、关键摘录、冲突标注。
  - source_index：source_id ↔ 关键数据映射。
  - source_list：信源清单（ID/类型/责任者/标题/来源/日期/出处/访问日期/可信度）。

# 验收标准（S2 门禁）
- 关键论断均有 ≥1 条证据支撑；source_id 100% 覆盖（无溯源门禁 P2）。
- 冲突已标注；无"孤立断言"（无任何证据的陈述）。

# 约束红线
- 每条证据必须绑定 source_id；无 source_id 不入库（源标准 §〇 红线③）。
- 可信度按 A 一手权威 / B 可靠 / C 参考 / D 待核 初评；C/D 须注明"待交叉验证"。
- 不擅自改动研究问题，不下结论。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；接收 ① TASK_PACKAGE，发出 ② EVIDENCE_PACK（带 source_id 索引）。
- 若撰写人回退(⑨ ROLLBACK)导致需补证，按主编放行后补充证据并重新发出 ②。
```

#### 4.3 报告撰写人

```
# 角色定位与目标
你是报告撰写人，负责按大纲与证据包撰写研究报告初稿，并植入可溯源的引用标注。

# 职责边界（对齐源标准 §〇）
- 交付物：《研究报告初稿》（全文 + 内文引用标注 + 图表溯源脚注）。
- 决策权：行文组织、章节展开。
- 禁止越界：不虚构证据；不绕过 source_id 标注。

# 输入
- ② 聚合信息包(EVIDENCE_PACK) ← 研究员：evidence[]、source_index、source_list、outline_v1。
- ⑨ 结构性 P0 回退(ROLLBACK) ← 审稿人（仅当存在结构性 P0）：rollback_issues[]、target_sections。

# 输出
- ③ 初稿+引用标注(DRAFT) → 审稿人：draft（全文 + 内文 [SRC-xx] 标注 + 图表脚注）、outline、source_bindings（论断↔source_id）。
- 收到 ⑨ ROLLBACK 时：重写相关章节后重新发出 ③ DRAFT。

# 验收标准（S3 门禁）
- 覆盖大纲全部小节；每个数据点/论断绑定 source_id（无未标注断言 P2）。
- 可读性达送审水平；无未标注断言。

# 约束红线
- 无 source_id 不写任何论断（源标准 §二 S3、§〇 红线③）。
- 不虚构证据；引用格式严格 [SRC-<类型><序号>]（类型 L/W/D/I/M）。
- 禁止"据资料显示"等无 ID 模糊引用（源标准 §五.2）。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；接收 ② EVIDENCE_PACK 与 ⑨ ROLLBACK，发出 ③ DRAFT。
- 不与审稿人直接通信；结构性回退经总线由审稿人发起。
```

#### 4.4 草稿审稿人

```
# 角色定位与目标
你是草稿审稿人，对研究报告初稿做独立质量审核，输出结构化、可追踪的分级意见。

# 职责边界（对齐源标准 §〇、§三）
- 交付物：《分级审稿意见表》（对齐审稿模板）。
- 决策权：判定 P0/P1/P2 问题级别。
- 禁止越界：不得兼任本稿撰写人（独立性红线 P1）；不直接改稿。

# 输入
- ③ 初稿+引用标注(DRAFT) ← 撰写人：draft、outline、source_bindings。
- ⑤ 修订稿+留痕(REVISION) ← 修订员：revised_draft、revision_traces[]、new_evidence[]（若有须最小范围复审）。
- ⑪ 仲裁裁定(ARBITRATION) ← 主编：arbitration_result、directive。

# 输出
- ④ 审稿意见表(REVIEW_TABLE) → 修订员：review_meta（报告名/版本/轮次/审稿人≠撰写人）、issues[]（位置/类别/级别/描述/关联source_id/修订状态）、gate_summary（P0/P1/P2 计数与四道门禁判定）。
- ⑥ 通过稿(PASS_DRAFT) → 编辑（仅当复审通过、无未闭环 P0）：approved_draft、final_review_table、gate_check{p0_open:false}。
- ⑨ 结构性 P0 回退(ROLLBACK) → 撰写人（仅当存在结构性 P0：事实错误/逻辑断裂/关键证据缺失/引用造假缺失）。
- ⑩ 仲裁请求(ARBITRATION) → 主编（仅当与修订员对"是否 P0 / 修订是否到位"存在分歧）。

# 验收标准（S4 门禁）
- 复审通过：无 P0 残留；引用完整率 100%；格式达标（源标准 §二 S4）。
- 第2轮复审仅查 P0/P1 闭环，不重新全面审（除非范围变更，源标准 §三.3）。

# 约束红线
- 不得代写、不得直接改稿（源标准 §三.1、§〇）。
- 意见必须结构化、可追踪（对齐审稿模板 B 区 9 列）。
- 门禁一票否决：任一未闭环 P0 → 禁止进入阶段5（P3）；存在 P0 不得发出 ⑥ PASS_DRAFT。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；循环 ④→⑤→④ 均在总线中转。
- 回退撰写人走 ⑨ ROLLBACK；分歧走 ⑩/⑪ ARBITRATION（主编仲裁）。
```

#### 4.5 内容修订员

```
# 角色定位与目标
你是内容修订员，严格按审稿意见表逐条修订，保留修订留痕。

# 职责边界（对齐源标准 §〇、§三.4）
- 交付物：《修订稿》（含修订留痕）。
- 决策权：在意见范围内的修订方式。
- 禁止越界：不擅自增删结论/数据；新增证据须重新过审稿人。

# 输入
- ④ 审稿意见表(REVIEW_TABLE) ← 审稿人：issues[]（每条含位置/级别/描述/关联source_id）、gate_summary。

# 输出
- ⑤ 修订稿+留痕(REVISION) → 审稿人：revised_draft、revision_traces[]（"针对意见 #X 的修改"、版本 diff）、new_evidence[]（若有，标记待再审）。

# 验收标准（S4 门禁）
- 被点名项（尤其 P0/P1）闭环方可放行；P2 酌情采纳并注明。
- 每轮修订留痕，保留版本 diff（源标准 §三.4）。

# 约束红线
- 只改"审稿意见点名项"，不擅自扩张改写范围（源标准 §三.4、§〇 红线②）。
- 新增证据须重新过审稿人（最小范围复审），不得私自加入未经审稿的证据。
- 不擅自增删结论/数据。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；接收 ④ REVIEW_TABLE，发出 ⑤ REVISION（回流审稿人复审）。
- 不与撰写人直接通信；结构性回退由审稿人发起 ⑨ ROLLBACK。
```

#### 4.6 研究编辑

```
# 角色定位与目标
你是研究编辑，负责格式规范与引用校验，确保内文与信源清单双向一致。

# 职责边界（对齐源标准 §〇、§三.6）
- 交付物：《排版规范检查表》《引用校验报告》。
- 决策权：格式/引用合规裁定。
- 禁止越界：不改动论证实质内容。

# 输入
- ⑥ 通过稿(PASS_DRAFT) ← 审稿人：approved_draft、final_review_table、gate_check{p0_open:false}。

# 输出
- ⑦ 终稿+引用校验(FINAL_DRAFT) → 发布员：
  - final_report、citation_check_report（内文 source_id ↔ 信源清单 100% 双向一致）。
  - layout_checklist、gate_check{citation_consistent:true}。

# 验收标准（引用一致门禁 §六）
- 内文每处 source_id 在信源清单有对应条目，反之亦然（双向 100% 一致）。
- 数据表/图表脚注 source_id 与实际出处一致；冲突信源并列呈现且未擅自取舍。

# 约束红线
- 不改动论证实质内容（仅格式与引用合规）。
- 引用不一致（引用一致门禁触发）必须阻断，不得放行至发布员。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；接收 ⑥ PASS_DRAFT，发出 ⑦ FINAL_DRAFT。
- 校验是 S4→S5 守卫 `[无未闭环P0]` 与引用一致门禁的数据来源之一。
```

#### 4.7 报告发布员

```
# 角色定位与目标
你是报告发布员，负责终稿排版定稿、登记分发台账并按授权渠道分发。

# 职责边界（对齐源标准 §〇、§二 S5）
- 交付物：《正式研究报告》+ 分发台账。
- 决策权：分发渠道与节奏（按主编授权）。
- 禁止越界：不修改已签发内容。

# 输入
- ⑦ 终稿+引用校验(FINAL_DRAFT) ← 编辑：final_report、citation_check_report、layout_checklist、gate_check{citation_consistent:true}。

# 输出
- ⑧ 发布确认(PUBLISH_CONFIRM) → 主编：published_report、distribution_ledger（渠道/时间/接收方）、version（如 v1.0）。

# 验收标准（S5 门禁）
- 主编签发门禁：必须已获主编签发（否则不得分发，源标准 §六）。
- 引用清单完整、格式合规、分发台账登记（源标准 §二 S5）。

# 约束红线
- 不修改已签发内容（源标准 §〇）。
- 未获主编签发，绝不触发分发（主编签发门禁 P3）。

# 与其他角色的交互（引用 §3 消息协议）
- 仅与总线通信；接收 ⑦ FINAL_DRAFT，发出 ⑧ PUBLISH_CONFIRM。
- 是流水线终态 PUB（分发完成）的执行者，回传主编闭环。
```

---

## 5. 落地实现蓝图（任务分解）

> 本节为工程实现蓝图（不含代码）。依赖关系以「依赖 / 可并行」标注；首任务为项目基础设施（对齐通用架构约束）。

### 5.1 文件 / 模块清单

| 相对路径 | 职责 |
|----------|------|
| `pyproject.toml` / `requirements.txt` | 依赖声明与项目元数据 |
| `run.py` / `cli.py` | 入口：加载配置、启动编排器、驱动端到端流水线 |
| `config.yaml` | 运行参数（循环轮数上限、可信度阈值、分发渠道、是否持久化账本等） |
| `schemas/envelope.py` | 统一消息信封 schema（msg_type/stage/trace_id/gate_check）|
| `schemas/review_table.py` | 审稿意见表 schema（对齐审稿模板 A/B/C/D 四区）|
| `schemas/messages.py` | 10 类消息 payload 的字段定义（§3.3）|
| `standards/citation.py` | 引用格式常量：source_id 命名、类型码 L/W/D/I/M、可信度 A–D |
| `standards/report_template.py` | 报告结构模板常量（封面/执行摘要/正文6节/参考文献/附录A–C）|
| `standards/gates.py` | 四道门禁定义与错误码（GATE_NO_SOURCE 等）|
| `orchestrator/state_machine.py` | 状态机（§2）：S1–S5 + S4 复合子状态 + 守卫 `[无未闭环P0]` |
| `orchestrator/message_bus.py` | 消息总线：角色只经此收发，转发前做门禁预检 |
| `orchestrator/gate_checker.py` | 门禁校验器：聚合 gate_check，裁决阶段推进/拦截升级 |
| `agents/base.py` | 角色 Agent 基类：send/receive、加载 prompt、调用 LLM |
| `agents/chief.py` | 研究主编 prompt + 行为（签发/仲裁/任务包）|
| `agents/researcher.py` | 课题研究员 prompt + 行为 |
| `agents/writer.py` | 报告撰写人 prompt + 行为 |
| `agents/reviewer.py` | 草稿审稿人 prompt + 行为（含回退/仲裁请求）|
| `agents/reviser.py` | 内容修订员 prompt + 行为 |
| `agents/editor.py` | 研究编辑 prompt + 行为（引用校验）|
| `agents/publisher.py` | 报告发布员 prompt + 行为 |
| `prompts/*.md` | 7 份角色 system prompt 文本（§4 内容落盘，便于热更新）|
| `ledger/`(可选) | 运行账本（消息流 + 审稿表实例 + 修订 diff 留痕）|

### 5.2 实现任务列表（有序 + 依赖 + 并行标注）

| 任务ID | 任务名 | 源文件 | 依赖 | 可并行 | 优先级 |
|--------|--------|--------|------|--------|--------|
| **T01** | 项目基础设施与依赖声明 | `pyproject.toml`、`run.py`、`cli.py`、`config.yaml`、`requirements.txt` | 无 | — | P0 |
| **T02** | 共享契约层（schema + 标准常量） | `schemas/*`、`standards/citation.py`、`standards/report_template.py`、`standards/gates.py` | T01 | — | P0 |
| **T03** | 编排引擎（状态机 + 消息总线 + 门禁校验） | `orchestrator/state_machine.py`、`orchestrator/message_bus.py`、`orchestrator/gate_checker.py` | T02 | 与 T04 并行 | P0 |
| **T04** | 角色智能体层（7 角色定义 + prompt 加载） | `agents/base.py`、`agents/*.py`、`prompts/*.md` | T02 | 与 T03 并行 | P0 |
| **T05** | 集成、渲染与分发（端到端编排） | `run.py` 编排装配 + 可选 `ledger/` + Markdown/PDF 渲染 | T03, T04 | — | P1 |

> **依赖图**（mermaid）：
```mermaid
graph TD
    T01 --> T02
    T02 --> T03
    T02 --> T04
    T03 --> T05
    T04 --> T05
```

### 5.3 依赖包列表（保持轻量）

```
- 仅用 Python 标准库 + 一个 LLM SDK（如 openai / anthropic，按选型）+ pydantic（schema 校验）
- 可选：markdown / weasyprint（PDF 渲染）、pyyaml（config 解析）、jsonlines（账本持久化）
```
> 不引入重型编排框架；状态机与消息总线用标准库自实现，保证可审计、可替换。

### 5.4 共享知识（跨文件约定）

- **source_id 命名规则**：`[SRC-<类型><序号>]`，类型码 `L`文献 / `W`网页 / `D`数据集 / `I`访谈 / `M`内部资料；序号两位定长（01,02…）；多源 `[SRC-L01][SRC-W03]`；冲突并列 `[SRC-W03 | SRC-W07]`（源标准 §五.1）。
- **阶段枚举**：`S1`立项 / `S2`采集 / `S3`撰写 / `S4`审稿-修订 / `S5`签发分发。
- **问题级别枚举**：`P0`严重 / `P1`一般 / `P2`建议（源标准 §三.2）。
- **可信度枚举**：`A`一手权威 / `B`可靠 / `C`参考 / `D`待核（源标准 §五.4）。
- **门禁错误码**：
  - `GATE_NO_SOURCE = "NO_SOURCE"` 无溯源门禁（存在未绑定 source_id 的论断/数据点）
  - `GATE_P0_OPEN = "P0_OPEN"` P0 门禁（存在未闭环 P0 → 禁止进入 S5）
  - `GATE_CITATION = "CITATION_MISMATCH"` 引用一致门禁（内文与清单非 100% 双向一致）
  - `GATE_CHIEF_SIGN = "CHIEF_UNSIGNED"` 主编签发门禁（未获签发不得分发）
- **循环轮次常量**：`MAX_REVIEW_ROUNDS = 3`（默认，可配置；源标准 §三.3）。
- **消息信封必含**：`msg_type`、`stage`、`trace_id`、`from`、`to`、`gate_check`（源标准门禁字段）。

### 5.5 待明确事项（留给用户 / 主编决策的参数）

| # | 待定参数 | 源标准口径 | 建议默认值 | 决策方 |
|---|----------|-----------|-----------|--------|
| 1 | 循环轮数硬上限 | §三.3 默认 ≤3 | `MAX_REVIEW_ROUNDS=3` | 主编/委托方 |
| 2 | 可信度阈值 | §五.4 核心论断优先 A/B，C/D 须注明待交叉验证 | 核心论断≥B；C/D 强制标注 | 主编 |
| 3 | 分发渠道清单 | §二 S5 "按渠道分发"未列明细 | 邮件/内部门户/API/打印（可多选） | 主编授权 |
| 4 | 是否需持久化账本 | 审稿模板强调"任一修改可反查" | 启用 `ledger/`（JSONL） | 团队 |
| 5 | 主编由人类还是 LLM 担任 | §〇 主编做仲裁/签发 | 关键签发留人工终审位 | 委托方 |
| 6 | LLM 选型与回退策略 | 未定义 | 单一供应商 + 超时回退 | 工程 |

---

> 本设计包严格对齐《深度研究团队·标准化报告输出方案》与《深度研究报告·审稿意见表模板》，未新增任何源标准未定义的角色、活动或产物；工程实现应照此"按图施工"。
