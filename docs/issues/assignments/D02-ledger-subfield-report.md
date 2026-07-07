# D02 Ledger Subfield Report

## Owner

未认领

## Goal

让 ledger 和错题报告按 `route_subfield` 聚合，便于队长安排下一轮规则。

## Files

- `tools/evaluation/build_ledger.py`
- `reports/ledgers/`
- `reports/error_analysis/`

## Tasks

- [ ] 从 trace 的 `meta_route` 读取 `subfield`
- [ ] ledger 增加 `route_subfield`
- [ ] markdown 错题报告按 subfield 分组
- [ ] 对缺失 subfield 的旧输出兼容为 `unknown`

## Acceptance

```bash
.venv310/bin/python tools/evaluation/build_ledger.py --input_file sample_data/dev.jsonl --output_dir sample_outputs_v9 --ledger_out /tmp/cc_ledger.jsonl --markdown_out /tmp/cc_report.md
```

## Done

- [ ] ledger 每行都有 `route_subfield`
- [ ] markdown 报告能看到 subfield 聚类
