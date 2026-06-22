# B06 Rule Integrals Methods

## Owner

未认领

## Goal

加固 `integrals_methods`，支持显式定积分、简单不定积分、换元/分部题的第一层解析。

## Files

- `rule_solvers.py`
- `sympy_tools.py`

## Tasks

- [ ] 复查 `_extract_integral()`
- [ ] 支持常见 LaTeX 定积分
- [ ] 支持简单多项式/三角函数积分
- [ ] 无法解析时返回 None 交给 LLM

## Acceptance

```bash
.venv310/bin/python -m py_compile rule_solvers.py sympy_tools.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] `integrals_methods` seed 规则命中
- [ ] 不影响现有测度积分样例
