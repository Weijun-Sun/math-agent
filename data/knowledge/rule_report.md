# Problem Pipeline 分析报告

## 概览

- 总题数: 16
- 正确: 16
- 错误: 0
- 疑似错误: 0
- 准确率: 100.00%

## 错误类型分布

无错误案例。

## 各子领域错误率

| subfield | 错误 | 正确 | 错误率 |
| --- | ---: | ---: | ---: |
| `general` | 0 | 15 | 0.0% |
| `probability_expectation` | 0 | 1 | 0.0% |

## 高频错误聚类

无高频聚类。

## 候选规则清单

### `route_discrete_math_general_001` (confidence=0.8, support=4)
- scope: `discrete_math`
- failure_type: `route_mismatch`
- trigger: 4 个 discrete_math 类题被错误路由到 general（答案正确但路由错），建议为 discrete_math 在 SubjectSpec.patterns 中新增/扩充关键词
- proposed_action: `agent_core/router_taxonomy.py` / `SubjectSpec.patterns`
- supporting_cases: 216, 217, 218, 219
- counterexamples: 无
- status: `needs_review`

### `route_operations_research_general_002` (confidence=0.6, support=2)
- scope: `operations_research`
- failure_type: `route_mismatch`
- trigger: 2 个 operations_research 类题被错误路由到 general（答案正确但路由错），建议为 operations_research 在 SubjectSpec.patterns 中新增/扩充关键词
- proposed_action: `agent_core/router_taxonomy.py` / `SubjectSpec.patterns`
- supporting_cases: 221, 223
- counterexamples: 无
- status: `needs_review`

## Next Actions


---
*本报告由 problem_pipeline 自动生成，候选规则 status 均为 needs_review，需人工评审后采纳。*
