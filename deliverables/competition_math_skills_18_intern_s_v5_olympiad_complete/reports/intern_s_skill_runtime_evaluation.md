# Intern-S Skill 运行评测

- 状态：**PASS**
- Skill：18 个官方类别，29 张运行卡（含 11 张离散数学子卡）
- 双语路由：54/54
- 平均完整卡字符：5506.0
- 平均实际注入字符：2667.6
- 平均压缩率：51.6%
- 最大注入字符：4458/6500

## 已验证的 Intern-S 适配

- 工具/读题/核验/格式阶段关闭 thinking，深度接力阶段开启 thinking。
- 支持原生 Tool Call；最小比赛 Client 自动退化为紧凑 MathMCP JSON。
- 保留 thinking/text/tool content blocks，统一 stop reason 与 token usage。
- 具体确定性工具优先于 `rule_*` 包装器。
- 格式化失败后不得再标记 `format_valid=true`。

## 结论边界

本报告验证结构、路由、提示词预算和协议兼容性，不把静态检查冒充正式模型正确率。正式准确率仍需使用固定 Intern-S 模型、固定温度、固定题集和同一 Judger 进行 A/B。
