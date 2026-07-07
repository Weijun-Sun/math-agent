# A02 Router Seed Expansion

## Owner

未认领

## Goal

把每个子领域从 1 条 seed 扩到 3-5 条 seed，让路由测试更像真实题池。

## Files

- `data/candidates/subfield_router_seed.jsonl`
- `agent_core/router_taxonomy.py`
- `scripts/check_scaffold.py`

## Tasks

- [ ] 每个子领域至少补 2 条题面
- [ ] 每条题面包含 `idx/problem/subject/subfield/source`
- [ ] 如果新增样例暴露路由错误，先记录，再最小修改 pattern
- [ ] 不填标准答案，除非本题用于 rule solver 验证

## Acceptance

```bash
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] 18 个子领域都有至少 3 条 seed
- [ ] scaffold gate 通过
- [ ] 新增题面没有依赖隐藏答案或外部文件
