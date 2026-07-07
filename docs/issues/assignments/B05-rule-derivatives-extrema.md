# B05 Rule Derivatives / Extrema

## Owner

未认领

## Goal

实现 `derivatives_extrema` 的第一版规则，支持导数值、临界点、简单单调性。

## Files

- `agent_core/rule_solvers.py`
- `agent_core/sympy_tools.py`

## Tasks

- [ ] 复用 `_solve_derivative()`
- [ ] 支持 “求 f'(a)” 和 “临界点”
- [ ] 简单多项式可求单调区间
- [ ] 不处理复杂分段函数

## Acceptance

```bash
.venv310/bin/python -m py_compile agent_core/rule_solvers.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] 至少 2 条导数/极值 seed 规则命中
- [ ] 没有错误处理崩溃
