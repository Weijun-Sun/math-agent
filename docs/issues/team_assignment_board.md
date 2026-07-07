# Team Assignment Board

目标：先把一个“可测试、可认领、可验收”的多 agent 架子跑起来，再分头补细节。

## 公共底座

- [ ] 路由脚手架：18 子领域种子题能全部被正确识别
- [ ] 规则注册表：18 子领域都有 owner、status、next rule
- [ ] 主链路 trace：每题能看到 `subject/subfield/verifier_profile/answer_format`
- [ ] 样例基线：`sample_data/dev.jsonl` 不退化

## 可直接认领的 Issue

### A 组：Router / Extract

- [A01 Router Subfield Priority](assignments/A01-router-subfield-priority.md)
- [A02 Router Seed Expansion](assignments/A02-router-seed-expansion.md)
- [A03 Extractor Subfield Candidates](assignments/A03-extractor-subfield-candidates.md)

### B 组：Rule / CAS

- [B01 Rule CRT / Inverse / Order](assignments/B01-rule-crt-inverse-order.md)
- [B02 Rule Matrix Operations](assignments/B02-rule-matrix-ops.md)
- [B03 Rule Eigen / Diagonalization](assignments/B03-rule-eigen-diagonalization.md)
- [B04 Rule Polynomial Factorization](assignments/B04-rule-polynomial-factorization.md)
- [B05 Rule Derivatives / Extrema](assignments/B05-rule-derivatives-extrema.md)
- [B06 Rule Integrals Methods](assignments/B06-rule-integrals-methods.md)

### C 组：Generator / Verifier

- [C01 Verifier JSON Schema](assignments/C01-verifier-json-schema.md)
- [C02 Generator Subfield Prompt](assignments/C02-generator-subfield-prompt.md)

### D 组：Evaluation / Ledger

- [D01 Benchmark Subfield Accuracy](assignments/D01-benchmark-subfield-accuracy.md)
- [D02 Ledger Subfield Report](assignments/D02-ledger-subfield-report.md)

## 建议认领顺序

1. 先认领 A01、D01：保证路由和评测能看见 subfield
2. 再认领 B01、B02、B04：先补最高收益规则
3. 然后认领 C01：稳定 verifier JSON
4. 最后扩 A02、D02：扩大样例和报告

## 原始分组说明

### A 组：Router / Extract

- [ ] 校正 `classify_subfield()` 的优先级与冲突规则
- [ ] 维护 `data/candidates/subfield_router_seed.jsonl`
- [ ] 为每个子领域补 3-5 条更强的路由样例
- [ ] 让抽取结果显式带 `subfield` 候选

建议 owner：1-2 人

### B 组：Rule / CAS

- [ ] `crt_inverse_order`
- [ ] `determinant_matrix_ops`
- [ ] `eigen_diagonalization`
- [ ] `polynomial_factorization`
- [ ] `derivatives_extrema`
- [ ] `integrals_methods`

每次只接一条规则，补上：
- rule name
- 触发条件
- solver
- 验证样例

建议 owner：2-3 人

### C 组：Generator / Verifier

- [ ] 统一 verifier JSON schema
- [ ] 按 `subfield` 调整 verifier prompt
- [ ] 给 generator prompt 注入 `subfield / tools / answer_format`
- [ ] 建一个 llm-only smoke 目录用于回归

建议 owner：1-2 人

### D 组：Evaluation / Ledger

- [ ] 扩展 benchmark，增加 subfield 准确率
- [ ] ledger 增加 `route_subfield`
- [ ] 错题报告按 subfield 聚类
- [ ] 输出一个每日进展表

建议 owner：1 人

## 每个任务的 Definition of Done

- [ ] 代码可运行
- [ ] 至少 1 个种子样例通过
- [ ] trace 中能看到改动效果
- [ ] 更新 registry/board 状态

## 今日最小目标

- [ ] 所有人都能跑 `scripts/check_scaffold.py`
- [ ] 所有人知道自己认领的是哪个子领域/模块
- [ ] 至少有 3 个子领域进入 “implemented” 或 “in_progress”

## 开工命令

```bash
.venv310/bin/python scripts/check_scaffold.py
.venv310/bin/python -m py_compile agent_core/router_taxonomy.py agent_core/rule_solvers.py user_agent.py
```

预期输出：

```text
[OK] seed
[OK] registry
[OK] board

Scaffold is ready for team task pickup.
```
