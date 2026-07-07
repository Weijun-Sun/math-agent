# C02 Generator Subfield Prompt

## Owner

未认领

## Goal

让生成 Agent 更明确地按 `subfield/methods/tools/answer_format` 解题。

## Files

- `user_agent.py`
- `agent_core/router_taxonomy.py`

## Tasks

- [ ] 整理 `_generate_candidates()` 中的 route summary
- [ ] 按 `answer_format` 给出最后答案约束
- [ ] 按 `verifier_profile` 提醒可验证条件
- [ ] 保持 prompt 简洁，不泄露内部 debug 噪音

## Acceptance

```bash
.venv310/bin/python -m py_compile user_agent.py
.venv310/bin/python scripts/check_scaffold.py
```

## Done

- [ ] trace 中能看到 subfield prompt 生效
- [ ] 没有增加新的必需环境变量
