# Challenge Cup 2026 数学推理智能体

本项目是面向数学竞赛题的在线解题系统。入口由 `user_agent.py` 统一接入，核心负责题意抽取、skills 路由、上下文装配、步骤规划、循环求解、验证与答案整理。

## 运行入口

- `user_agent.py`：比赛固定入口
- `main.py`：本地批量运行器

## 主流程

1. 题意抽取
2. Skills 路由
3. 上下文装配
4. 步骤规划
5. 循环求解
6. 单步验证与整体验证
7. 答案整理

## 本地运行

```powershell
python main.py --input_file data\test\math_kb_8.4.jsonl --output_dir output\run
```

## 说明

- 平台只会调用 `ReasoningAgent`。
- 返回值必须包含 `final_response`。
- 所有中间 trace 都应保持可序列化。
- 本地调试输出和正式提交输出分开保存。

