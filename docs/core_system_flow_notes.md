# 核心流程图阅读说明

这张图以当前工作区中的在线代码为准，而不是只照抄 README 或历史工作日志。

## 核心结论

系统的主线是：

```text
官方入口
→ 题意抽取
→ Root Obligations / Solve Graph 初始化
→ 进入统一 general 工作流
→ 上下文与短计划
→ 确定性选择当前 Step
→ Controller 提出 Action
→（按需）受控工具事务
→ Candidate Artifact
→ Step Verification
→ Verified Fact / Root Goal Closure
→ 完整性检查与答案编排
→ final_response
```

其中最重要的工程边界是：

```text
Tool Result ≠ Fact
submit_step_result ≠ Fact
Candidate Artifact ≠ Fact
只有通过 Step Verification 的 Artifact 才能提升为 Verified Fact
只有有效 Fact 才能关闭 Root Obligation
```

## 当前代码与历史设计说明的差异

`skill_library.py` 中已经存在 `route_skill()`、领域/子领域/方法卡发现和渐进加载代码，配置中也保留了 `enable_skill_routing=True`。但当前在线主链没有调用 `route_skill()`；`nodes/context.py` 的节点说明明确写着“不执行能力路由”，并将 `skill_name` 写为空字符串。因此图中将分层 Skill 路由标为“能力层设计已存在、当前主链待重新接入”，没有将它误画成正在运行的步骤。

当前确实在线运行的数学能力主要是：

- 固定暴露的 `solve_local_goal` 与 `solve_code_agent`；
- 当前唯一的 `general` 通用工作流；
- Planner、Controller、Tool Transaction、Artifact/Fact、Root Closure 和答案整理链。

证明专用工作流及其 `proof_*` 节点已移除。证明、构造和反例任务当前也走通用流程；
底层证明义务和 Proof Artifact 数据契约继续保留，供后续重新实现证明工作流时使用。

## 文件说明

- `core_system_flow.svg`：可无损缩放、可用 Figma、Illustrator、Inkscape、浏览器或常见流程图工具继续编辑的矢量源图。
- 本文件：图中内容的文字索引，便于后续更新代码后同步修订。
