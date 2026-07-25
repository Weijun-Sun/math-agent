# nodes 目录说明

这里是 `drt_math` 的流程节点层，按步骤拆开整个求解链。

## 文件说明

- `extract.py`：题意抽取节点。
- `route.py`：路由与能力选择节点。
- `context.py`：上下文组装节点。
- `reason.py`：推理与动作决定节点。
- `execute.py`：工具执行节点。
- `verify.py`：验证节点。
- `recover.py`：失败后的修复节点。
- `finalize.py`：最终输出节点。
- `__init__.py`：包入口。
