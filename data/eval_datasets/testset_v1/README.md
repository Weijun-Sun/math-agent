# 数学智能体极难测试集 1.0

## 当前状态

本目录用于构建赛事比例下的 2000 道极难隔离测试集。当前已冻结类别配额和数据契约；尚未把未经模型实测的候选题宣称为最终测试集。

赛事说明 PDF 只确认 112 道题覆盖 18 个子领域，没有列出逐类数量。逐类计数以用户提供的 112 题分布表为准，使用 Hamilton 最大余数法扩展到 2000 题。配额见 `allocation.json`。

截至 2026-08-04，已完成第一轮可复现库存审计：四个来源共形成 36,448 个题面指纹，并与仓库 2,374 道既有题交叉比较；0 条解析错误，发现 2,266 个规范化精确重复簇、4,478 个结构模板簇和 2,574 对额外近重复候选。库存输出只含哈希、计数和相对定位，不含外部题面、答案或解答。此数字是母题库存，不是 36,448 道合格难题。

第二轮已生成严格满足 18 类配额的 2,000 槽私有创作队列：180 槽引用既有 HELL-180 复核题，原始推导与逐题独立交叉复核均已闭环，仍等待有效模型筛选；其余 1,820 槽等待实质创作。队列由 642 个结构化种子、327 个 Advanced-A 单元、498 个 Advanced-B 单元、353 个 Advanced-C 单元和 180 个存量题引用组成。队列不含题面或答案，不能称为 2,000 道成品。权威快照位于仓库外 `C:\TestsetV1-private\authoring_queue_v2_20260805_0205\`，`authoring_queue.jsonl` SHA-256 为 `e0aa875ea089fd947478af3122108ca5b13b5b864bbb7ffce385ac602ffe4bee`。

为避免“只做 2,000 道、筛掉一题就缺额”，每个目标槽进一步生成 3 个不同候选尝试，共 6,000 个私有元数据任务，最终每槽最多保留 1 个。其中 180 个存量题各有 1 次原题盲测与 2 次实质改写备选；其余槽各有 3 次实质创作，总计 5,820 次实质改写任务。权威计划位于仓库外 `C:\TestsetV1-private\candidate_attempt_plan_v2_20260805_0205\`，`candidate_attempt_plan.jsonl` SHA-256 为 `39295c1bd190f15325339d137633ec31816b900d81905a6d434bcd5f48408df8`。这仍是创作计划，不是 6,000 道题。

当前文件职责：

- `contest_distribution.json`：用户分布截图与赛事 PDF 的证据哈希、18 类原始计数；
- `allocation.json`：2000 题冻结配额；
- `source_registry.json`：来源快照、代码/数据许可、用途和保守映射规则；
- `candidate.schema.json`：私有创作候选的最小契约；
- `scripts/testset_v1/freeze_allocation.py`：精确复算配额；
- `scripts/testset_v1/inventory_sources.py`：不复制题面的库存、映射和重复审计；
- `scripts/testset_v1/build_authoring_queue.py`：复核母题定位并生成 2,000 槽私有创作队列；
- `scripts/testset_v1/audit_atomic_source_locators.py`：把 Advanced 槽映射到底层 PDF/压缩包并复核文件完整性；
- `scripts/testset_v1/build_harvard_mit_atomic_evidence.py`：闭合 Harvard 专题切片与 MIT 18.700 的逐题 PDF、题号和页边界；
- `scripts/testset_v1/build_advanced_c_atomic_evidence.py`：闭合 MIT 6.262、18.445、6.436J 的逐题 PDF 与题号；
- `scripts/testset_v1/merge_atomic_source_evidence.py`：把三层证据合并为 1,178 槽完整原子定位表；
- `scripts/testset_v1/build_candidate_attempt_plan.py`：把 2,000 个目标槽扩成 6,000 个可淘汰候选任务；
- `scripts/testset_v1/validate_authoring_batch.py`：校验私有草稿的 schema、队列绑定、真实证据哈希和未筛选状态；
- `scripts/testset_v1/scan_draft_contamination.py`：对 38,822 行本地指纹库存做规范化、结构和近 SimHash 初筛；
- `scripts/testset_v1/prepare_blind_review_batch.py`：生成只含随机 ID/题面的盲审文件，并把金标物理隔离；
- `scripts/testset_v1/validate_blind_review_response.py`：在不读取金标的前提下验证盲审 ID 全覆盖、字段语义、重复/漏题、响应哈希及 review manifest 一致性；
- `scripts/testset_v1/screen_intern_blind.py`：只读取严格盲包，按托管 API 当前公开的 `thinking_mode`、`top_p` 与自适应 `max_tokens=0` 契约请求，并在仓库外保存不可覆盖、可续跑的 Intern-S 响应证据；
- `scripts/testset_v1/freeze_packages.py`：终验后使用密钥生成物理隔离的盲题包和私有判分包。

复现命令：

```powershell
py scripts/testset_v1/freeze_allocation.py --check
py scripts/testset_v1/inventory_sources.py registry-check
py scripts/testset_v1/inventory_sources.py inventory --strict --near-duplicates `
  --compare data/problem_test/intern_s1_eval_verified_core.jsonl `
  --compare data/eval_datasets/hardest_180_questions_labeled.jsonl
py scripts/testset_v1/build_authoring_queue.py
py scripts/testset_v1/audit_atomic_source_locators.py
py scripts/testset_v1/build_harvard_mit_atomic_evidence.py
py scripts/testset_v1/build_advanced_c_atomic_evidence.py
py scripts/testset_v1/build_candidate_attempt_plan.py
py scripts/testset_v1/validate_authoring_batch.py --help
py scripts/testset_v1/scan_draft_contamination.py --help
py scripts/testset_v1/prepare_blind_review_batch.py --help
py scripts/testset_v1/validate_blind_review_response.py --help
py scripts/testset_v1/screen_intern_blind.py --help
```

正式托管 API 探针必须显式冻结模型和采样参数。`max_tokens=0` 表示让书生服务自适应到当前可支持的最大输出长度；不得用人为偏小的上限制造 `finish_reason=length`。例如：

```powershell
py scripts/testset_v1/screen_intern_blind.py `
  --blind C:\TestsetV1-private\blind_batch\01_blind_questions.jsonl `
  --output-dir C:\TestsetV1-private\model_runs\run_id `
  --base-url https://chat.intern-ai.org.cn/api/v1 `
  --model intern-s1-pro --temperature 0.8 --top-p 0.95 `
  --max-tokens 0 --enable-thinking
```

参数依据应随运行清单留存访问日期与来源：书生[托管 API 文档](https://internlm.intern-ai.org.cn/api/document?lang=zh)、[Intern-S1 模型卡](https://huggingface.co/internlm/Intern-S1)及 [Intern-S1-Pro generation_config](https://huggingface.co/internlm/Intern-S1-Pro/blob/main/generation_config.json)。不同模型不得共用未核验的采样默认值。

审计输出写入被 Git 忽略的 `tmp/testset_v1_inventory/`。该目录不能交给答题模型。

冻结脚本要求候选文件、证据索引、密钥、盲包和判分包全部位于仓库外；任何已存在的输出目录都不会被覆盖。正式模式必须提供冻结后的 2,000 槽 `--authoring-queue` 与 `--artifact-index`。证据索引中的双金标推导、污染扫描、盲审、模型请求、响应和运行证据必须指向真实文件，冻结器会重算字节数与 SHA-256。它还会检查 2,000 总量、18 类配额、模块名、槽位/母题绑定、题族与参数模板唯一、四模式各 3 次有效运行及逐题难度阈值，并只向盲包写入 `id/problem`。

正式发布固定绑定当前 allocation 与 candidate schema 哈希；只有开发测试可显式使用 `--unsafe-dev`。`infra_failure`、截断、无效题、协议、抽取和评分器故障都不能作为“模型被难倒”的证据。

## 正式配额

| 板块 | 112题数 | Testset 1.0 |
|---|---:|---:|
| 离散数学 | 24 | 429 |
| 数值分析 | 13 | 232 |
| 测度积分 | 11 | 196 |
| 微分几何 | 9 | 161 |
| 概率论 | 8 | 143 |
| 抽象代数 | 8 | 143 |
| 随机过程 | 7 | 125 |
| 复分析 | 7 | 125 |
| 常微分方程 | 5 | 89 |
| 统计推断 | 4 | 71 |
| 泛函分析 | 4 | 71 |
| 线性回归 | 3 | 54 |
| 偏微分方程 | 3 | 53 |
| 非基础及进阶课程 | 2 | 36 |
| 高等代数 | 1 | 18 |
| 运筹学 | 1 | 18 |
| 数学分析 | 1 | 18 |
| 拓扑学 | 1 | 18 |
| 合计 | 112 | 2000 |

线性回归和偏微分方程的精确余数相同。冻结规则为：余数优先、原题数优先、仍相同时按赛事表固定顺序，因此分配为 54 和 53。

## “极难”准入规则

公开名题本身不能证明模型会失败，因为可能已经进入训练语料。最终题必须同时满足：

1. 题面自包含、有稳定金标，不使用开放问题或依赖未提供图表的题；
2. 公开来源只作母题和难度标尺，最终题至少包含一种实质结构变换，不接受只换数字或变量名；
3. 金标至少经过两条独立推导，计算题还需确定性程序、符号计算、穷举或最优性证书之一；
4. 证明题具有逐项评分 rubric，并检查必要性、充分性、退化边界和反例；
5. 与现有仓库、公开候选源和最终集进行精确、规范化及语义近重复检查；
6. 在冻结提示、工具和 token 预算下执行无 Skill、端到端 Skill、强制正确模块三种盲测；
7. 只有在强制正确模块后 Intern-S 系列仍出现稳定数学失败，且强 GPT 模型至少一次实质失败时，才能标为 `frontier_hard`；
8. 如果模型全部失败但金标未通过双人独立复核，该题仍不得入选。

目标集不包含简单校准题。最终聚合目标是：Intern-S 强制模块完整正确率不高于 20%，强 GPT 完整正确率不高于 40%。这些是实测门槛，不是收集阶段的主观标签。

## 候选池

- 原始来源池不少于 10000 题；
- 规范化并完成来源审计的候选不少于 6000 题；
- 经过重复、污染、可解性和金标审查后进入模型筛选；
- 最终只保留 2000 题，严格满足 `allocation.json`。

优先来源为官方大学资格考试、带官方解答的高阶课程、Putnam/IMO 等官方档案以及许可明确的高难数学基准。经典题不直接复制到最终盲测集。

第一轮库存仍存在五个按标签计数的绝对缺口：数值分析 161、测度积分 141、随机过程 78、泛函分析 36、偏微分方程 25。并且内部矩阵库存在把高中几何映射为微分几何、把初等代数映射为高等代数等错误，因此“原标签数量已够”不代表该模块可以入选。后续必须从官方高阶课程和资格考试补源并逐题复核。

第二轮已经从 MIT OCW、UMD、UCI、Harvard、Wisconsin 和 Utah 等官方页面补入高阶课程与资格考试母题源，原先五类来源数量缺口已关闭。`advanced_source_summary.json` 记录三组清单哈希及保守覆盖；但 `final_item_count` 与 `frontier_hard_verified_count` 仍为 0，表示尚未把母题误报成最终题。

创作队列复审发现 Advanced-C 中统计推断/线性回归的聚合清单不足以证明每个序号的专题归属，因此没有使用臆造的序号切片；这两个板块改由题目级映射已核验的内部 VERIFIED_CORE 种子填满。离散数学内部池在结构去重后只有 160 个可用种子，剩余名额由 Omni-MATH 母题补齐，最终构成为 10 个存量题引用、160 个内部种子和 259 个 Omni 母题。MIT OCW 的 CC BY-NC-SA 状态已按源清单保留，其余权利未明确资料仍只作内部母题。

Advanced 原子定位审计覆盖全部 1,178 槽和 246 个底层来源工件：243 份 PDF 与 3 个 ZIP 的哈希、字节、PDF 页数或 ZIP CRC 全部通过。基础审计直接闭合 903 槽；随后用独立的 Harvard/MIT 证据闭合 61 槽，用 MIT 6.262、18.445、6.436J 证据闭合 214 槽，合并后 1,178/1,178 槽均落到具体 PDF 与文档内题序号，0 槽未解析。完整定位文件 `atomic_locator_complete.jsonl` SHA-256 为 `8680d583bcd96ee87389a799dcb37ad888bb98b2d870a4d367ee16d1f4fcb1e3`。6.436J 清单把两份考试声称为 24 道，但实际顶层题为 5+7=12 道，因此概率论只采用可审计的 99 个单元，并由结构化种子补足配额。另有 17 个 optional/practice 单元被显式标记，创作时必须二次筛除或确认。权威审计位于仓库外 `C:\TestsetV1-private\source_audit_v2_20260805_0205\`，不保存题面。

当前环境已能访问 `intern-s1`、`intern-s1-pro` 等正式模型标识。早期探针在 8192 或 16384 输出 token 被截断；这些都不记数学失败。核对当前官方托管 API 文档后，发现服务使用 `thinking_mode`，且 `max_tokens=0` 会自适应最大输出长度；旧版探针发送的部署框架专用字段不再作为正式固定配置证据。筛选器已升级并增加回归测试，完整 18 类、多轮、官方参数筛选仍未完成。

hosted-v2 首个正式可判分探针已经闭合：`intern-s1-pro` 在 `thinking_mode=true`、`temperature=0.8`、`top_p=0.95`、`max_tokens=0` 下以 `finish_reason=stop` 返回，31,335 个输出 token，且完整等价解出离散 V1 首题。该结果只证明协议链路有效并淘汰这一候选，不代表其余题或完整数据集的模型表现；正式门禁仍要求逐题、多模式、多次有效运行。

## 防泄漏结构

正式盲题只允许出现：

```text
id
problem
assets（可选）
```

`id` 必须随机且不含 `DM`、`PDE`、`PR` 等模块缩写；题目必须在冻结后进行密钥洗牌，不能按模块连续排列。模块、专题、答案类型、来源、难度、答案、解答、评分点和模型运行结果全部放入私有评测包。

## 评测分解

每道题至少运行三种模式：

1. `raw_no_skill`：测基础模型能力；
2. `end_to_end`：测路由、Skill、工具、输出协议的整体能力；
3. `oracle_route`：强制正确模块，单独测数学推理和模块 Skill。

报告必须把格式解析失败、路由失败、工具失败、评分器失败和真实数学错误分开统计，禁止把系统管线错误当作数学能力不足。
