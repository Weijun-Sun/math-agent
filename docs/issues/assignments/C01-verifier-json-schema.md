# C01 Verifier JSON Schema

## Owner

未认领

## Goal

让验证 Agent 的输出 JSON 更稳定，便于程序解析和二轮修复。

## Files

- `user_agent.py`

## Tasks

- [ ] 固定 verifier prompt 的 JSON schema
- [ ] 字段至少包含 `verdict/valid/score/issues/repair_hint`
- [ ] `_parse_verifier_response()` 支持 `score`
- [ ] trace 写入原始 preview 和解析后字段

## Acceptance

```bash
.venv310/bin/python -m py_compile user_agent.py
INTERN_API_KEY=dummy .venv310/bin/python main.py --input_file sample_data/dev.jsonl --output_dir /tmp/cc_verifier_smoke
```

## Done

- [ ] 规则命中题不受影响
- [ ] LLM 路线的 verifier 解析失败时有 fallback
