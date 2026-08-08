# IMO 级 Skill 适配评测（v6）

结论：**PASS**

- 2025 六题结构化路由：6/6
- 运行时专题选择：6/6
- 西/法/德/葡多语言路由：4/4
- 逐引理四级核验提示契约：True
- final 依赖闭包执行门：True
- 上游来源版本与运行隔离：True
- 外部语料只用于方法提炼、版本化回归设计和边界策略；不写入金答案，不在答题时联网查解。

| 题号 | Shortlist | subject | subfield | 激活专题 |
|---|---|---|---|---|
| IMO-2025-P1-ROUTE | C1 | discrete_math | discrete_combinatorial_counting | discrete_combinatorial_counting, combinatorial_counting |
| IMO-2025-P2-ROUTE | G4 | geometry | olympiad_euclidean_geometry | olympiad-euclidean-geometry |
| IMO-2025-P3-ROUTE | N7 | discrete_math | discrete_number_theory_crypto | discrete_number_theory_crypto, number_theory_crypto |
| IMO-2025-P4-ROUTE | N3 | discrete_math | discrete_number_theory_crypto | discrete_number_theory_crypto, number_theory_crypto |
| IMO-2025-P5-ROUTE | A3 | general | olympiad_game_strategy | olympiad-game-strategy |
| IMO-2025-P6-ROUTE | C8 | discrete_math | discrete_combinatorial_counting | discrete_combinatorial_counting, combinatorial_counting |

## v6 增强

- 将策略引理生成与证明核验解耦，按依赖顺序逐引理判定；已验证引理可复用，只重做失败节点及其后代。
- 使用 complete、almost、partial、incorrect 四级完整度；只有 complete 且 final 依赖闭包全部通过才能输出证明。
- 新增多语言结构信号、题图缺失/OCR 防护，以及检索同源和近重复污染门控。
- IMO Bench 仅接受 v2 资产标识；旧 answerbench/proofbench 被显式禁用。

## 能力边界

本报告证明路由、专题注入、来源卫生和证明协议已经接通，不等于 Intern-S 已正确解出这些题。正式正确率仍须在固定模型、固定参数和官方评分器上测量。
