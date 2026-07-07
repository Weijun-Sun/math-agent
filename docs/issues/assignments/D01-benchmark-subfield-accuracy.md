# D01 Benchmark Subfield Accuracy

## Owner

未认领

## Goal

扩展 `tools/evaluation/benchmark_router.py`，让它同时报告 subject 和 subfield 准确率。

## Files

- `tools/evaluation/benchmark_router.py`
- `data/candidates/subfield_router_seed.jsonl`

## Tasks

- [ ] 读取 JSONL 中的 `subfield`
- [ ] 输出 `known_subfield_accuracy`
- [ ] 输出 subfield mismatch counts
- [ ] 支持 `--json`

## Acceptance

```bash
.venv310/bin/python tools/evaluation/benchmark_router.py --input_file data/candidates/subfield_router_seed.jsonl
.venv310/bin/python tools/evaluation/benchmark_router.py --input_file data/candidates/subfield_router_seed.jsonl --json
```

## Done

- [ ] 18 seed subfield accuracy 为 100%
- [ ] JSON 输出能被脚本消费
