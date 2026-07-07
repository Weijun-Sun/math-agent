# B03 Rule Eigen / Diagonalization

## Owner

未认领

## Goal

加固 `eigen_diagonalization`，先支持对角矩阵、三角矩阵、2x2 显式矩阵的特征值。

## Files

- `agent_core/rule_solvers.py`
- `agent_core/router_taxonomy.py`

## Tasks

- [ ] 支持对角矩阵特征值
- [ ] 支持上/下三角矩阵特征值
- [ ] 支持 2x2 矩阵特征多项式
- [ ] 暂不强求完整特征向量

## Acceptance

```bash
.venv310/bin/python -m py_compile agent_core/rule_solvers.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] `eigen_diagonalization` seed 能规则命中
- [ ] 输出格式为列表或可判分字符串
