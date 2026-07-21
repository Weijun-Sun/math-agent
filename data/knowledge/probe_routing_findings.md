# GAP 探针题路由实测（router_coverage → problem_pipeline 闭环）

16 题覆盖 router_coverage 报告中的 16 个 GAP 小类；全部经 `main.py` 实测解题。

| idx | 输入 subject | 期望路由(normalize) | 实际路由(router) | 标准答案 | 实际答案 | 答案正确 | 路由误判 |
|----:|----|----|----|----|----|----|----|
| 210 | 偏微分方程 | `partial_differential_equations` | `ordinary_differential_equations` | 双曲型 | 双曲型 | ✅ | ⚠️ |
| 211 | 常微分方程 | `ordinary_differential_equations` | `abstract_algebra` | 1 | 1 | ✅ | ⚠️ |
| 212 | 概率论 | `probability_statistics` | `probability_statistics` | 0 | 0 | ✅ |  |
| 213 | 泛函分析 | `functional_analysis` | `abstract_algebra` | 是 | 是 | ✅ | ⚠️ |
| 214 | 泛函分析 | `functional_analysis` | `functional_analysis` | 0 | 0 | ✅ |  |
| 215 | 测度积分 | `calculus` | `general` | 0 | 0 | ✅ | ⚠️ |
| 216 | 离散数学 | `discrete_math` | `general` | 2 | 2 | ✅ | ⚠️ |
| 217 | 离散数学 | `discrete_math` | `general` | 否 | 否 | ✅ | ⚠️ |
| 218 | 离散数学 | `discrete_math` | `general` | 2 | 2 | ✅ | ⚠️ |
| 219 | 离散数学 | `discrete_math` | `general` | 125 | 125 | ✅ | ⚠️ |
| 220 | 线性回归 | `general` | `general` | 80 | 80 | ✅ |  |
| 221 | 运筹学 | `operations_research` | `general` | 316 | 316 | ✅ | ⚠️ |
| 222 | 运筹学 | `operations_research` | `calculus` | 11 | 11 | ✅ | ⚠️ |
| 223 | 运筹学 | `operations_research` | `general` | 5 | 5 | ✅ | ⚠️ |
| 224 | 非基础及进阶课程 | `general` | `general` | f | f | ✅ |  |
| 225 | 高等代数 | `general` | `abstract_algebra` | 3 | 3 | ✅ | ⚠️ |

**结论**：答案全对 16/16；但 **router 误路由 12/16** 题。
端到端正确率 100% 是 LLM 兜底（直接推理）掩盖了路由弱点——与 router_coverage 报告的 22.62% 覆盖缺口一致。

> 当前 `error_detector.classify_error` 在答案正确时直接 `return None`（第 577 行），
> 故纯路由错**不计入错误案例**，`mine-rules` 因此产出 0 条候选规则。
> 要让闭环真正产出「router 改进候选规则」，需增强 `classify_error` 在答案正确时也上报 route_mismatch。
