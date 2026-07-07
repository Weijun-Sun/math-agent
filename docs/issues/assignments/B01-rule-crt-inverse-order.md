# B01 Rule CRT / Inverse / Order

## Owner

未认领

## Goal

加固 `crt_inverse_order` 规则，优先支持 CRT、模逆元、乘法阶三类题。

## Files

- `agent_core/rule_solvers.py`
- `agent_core/router_taxonomy.py`
- `data/candidates/subfield_router_seed.jsonl`

## Tasks

- [ ] 给 `crt_inverse_order` 增加或复用 solver
- [ ] 支持多同余方程，输出最小非负解或“无解”
- [ ] 支持“a 在 mod m 下的逆元”
- [ ] 支持小规模乘法阶
- [ ] 增加至少 3 条 seed 或本地验证题

## Acceptance

```bash
.venv310/bin/python scripts/check_scaffold.py
INTERN_API_KEY=dummy LOCAL_MAX_CONCURRENCY=1 .venv310/bin/python main.py --input_file data/candidates/subfield_router_seed.jsonl --output_dir /tmp/cc_seed_rules
```

## Done

- [ ] CRT seed 不调用 LLM 即可返回
- [ ] `structured_result.rule` 能体现规则名
- [ ] 无解场景不会抛异常
