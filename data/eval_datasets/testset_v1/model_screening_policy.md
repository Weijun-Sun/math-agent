# Testset 1.0 模型难度筛选规范

“连 GPT 都可能答错”必须是固定模型快照上的可复现实验结论，不能由出题者主观标注，也不能外推为“未来任何模型都答不出”。

## 固定条件

每次运行记录模型完整 ID、服务日期、提示词哈希、Skill/agent commit、工具权限、上下文与输出 token 上限、temperature、top-p、超时、重试策略和原始响应哈希。发生限流、服务错误或截断时记为基础设施失败，不计数学错误。

## 四种运行

1. `raw_no_skill`：固定通用提示，无学科 Skill；
2. `end_to_end`：完整路由、Skill、工具和答案编译器；
3. `oracle_route`：强制正确模块，隔离路由因素；
4. `strong_gpt_control`：固定强 GPT，仅用于离线难度对照，不进入正式参赛答题链路。

Intern-S 的前三种模式各运行 3 次，强 GPT 运行 3 次。证明题由不知道来源和模型身份的双评审按 rubric 判分；客观题使用确定性等价判分器并抽检。

## 入选门槛

- Gold 已双重复核且题目无缺陷；
- Intern-S `end_to_end` 完整通过不超过 1/3；
- 强 GPT 完整通过不超过 1/3；
- `oracle_route` 下仍有真实数学失败，不能只靠错误路由制造难度；
- 所有失败都完成因果归类，排除格式、抽取、评分器和工具误判；
- 每类最终数量严格满足冻结配额。

全集目标：100% 达到 `frontier_hard`，至少 30% 达到两类模型均 0/3 的 `ultra_hard`；Intern-S 总体完整正确率目标不高于 20%，强 GPT 不高于 35%。这些是验收目标，未跑完不得写成已实现结果。

## 失败码

- `INVALID_ITEM`：题面或 Gold 有缺陷；
- `INFRA_FAILURE`：接口、限流、超时或截断；
- `PROTOCOL_FAILURE`：结构化输出不合法；
- `EXTRACTION_FAILURE`：响应有答案但抽取器未识别；
- `SCORER_FALSE_NEGATIVE`：等价答案被误判；
- `ROUTING_CAUSAL_FAILURE`：端到端失败而 oracle-route 成功；
- `TOOL_OR_VERIFIER_FAILURE`：工具错误拒绝正确候选；
- `MATHEMATICAL_FAILURE`：正确路由且管线正常，数学内容仍错；
- `UNRESOLVED_CAUSAL`：证据不足，不得强行算作数学失败。

最终报告同时给出官方严格分、语义内容分和 oracle-route 分。只有 `MATHEMATICAL_FAILURE` 能作为“模型被题目难倒”的证据。
