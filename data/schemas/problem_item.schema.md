# Problem JSONL Schema

本文件说明本项目自测题 JSONL 的推荐字段。它不是严格 JSON Schema，而是队内协作用的字段约定。

## 必填字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `idx` | int/string | 题目唯一 ID，对应输出文件 `{idx}.json` |
| `problem` | string | 题面文本 |
| `answer` | string | 本地评测标准答案 |
| `subject` | string | 题型分类 |

## 推荐字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `source` | string | 来源，如 `sample`、`self`、`MATH`、`M3Exam` |
| `difficulty` | string | `easy` / `medium` / `hard` |
| `tags` | list[string] | 细粒度标签，如 `simple_residue` |
| `notes` | string | 人工备注 |

## Subject 建议取值

```text
复分析
微积分
线性代数
数论
组合概率
抽象代数
几何
其他
```

## 样例

```json
{"idx": 100, "problem": "求函数 $f(z)=\\frac{1}{(z-2)(z-3)^2}$ 在简单极点 $z=2$ 处的留数。", "answer": "1", "subject": "复分析", "source": "self", "difficulty": "easy", "tags": ["simple_residue"]}
```
