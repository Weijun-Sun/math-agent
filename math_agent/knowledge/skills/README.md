# Skills 目录说明

这里保存技能注册表、通用技能卡片和按学科归档的技能材料。

## 目录结构

- `general/`：通用计算、微积分、方程、几何、矩阵、优化、概率、证明、验证和答案格式技能。
- `subjects/`：比赛学科技能。每个学科独立目录，包含技能说明和可选验证示例。
- `registry.py`：运行时技能注册表入口。
- `solve-discrete-mathematics/`：离散数学 Skill 的标准资源目录。
- `discrete_math.py`：离散数学 Skill 的项目路由适配层，负责分类、任务类型识别和参考文件加载。
- `__init__.py`：包入口。

## 来源

`general/` 来自对手项目 `challeng_final_submit-main/skills`；
`subjects/` 来自对手项目 `ICMA-main/skills_pythonscripts`，其内容与
`MathRouterAgent-main/skills` 的对应文件一致。技能文件作为知识资产保存，
不会自动改变当前在线解题流程。
