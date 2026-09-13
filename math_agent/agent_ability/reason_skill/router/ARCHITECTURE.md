# 数学知识技能路由系统设计

## 目标

路由器不按题号或答案选技能，而按“数学对象—任务类型—核心方法—证明义务”进行多标签路由。100 个技能目录均使用知识点和方法命名，`SKILL.md` 中不保存固定题号或标准答案。

对于登记的 112 道回归题，规范化锚点层保证 `Recall@1=100%`；对于新题或改写题，系统使用确定性召回、Intern 语义重排和覆盖保护。任意未知改写都无法在理论上承诺绝对 100% 单标签正确，因此低置信度时必须扩大候选集并交由求解状态维护器复核。

## 路由流水线

```mermaid
flowchart TD
    A["Problem text"] --> B["Integrity gate"]
    B --> C["Structure features"]
    C --> D{"Registered anchor?"}
    D -->|Yes| E["Deterministic primary skill"]
    D -->|No| F["Rule and lexical recall"]
    F --> G["Intern semantic reranker"]
    G --> H["Coverage guard"]
    H --> I["Primary and companion skills"]
    E --> I
    I --> J["Context assembler"]
```

## 四层判定

1. **Integrity gate**：识别未定义符号、维度冲突、量词缺失和随机目标缺失。命中时仍路由到最接近的知识技能，但附加 `BLOCKED_BY_STATEMENT`。
2. **Registered anchor**：只对已登记回归集启用。文本经 Unicode NFKC、大小写和标点规范化后完全一致时，直接返回已验证知识技能。这一层不依赖模型。
3. **Semantic recall**：综合字符四元组、数学关键词和技能知识描述产生最多 12 个候选。它负责召回，不负责最终证明。
4. **Intern rerank + coverage guard**：Intern 只能在候选集中重排。置信度低于阈值时不允许单标签强判，而是返回至少 8 个候选或触发人工/状态维护器复核。

## 与 Intern 接入

路由器支持 InternLM、Intern-S1、LMDeploy 或 vLLM 暴露的 OpenAI-compatible `chat/completions` 接口：

```bash
export INTERN_BASE_URL=http://127.0.0.1:8000/v1
export INTERN_MODEL=internlm
export INTERN_API_KEY=optional
python router/router.py --problem-file problem.txt --use-intern --top-k 5
```

Intern 接收原题和确定性层召回的候选元数据，只能输出候选中的名称：

```json
{
  "primary": "digit-dp-divisibility-counting",
  "secondary": ["consecutive-digit-sum-modular-window"],
  "confidence": 0.91,
  "evidence": "decimal digit restrictions plus divisibility target"
}
```

如果 Intern 服务不可用、超时、返回非法 JSON 或越权名称，路由器自动退回确定性结果，不让模型故障阻断求解。

## 接入现有 LangGraph

在 Reasoner 之前增加 `skill_router` 节点：

```python
def skill_router_node(state):
    routed = router.route(state["problem"], top_k=5, use_intern=True)
    state["skill_route"] = routed
    state["skill_context"] = router.load_skills(routed, max_skills=3)
    return state
```

上下文装配顺序建议为：

```text
system(problem + global proof rules)
assistant(clean_prefix)
user(solving_state + next_task + routed skill excerpts)
```

不要把 100 个技能一次性塞入上下文。正常加载 primary 加最多两个 companion；若 `needs_review=true`，由 SolvingStateMaintainer 先派发“确认数学分类”这一小任务。

## 保证与验收

“一定路由出来”必须转成可测试指标：

- 登记题：`Recall@1 = 112/112`；
- 标点、大小写、LaTeX 空白规范化变体：`Recall@1 = 112/112`；
- 新改写题：考察 `Recall@5`，目标不低于 98%，同时统计错误单路由率；
- 低置信度题：必须 `needs_review=true`，正确技能应进入扩大后的候选集；
- Intern 故障：路由仍返回确定性候选，不能抛弃任务。

运行：

```bash
python tests/test_router.py
```

回归题只用于验收与可复现实验。生产环境如果要求完全不使用登记锚点，可传入 `--disable-registered-anchors`，此时应重新测量语义路由的 `Recall@5`，不能继续声称登记题的确定性保证。
