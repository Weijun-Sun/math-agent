# 挑战杯数学智能体赛题学习攻略

这份攻略面向当前仓库，目标是回答两个问题：

1. 赛题到底在哪里？
2. 接下来怎么学、怎么做，才能从 baseline 走到可提交、可提分的方案？

## 1. 赛题在哪里

赛题不在某一道固定题里，而在这个任务规范里：

```python
agent.solve(problem: str, metadata: dict) -> dict
```

比赛平台会读取隐藏数学题，调用你提交代码里的 `ReasoningAgent.solve()`，然后用返回的 `final_response` 判分。

当前仓库里最重要的文件是：

```text
README.md          赛题说明、接口规范、提交要求
user_agent.py      你真正要设计和优化的数学智能体
main.py            本地 runner，用来模拟平台调用流程
llm_client.py      本地 Intern-S API 客户端
tools/evaluation/eval_sample.py     本地样例评测脚本
sample_data/       官方样例题
```


```text
数学题 problem
  -> user_agent.py 里的 ReasoningAgent.solve()
  -> 返回 final_response
  -> 官方 judger 判对错
```

最终评分主要看 `final_response` 是否正确。`trace` 只是调试和展示辅助。

## 2. 这个比赛考什么

这不是单纯的 prompt 比赛，也不是传统算法竞赛，而是一个数学智能体工程题。

它主要考：

```text
LLM 调用能力
答案格式控制
多候选生成与选择
数学题型理解
工具/规则辅助计算
本地评测与实验管理
提交稳定性
```

最容易踩的坑：

```text
final_response 太长，judger 抽不到答案
模型推理对了，但最后答案格式错
verifier 输出啰嗦，代码没解析对
本地 sample 过了，但隐藏集题型变化后崩
代码依赖本机路径、API key 或 sample answer
输出文件已存在，runner 跳过旧结果
```

## 3. 当前项目已经做到哪一步

当前已经完成了一个比原 baseline 稳很多的版本：

```text
tools/evaluation/eval_sample.py 可自动评测样例
user_agent.py 会抽取 FINAL_ANSWER
trace 已压缩，输出文件变小
llm_client.py 能显示 API code/msg 错误
样例 sample_outputs_v9 达到 3/3
```

当前样例结果：

```text
idx=0 -> 72
idx=1 -> -1
idx=2 -> -1/8
```

其中 `idx=0` 和 `idx=1` 由窄规则求解器直接处理，`idx=2` 走模型并抽取答案。

## 4. 学习路线总览

建议按这个顺序学：

```text
第 1 层：读懂比赛接口
第 2 层：跑通本地评测
第 3 层：控制 final_response 格式
第 4 层：改 prompt 和多候选策略
第 5 层：加入数学规则/工具
第 6 层：按题型优化
第 7 层：建立自测集和实验记录
第 8 层：准备正式提交
```

不要一开始就堆复杂 Agent。先让系统稳定交出干净答案，再追求更高正确率。

## 5. 第一阶段：读懂接口和数据流

目标：知道平台怎么调用你的代码。

重点读：

```text
README.md
main.py
user_agent.py
sample_data/dev.jsonl
sample_outputs_v9/*.json
```

你需要能解释清楚：

```text
main.py 如何读取 JSONL
ReasoningAgent 如何初始化
solve(problem, metadata) 如何被调用
final_response 如何写入输出 JSON
tools/evaluation/eval_sample.py 如何比较答案
```

验证方式：

```bash
.venv310/bin/python tools/evaluation/eval_sample.py --input_file sample_data/dev.jsonl --output_dir sample_outputs_v9 --show_correct
```

期望看到：

```text
Accuracy: 100.00% (3/3)
```

## 6. 第二阶段：稳定 baseline

目标：不管模型输出多啰嗦，最终都能返回短答案。

核心能力：

```text
识别 FINAL_ANSWER
识别 \boxed{}
识别 LaTeX 分数
识别 Markdown 加粗答案
把 -\frac{1}{8} 变成 -1/8
避免把 prompt 里的占位符当答案
```

当前重点文件：

```text
tools/evaluation/eval_sample.py
user_agent.py
```

建议继续补充的边界样例：

```text
\boxed{72}
答案为 **$-\frac{1}{8}$**
FINAL_ANSWER: \sqrt{2}
FINAL_ANSWER: 3/4
最终答案：x=1
```

## 7. 第三阶段：Prompt 和多候选

目标：让模型少跑偏，少输出草稿，候选之间能互相校验。

推荐结构：

```text
生成候选 3 个
抽取每个候选答案
按答案一致性投票
用 verifier 辅助判断
返回最可信的短答案
```

注意：verifier 也是模型，不要盲信。更稳的优先级是：

```text
规则/工具可验证 > 多候选答案一致 > verifier 判断 > 单个候选自信结论
```

当前 `user_agent.py` 已经有：

```text
policy_agent
verifier_agent
extractor_agent
```

后续可以优化：

```text
让 verifier 输出结构化 JSON
增加答案一致性分数
减少不必要的 verifier 调用
简单题只生成 1 个候选
难题生成 3-5 个候选
```

## 8. 第四阶段：数学工具化

目标：能用代码确定的题，不要完全交给模型。

优先工具化这些题型：

```text
导数、积分、反函数
复分析留数
矩阵行列式、特征值
组合数、排列数、容斥
有限域子域和扩张次数
数论 gcd、同余、CRT
简单概率期望
```

当前已经有两个窄规则：

```text
有限域扩张生成元计数
反函数 + 变限积分求导
```

下一步最建议加：

```text
复分析简单极点留数规则
```

例如：

```text
f(z)=1/((z-1)(z-2)^2(z-3)^3)
Res(f,1)=lim_{z->1}(z-1)f(z)=-1/8
```

这类题很适合用 SymPy 或简单解析做确定性求解。

## 9. 第五阶段：按题型建立策略

建议按这个顺序积累题型：

### 微积分

重点：

```text
变限积分
反函数求导
隐函数
极限
简单积分
```

策略：

```text
先用规则识别典型模板
再用模型解释复杂题
```

### 复分析

重点：

```text
简单极点留数
高阶极点留数
Laurent 展开
围道积分
```

策略：

```text
优先用公式/符号计算
模型负责题意解析
```

### 线性代数

重点：

```text
行列式
矩阵秩
特征值
线性方程组
二次型
```

策略：

```text
用 Python/SymPy 计算，模型做解释
```

### 数论

重点：

```text
gcd
同余
欧拉函数
中国剩余定理
模逆
```

策略：

```text
工具验证非常有效
```

### 组合概率

重点：

```text
排列组合
容斥
递推
期望
条件概率
```

策略：

```text
模型列式，代码算数
```

## 10. 第六阶段：建立自测集

不要只看官方 3 道 sample。

建议新增：

```text
data/dev_extra.jsonl
```

格式：

```json
{"idx": 100, "problem": "题目文本", "answer": "标准答案", "subject": "复分析"}
```

建议数量：

```text
第一批：30 道
第二批：100 道
冲榜前：200+ 道
```

每类题至少准备：

```text
微积分 10
线性代数 10
复分析 10
数论 10
组合概率 10
抽象代数/有限域 10
```

评测命令示例：

```bash
JUPYTER_PLATFORM_DIRS=1 LOCAL_MAX_CONCURRENCY=3 .venv310/bin/python main.py \
  --input_file data/dev_extra.jsonl \
  --output_dir outputs_extra_v1

.venv310/bin/python tools/evaluation/eval_sample.py \
  --input_file data/dev_extra.jsonl \
  --output_dir outputs_extra_v1 \
  --show_correct
```

## 11. 第七阶段：实验记录

建议维护一个简单表：

```text
版本 | 改动 | sample | 自测集 | 平均耗时 | 平均调用次数 | 备注
v1   | 原 baseline | 0/3 | - | 慢 | 9/题 | final_response 太长
v9   | 抽取+规则 | 3/3 | 待测 | 中 | 部分规则免调用 | 当前版本
```

每次只改一个主要变量：

```text
候选数
温度
verifier 次数
答案抽取规则
某个题型工具
prompt
```

不要一次改太多，否则不知道是谁带来的提升或退化。

## 12. 第八阶段：正式提交准备

提交前必须检查：

```text
user_agent.py 存在
ReasoningAgent 类存在
__init__(client) 可以初始化
solve(problem, metadata) 返回 dict
final_response 是非空字符串
requirements.txt 包含依赖
代码中没有硬编码 API key
代码不依赖本地绝对路径
代码不读取 sample answer 或隐藏答案
```

建议运行：

```bash
.venv310/bin/python -m py_compile user_agent.py main.py llm_client.py tools/evaluation/eval_sample.py
```

再运行：

```bash
JUPYTER_PLATFORM_DIRS=1 LOCAL_MAX_CONCURRENCY=3 .venv310/bin/python main.py \
  --input_file sample_data/dev.jsonl \
  --output_dir final_check_outputs

.venv310/bin/python tools/evaluation/eval_sample.py \
  --input_file sample_data/dev.jsonl \
  --output_dir final_check_outputs \
  --show_correct
```

## 13. 推荐的 14 天学习计划

### 第 1-2 天：读懂项目

任务：

```text
读 README.md
读 main.py
读 user_agent.py
跑通 sample
理解 final_response 和 trace
```

产出：

```text
能口头解释平台怎么调用 solve()
能跑 tools/evaluation/eval_sample.py
```

### 第 3-4 天：答案格式和评测

任务：

```text
完善答案抽取
补充 LaTeX/Markdown 测试
整理 20 道自测题
```

产出：

```text
本地评测稳定
输出答案短且干净
```

### 第 5-7 天：工具化高频题型

任务：

```text
加入复分析留数工具
加入简单线代工具
加入数论 gcd/mod 工具
```

产出：

```text
规则命中题直接返回答案
模型调用次数下降
```

### 第 8-10 天：多候选策略

任务：

```text
答案一致性投票
verifier 结构化输出
失败时重新抽取答案
```

产出：

```text
难题正确率提升
模型啰嗦输出不再破坏 final_response
```

### 第 11-12 天：自测集扩展

任务：

```text
扩到 100 道题
按 subject 统计错误率
记录错题原因
```

产出：

```text
知道弱点题型在哪里
```

### 第 13-14 天：提交演练

任务：

```text
清理无关输出目录
检查 requirements.txt
检查无 API key
推送 GitHub
记录 commit SHA
```

产出：

```text
一份可提交的仓库快照
```

## 14. 你现在最该做的下一步

建议按这个顺序继续：

```text
1. 加 data/dev_extra.jsonl，先放 30 道自测题
2. 给 tools/evaluation/eval_sample.py 支持按 subject 汇总正确率
3. 加复分析简单留数规则
4. 加答案一致性投票
5. 统计每题模型调用次数和耗时
```

最重要的原则：

```text
先稳定，再提分。
先本地可评测，再提交。
先确定性工具，再相信模型。
```

