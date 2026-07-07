# A03 Extractor Subfield Candidates

## Owner

未认领

## Goal

让抽取阶段输出 `subfield_candidates`，为路由 Agent 提供更稳定的候选，而不是只依赖关键词。

## Files

- `user_agent.py`
- `agent_core/router_taxonomy.py`

## Tasks

- [ ] 扩展 `ParsedProblem`，增加 `subfield_candidates`
- [ ] 修改 `_extract_problem()` 的 fallback，让本地启发式也能给候选
- [ ] 不要求 LLM 一定返回该字段，但返回时要兼容
- [ ] `_route_problem()` 优先参考候选，再回退到 `classify_subfield()`

## Acceptance

```bash
.venv310/bin/python -m py_compile user_agent.py agent_core/router_taxonomy.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] trace 中能看到抽取出的子领域候选
- [ ] 没有破坏现有 `sample_data/dev.jsonl` 基线
