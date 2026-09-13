# Skill Router Only

只做 `skill` 路由，不进入后面的推理、验证、覆盖检查和答案整理。

默认读取：
- `skill_router_only/skill_tree_bundle_v14/分类路由框架_v1.4`

输出：
- 每题一行 JSONL，包含 `idx`、`subject`、`routing_method`、`selected_skills`、`route_passes`

运行示例：

```powershell
py skill_router_only\route_jsonl.py `
  --input_file data\全量测试集_前六大类.jsonl `
  --output_file output\skill_route_first10.jsonl `
  --limit 10
```
