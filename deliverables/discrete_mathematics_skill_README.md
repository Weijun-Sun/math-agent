# 离散数学 Skill 交付入口

正式交付文件：`discrete_mathematics_skill_delivery_v1.zip`

压缩包根目录内已经包含完整中文 `README.md` 和 `validate_delivery.py`。负责人解压后先阅读 README，再在解压目录运行：

```powershell
python validate_delivery.py
```

预期输出：

```text
DELIVERY VALIDATION: PASS
```

## 如何接入

将压缩包中的 `math_agent`、`data`、`scripts`、`tests` 和 `reports` 按原相对路径合并到 Challenge-Cup-2026 仓库根目录。不要只复制 `SKILL.md`；正式能力同时依赖 Skill 注册、专题路由、上下文注入、42 个确定性工具和工具结果校验。

合并后运行：

```powershell
python -m pytest -q tests/test_discrete_mathematics_skill.py
python -m pytest -q
python scripts/evaluate_discrete_skill.py --run-tests
```

本次交付前实测：离散专项 `23 passed`，全部 Skill 测试 `33 passed`；440 道课程覆盖题与 220 道相邻学科负样本上的路由召回率、精确率和专题宏平均准确率均为 100%。真实 Intern-S1 无 Skill/有 Skill 成对答题尚未运行，因此模型正确率提升仍标记为 `NOT_MEASURED`。

## 正式评测时如何使用

不需要人工调用。平台仍按原接口调用：

```python
agent.solve(problem, metadata)
```

系统会自动判断题型，加载 `discrete_mathematics` 总卡和一个对应专题卡，然后完成工具增强推理、验证和答案输出。正式答题开始后无需进行额外操作。

## 安全说明

- 压缩包不含教材 PDF、`.env`、API Key、个人绝对路径或下载站信息；
- 原始教材不是运行依赖；
- 本次未执行 Git commit、push 或远程仓库写入。

