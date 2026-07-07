# A01 Router Subfield Priority

## Owner

未认领

## Goal

把 18 子领域路由从“种子可过”提升到“冲突可解释、优先级稳定”。

## Context

当前 `router_taxonomy.classify_subfield()` 已能通过 `data/candidates/subfield_router_seed.jsonl`，但只是第一版 score-based 路由。后续增加样例时，容易出现宽泛关键词抢走细分子领域的问题。

## Files

- `agent_core/router_taxonomy.py`
- `data/candidates/subfield_router_seed.jsonl`
- `scripts/check_scaffold.py`

## Tasks

- [ ] 阅读 18 个 `SubfieldSpec`
- [ ] 找出宽泛 pattern，例如“矩阵”“同余”“概率”
- [ ] 给 `classify_subfield()` 增加可解释的冲突处理
- [ ] 保持 `scripts/check_scaffold.py` 通过
- [ ] 在任务板更新本 issue 状态

## Acceptance

```bash
.venv310/bin/python scripts/check_scaffold.py
.venv310/bin/python -m py_compile agent_core/router_taxonomy.py
```

## Done

- [ ] 18 条 seed 全部通过
- [ ] 新增或修改的 pattern 有明确理由
- [ ] 没有改动 `user_agent.py` 的模型调用策略
