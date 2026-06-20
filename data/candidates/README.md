# 候选题池

这个目录用于放还没有完全确认的候选题。

候选题不能直接作为正式自测集使用，必须先检查：

```text
题面是否完整
标准答案是否可靠
subject 是否标清
是否和已有题过度重复
是否适合作为隐藏题近似训练
```

确认后再复制到：

```text
data/dev_extra.jsonl
```

推荐文件命名：

```text
math_candidates_001.jsonl
m3exam_candidates_001.jsonl
self_candidates_001.jsonl
```
