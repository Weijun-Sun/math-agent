# 离散数学 Skill 量化评测报告

生成时间：2026-07-31T21:59:05+08:00  
总体验收状态：`PARTIAL_NOT_MEASURED`

## 已完成的本地量化

| 指标 | 实测值 | 门槛 |
|---|---:|---:|
| 正样本路由召回 | 100.00% | ≥97% |
| 路由精确率（440正样本 + 220相邻负样本） | 100.00% | ≥95% |
| 专题宏平均准确率 | 100.00% | ≥90% |
| 中英文专题路由差 | 0.00% | ≤5个百分点 |
| 答案提取成功率 | 100.00% | ≥99% |
| Hell 格式切片 `UNKNOWN` 比例 | 0.00% | <1% |
| 离散专项测试 | 23 passed / 0 failed | 100%通过 |

## 数据与专题覆盖

- 原创/重述课程题：440 道；相邻学科负样本：220 道。
- 固定 Intern-S1 A/B 清单：220 道，每专题20题，不含答案与解法。
- 现有回归切片：Olympiad 500 道、Big 266 道、Hell 100 道；仅作开发/格式回归，不并入440道原创题计数。
- 每专题 40 道，30 dev + 10 holdout，10 easy + 18 medium + 12 hard。
- 每专题 12 道英文、至少 5 道隐式路由、至少 5 道对抗/易错题。
- 课程题 ID 唯一：`True`；负样本 ID 唯一：`True`；schema 失败：0。

| 专题 | 题数 | 中文 | 英文 | 专题路由准确率 |
|---|---:|---:|---:|---:|
| `discrete_logic_proof` | 40 | 28 | 12 | 100.00% |
| `discrete_sets_relations_functions` | 40 | 28 | 12 | 100.00% |
| `discrete_combinatorial_counting` | 40 | 28 | 12 | 100.00% |
| `discrete_recurrence_generating_asymptotics` | 40 | 28 | 12 | 100.00% |
| `discrete_graphs_networks` | 40 | 28 | 12 | 100.00% |
| `discrete_trees_spanning_structures` | 40 | 28 | 12 | 100.00% |
| `discrete_number_theory_crypto` | 40 | 28 | 12 | 100.00% |
| `discrete_boolean_lattices` | 40 | 28 | 12 | 100.00% |
| `discrete_algebraic_structures` | 40 | 28 | 12 | 100.00% |
| `discrete_automata_computation` | 40 | 28 | 12 | 100.00% |
| `discrete_probability` | 40 | 28 | 12 | 100.00% |

## 历史 178 题核心回归

原文件保持不变。按原始“离散数学”标签计算的语义路由召回为
95.51%；按本 Skill 明确的学科边界复核后为
100.00%。

以下 8 题与原子标签冲突，仍保留在原标签指标中：

- `793` → `probability_statistics`
- `1868` → `probability_statistics`
- `1878` → `abstract_algebra`
- `1890` → `abstract_algebra`
- `1891` → `abstract_algebra`
- `1902` → `abstract_algebra`
- `1916` → `abstract_algebra`
- `1919` → `abstract_algebra`

这些题包括 Chebyshev 不等式以及理想、零因子、群同构分类等；强制把它们路由到
组合/集合/图论会破坏“概率统计、高阶群环域交回相邻学科”的边界。另需明确：
本轮已经查看该核心集以诊断路由，因此它现在是不可变回归集，不再宣称为盲测集。

## Intern-S1 A/B

`NOT_MEASURED`。当前没有提供同一批题的 Intern-S1 无 Skill/有 Skill 成对输出；评测器不会用金答案、规则自测或合成文本冒充模型 A/B 成绩。

运行真实 A/B 时，准备至少 220 行 JSONL，每行字段为
`idx`、`baseline_output`、`skill_output`，然后执行：

```powershell
python scripts/evaluate_discrete_skill.py --predictions <paired_predictions.jsonl> --run-tests
```

## 验收门

| 验收项 | 状态 |
|---|---|
| `route_recall_ge_97` | PASS |
| `route_precision_ge_95` | PASS |
| `subfield_macro_ge_90` | PASS |
| `route_language_gap_le_5` | PASS |
| `answer_extraction_ge_99` | PASS |
| `unknown_lt_1` | PASS |
| `deterministic_tests_all_pass` | PASS |
| `standard_accuracy_ge_95` | NOT_MEASURED |
| `hard_accuracy_ge_85` | NOT_MEASURED |
| `holdout_accuracy_ge_92` | NOT_MEASURED |
| `worst_subfield_ge_88` | NOT_MEASURED |
| `ab_delta_ge_10pp` | NOT_MEASURED |
| `worst_subfield_drop_le_3pp` | NOT_MEASURED |
| `answer_language_gap_le_5` | NOT_MEASURED |
| `proof_manual_audit` | NOT_MEASURED |

`PARTIAL_NOT_MEASURED` 表示工程、路由、格式、工具和数据门已实测，但模型正确率、
A/B 提升与证明人工抽检尚无真实观测；这不是失败成绩，也不是通过成绩。

## 复现

```powershell
python scripts/build_discrete_skill_datasets.py
python scripts/evaluate_discrete_skill.py --run-tests
python -m pytest -q
```

原始教材 PDF 未进入仓库，运行时不依赖 PDF；本次未执行 commit、push 或远程写入。
