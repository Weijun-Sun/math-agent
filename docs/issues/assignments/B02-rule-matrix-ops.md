# B02 Rule Matrix Operations

## Owner

未认领

## Goal

加固 `determinant_matrix_ops`，支持行列式、秩、迹、逆矩阵、简单矩阵乘法。

## Files

- `agent_core/rule_solvers.py`
- `agent_core/sympy_tools.py`
- `data/candidates/subfield_router_seed.jsonl`

## Tasks

- [ ] 复查 `_extract_matrix()`
- [ ] 支持 `pmatrix/bmatrix/vmatrix`
- [ ] 支持 determinant/rank/trace/inverse
- [ ] 对非方阵求 det/inverse 时返回 None，不误答
- [ ] 增加至少 3 条矩阵 seed

## Acceptance

```bash
.venv310/bin/python -m py_compile agent_core/rule_solvers.py agent_core/sympy_tools.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] 至少 3 个矩阵运算样例规则命中
- [ ] 结果能 JSON 序列化
- [ ] 不改 LLM prompt
