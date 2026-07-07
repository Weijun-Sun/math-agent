# B04 Rule Polynomial Factorization

## Owner

未认领

## Goal

实现 `polynomial_factorization` 的第一版规则，支持一元多项式因式分解和简单余式定理。

## Files

- `agent_core/rule_solvers.py`
- `agent_core/sympy_tools.py`
- `agent_core/router_taxonomy.py`

## Tasks

- [ ] 提取一元多项式表达式
- [ ] 用 SymPy factor 得到因式分解
- [ ] 识别“余式”“代入 x=a”类题
- [ ] 增加 3 条 polynomial seed

## Acceptance

```bash
.venv310/bin/python -m py_compile agent_core/rule_solvers.py agent_core/sympy_tools.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] 多项式 seed 不走 LLM
- [ ] factor 输出可读且可 JSON 序列化
