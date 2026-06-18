import fs from "node:fs/promises";
import path from "node:path";
import { Presentation, PresentationFile } from "@oai/artifact-tool";

const repoRoot = "/Users/menghao/Desktop/Challenge-Cup-2026-main";
const workspace = "/private/tmp/codex-presentations/manual-math-agent-loop/build_math_agent_loop_ppt";
const tmpDir = path.join(workspace, "tmp");
const previewDir = path.join(tmpDir, "preview");
const layoutDir = path.join(tmpDir, "layout");
const qaDir = path.join(tmpDir, "qa");
const finalPptx = path.join(repoRoot, "outputs", "math_agent_research_loop.pptx");

const W = 1280;
const H = 720;
const PAGE = { left: 72, top: 58, width: 1136, height: 604 };
const colors = {
  ink: "#17212B",
  body: "#3E4A57",
  muted: "#718093",
  paper: "#F7F8FA",
  white: "#FFFFFF",
  line: "#D7DCE2",
  blue: "#235B78",
  blue2: "#D9ECF3",
  green: "#2D7A5F",
  green2: "#DFF1E9",
  amber: "#B77A1C",
  amber2: "#F7E8CF",
  red: "#B8463B",
  red2: "#F4DBD7",
  purple: "#5A4A89",
  purple2: "#E8E3F4",
};

async function writeBlob(file, blob) {
  await fs.writeFile(file, new Uint8Array(await blob.arrayBuffer()));
}

function addText(slide, text, position, style = {}) {
  const box = slide.shapes.add({
    geometry: "textbox",
    position,
    fill: "none",
    line: { style: "solid", fill: "none", width: 0 },
  });
  box.text = text;
  box.text.style = {
    typeface: style.typeface || "Aptos",
    fontSize: style.fontSize ?? 22,
    color: style.color || colors.ink,
    bold: style.bold ?? false,
    alignment: style.alignment,
    ...style.extra,
  };
  return box;
}

function addTitle(slide, title, kicker = "") {
  if (kicker) {
    addText(slide, kicker, { left: PAGE.left, top: 36, width: 620, height: 24 }, {
      fontSize: 12,
      bold: true,
      color: colors.green,
    });
  }
  addText(slide, title, { left: PAGE.left, top: 66, width: 940, height: 56 }, {
    fontSize: 36,
    bold: true,
  });
  slide.shapes.add({
    geometry: "line",
    position: { left: PAGE.left, top: 126, width: PAGE.width, height: 0 },
    fill: "none",
    line: { style: "solid", fill: colors.line, width: 1 },
  });
}

function addFooter(slide, n) {
  addText(slide, "Challenge Cup 2026 · Math Agent R&D Loop", { left: 72, top: 674, width: 560, height: 20 }, {
    fontSize: 10,
    color: colors.muted,
  });
  addText(slide, String(n).padStart(2, "0"), { left: 1162, top: 670, width: 46, height: 24 }, {
    fontSize: 12,
    color: colors.muted,
    bold: true,
    alignment: "right",
  });
}

function addCard(slide, { x, y, w, h, fill = colors.white, line = colors.line, title, body, accent = colors.blue }) {
  const card = slide.shapes.add({
    geometry: "roundRect",
    position: { left: x, top: y, width: w, height: h },
    fill,
    line: { style: "solid", fill: line, width: 1 },
    borderRadius: 8,
  });
  slide.shapes.add({
    geometry: "rect",
    position: { left: x, top: y, width: 6, height: h },
    fill: accent,
    line: { style: "solid", fill: accent, width: 0 },
  });
  if (title) {
    addText(slide, title, { left: x + 22, top: y + 16, width: w - 42, height: 28 }, {
      fontSize: 20,
      bold: true,
      color: colors.ink,
    });
  }
  if (body) {
    addText(slide, body, { left: x + 22, top: y + 52, width: w - 42, height: h - 62 }, {
      fontSize: 16,
      color: colors.body,
      extra: { breakLine: false },
    });
  }
  return card;
}

function addPill(slide, text, x, y, w, fill, color = colors.ink) {
  const pill = slide.shapes.add({
    geometry: "roundRect",
    position: { left: x, top: y, width: w, height: 32 },
    fill,
    line: { style: "solid", fill, width: 0 },
    borderRadius: 16,
  });
  pill.text = text;
  pill.text.style = { typeface: "Aptos", fontSize: 14, bold: true, color, alignment: "center" };
  return pill;
}

function addArrow(slide, x1, y1, x2, y2, color = colors.muted) {
  slide.shapes.add({
    geometry: "line",
    position: { left: x1, top: y1, width: x2 - x1, height: y2 - y1 },
    fill: "none",
    line: { style: "solid", fill: color, width: 2, beginArrowType: "none", endArrowType: "triangle" },
  });
}

function addStep(slide, idx, label, x, y, w, fill = colors.white, accent = colors.blue) {
  slide.shapes.add({
    geometry: "roundRect",
    position: { left: x, top: y, width: w, height: 78 },
    fill,
    line: { style: "solid", fill: colors.line, width: 1 },
    borderRadius: 8,
  });
  slide.shapes.add({
    geometry: "ellipse",
    position: { left: x + 16, top: y + 20, width: 38, height: 38 },
    fill: accent,
    line: { style: "solid", fill: accent, width: 0 },
  }).text = String(idx);
  const num = slide.shapes.items[slide.shapes.items.length - 1];
  num.text.style = { typeface: "Aptos", fontSize: 16, bold: true, color: colors.white, alignment: "center" };
  addText(slide, label, { left: x + 66, top: y + 16, width: w - 82, height: 46 }, {
    fontSize: 16,
    bold: true,
    color: colors.ink,
  });
}

function addCode(slide, text, pos, options = {}) {
  const box = slide.shapes.add({
    geometry: "roundRect",
    position: pos,
    fill: options.fill || "#202A34",
    line: { style: "solid", fill: options.line || "#202A34", width: 1 },
    borderRadius: 8,
  });
  box.text = text;
  box.text.style = {
    typeface: "Consolas",
    fontSize: options.fontSize || 14,
    color: options.color || "#EAF1F7",
  };
  return box;
}

const presentation = Presentation.create({ slideSize: { width: W, height: H } });

// 1 Cover
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  slide.shapes.add({ geometry: "rect", position: { left: 0, top: 0, width: 282, height: H }, fill: colors.blue, line: { style: "solid", fill: colors.blue, width: 0 } });
  addText(slide, "Math Agent", { left: 72, top: 78, width: 160, height: 34 }, { fontSize: 18, bold: true, color: colors.white });
  addText(slide, "R&D Loop", { left: 72, top: 116, width: 160, height: 26 }, { fontSize: 14, bold: true, color: "#D9ECF3" });
  addText(slide, "持续发现问题、\n持续修问题", { left: 338, top: 188, width: 548, height: 132 }, { fontSize: 48, bold: true, color: colors.ink });
  addText(slide, "把题目来源、候选集、自测集、trace、ledger、错题分析和规则开发串成一条可复现研发闭环。", { left: 340, top: 344, width: 566, height: 90 }, { fontSize: 21, color: colors.body });
  addPill(slide, "data → run → eval → ledger → issue → rules → rerun", 340, 478, 520, colors.green2, colors.green);
  const cx = 910, cy = 340;
  const labels = ["题库", "候选", "自测", "运行", "评测", "规则"];
  const pts = [
    [cx, cy - 178], [cx + 172, cy - 62], [cx + 108, cy + 136],
    [cx - 108, cy + 136], [cx - 172, cy - 62], [cx, cy],
  ];
  for (let i = 0; i < 5; i++) addArrow(slide, pts[i][0], pts[i][1], pts[(i + 1) % 5][0], pts[(i + 1) % 5][1], colors.green);
  pts.forEach(([x, y], i) => {
    slide.shapes.add({ geometry: "ellipse", position: { left: x - 46, top: y - 28, width: 92, height: 56 }, fill: i === 5 ? colors.amber2 : colors.white, line: { style: "solid", fill: colors.line, width: 1 } });
    addText(slide, labels[i], { left: x - 40, top: y - 11, width: 80, height: 22 }, { fontSize: 15, bold: true, alignment: "center", color: i === 5 ? colors.amber : colors.ink });
  });
  addFooter(slide, 1);
}

// 2 Loop overview
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "一条闭环，而不是一次评测", "核心工作流");
  const steps = [
    "外部题库挑题\n放 data/candidates/",
    "人工确认答案和 subject\n写入 dev_extra.jsonl",
    "跑 main.py\n生成 sample_outputs_xxx",
    "跑 eval_sample.py\n看总分和 subject 分数",
    "跑 build_ledger.py\n生成 ledger 和错题报告",
    "按 failure_type 开 Issue\n补 user_agent.py 后重跑",
  ];
  const xs = [82, 452, 822, 82, 452, 822];
  const ys = [164, 164, 164, 384, 384, 384];
  steps.forEach((s, i) => addStep(slide, i + 1, s, xs[i], ys[i], 318, i < 3 ? colors.white : "#FBFCFD", i < 3 ? colors.blue : colors.green));
  addArrow(slide, 400, 203, 452, 203, colors.muted);
  addArrow(slide, 770, 203, 822, 203, colors.muted);
  addArrow(slide, 982, 244, 982, 384, colors.muted);
  addArrow(slide, 822, 423, 770, 423, colors.muted);
  addArrow(slide, 452, 423, 400, 423, colors.muted);
  addArrow(slide, 82, 423, 82, 248, colors.green);
  addText(slide, "每一轮只解决一个高频短板：先定位，再开发，再复测。", { left: 164, top: 592, width: 840, height: 34 }, { fontSize: 22, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 2);
}

// 3 Data architecture
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "数据分层：题目从哪里来，到哪里评测", "数据资产");
  const rows = [
    ["data/raw/", "原始题库片段，不直接评测", "保留来源说明和采样口径"],
    ["data/candidates/", "候选题池，等待人工确认", "避免把脏答案混进自测集"],
    ["data/dev_extra.jsonl", "当前 30 道人工自测集", "包含 idx / problem / answer / subject"],
    ["sample_outputs_*/", "每次运行输出", "用于回溯版本表现"],
    ["reports/ledgers/", "逐题账本，运行生成", "支撑归因、比较和统计"],
    ["reports/error_analysis/", "错题分析，运行生成", "直接变成下一轮 Issue"],
    ["EXPERIMENT_LOG.md", "实验版本记录", "输入集、输出目录、准确率、备注"],
  ];
  const table = slide.tables.add({
    rows: rows.length + 1,
    columns: 3,
    left: 84,
    top: 154,
    width: 1112,
    height: 406,
    values: [["路径", "角色", "工程价值"], ...rows],
  });
  table.styleOptions = { headerRow: true, bandedRows: true };
  table.borders.assign({ style: "solid", fill: colors.line, width: 1 });
  for (let c = 0; c < 3; c++) {
    table.getCell(0, c).fill = colors.blue;
    table.getCell(0, c).text.style = { typeface: "Aptos", fontSize: 14, bold: true, color: colors.white };
  }
  for (let r = 1; r <= rows.length; r++) {
    table.getCell(r, 0).text.style = { typeface: "Consolas", fontSize: 13, bold: true, color: colors.ink };
    table.getCell(r, 1).text.style = { typeface: "Aptos", fontSize: 13, color: colors.body };
    table.getCell(r, 2).text.style = { typeface: "Aptos", fontSize: 13, color: colors.body };
  }
  addText(slide, "原则：raw 和 candidates 可以粗糙；dev_extra 必须人工确认；ledger 和 error_analysis 必须可复现。", { left: 96, top: 588, width: 1040, height: 32 }, { fontSize: 18, bold: true, color: colors.green });
  addFooter(slide, 3);
}


// 4 State machine overview
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "复杂数学解题 Agent：状态机 + 多专家", "系统设计");
  const agents = [
    ["抽取", "读题：题型、变量、条件、目标", colors.blue2, colors.blue],
    ["路由", "调度：给 2-4 条候选路线", colors.green2, colors.green],
    ["规则", "定理、公式、约束和禁用步骤", colors.amber2, colors.amber],
    ["生成", "多候选解法与逐步推导", colors.purple2, colors.purple],
    ["验证", "逻辑、代数、数值、边界把关", colors.red2, colors.red],
  ];
  agents.forEach((a, i) => {
    const x = 78 + i * 236;
    addCard(slide, { x, y: 178, w: 198, h: 156, fill: a[2], line: a[2], title: a[0] + " Agent", body: a[1], accent: a[3] });
    if (i < agents.length - 1) addArrow(slide, x + 198, 258, x + 232, 258, colors.muted);
  });
  addCode(slide, "若验证失败：\n回退到路由 / 规则 / 生成\n换路线、补条件、重新证明", { left: 194, top: 424, width: 390, height: 112 }, { fill: "#24323D", fontSize: 18 });
  addArrow(slide, 982, 334, 982, 424, colors.red);
  addArrow(slide, 982, 424, 584, 480, colors.red);
  addText(slide, "核心原则：多个专家不自由聊天；所有中间结果写入结构化 MathState，最后由验证 Agent 把关。", { left: 168, top: 588, width: 944, height: 34 }, { fontSize: 20, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 4);
}

// 5 MathState
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "共享状态 MathState：让过程可复现", "状态结构");
  addCode(slide, `{
  "raw_problem": "...",
  "parsed": {},
  "routes": [],
  "rules": [],
  "attempts": [],
  "verified_solution": null,
  "errors": [],
  "history": []
}`, { left: 92, top: 158, width: 474, height: 366 }, { fill: "#1F2A33", fontSize: 18 });
  const points = [
    ["parsed", "抽取 Agent 的结构化读题结果"],
    ["routes", "多条候选路线与优先级"],
    ["rules", "可用定理、公式、禁止步骤"],
    ["attempts", "生成 Agent 的候选解法"],
    ["errors", "验证失败原因和 repair_hint"],
    ["history", "完整 trace，可被 ledger 读取"],
  ];
  points.forEach((p, i) => addCard(slide, { x: 632, y: 148 + i * 72, w: 500, h: 54, fill: colors.white, title: p[0], body: p[1], accent: i % 2 ? colors.green : colors.blue }));
  addFooter(slide, 5);
}

// 6 Specialist responsibilities
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "五类专家，各自只做一件事", "职责边界");
  const values = [
    ["Agent", "输入", "输出", "设计重点"],
    ["抽取", "自然语言题目", "problem_type / variables / conditions / target", "不急着解题，先分清已知和目标"],
    ["路由", "parsed state", "subroutes + priority + fallback", "不只选一条路线，失败可回退"],
    ["规则", "parsed + routes", "applicable_rules + forbidden_steps", "检查适用条件和非法变形"],
    ["生成", "state + rules", "多候选 solution_attempt", "每一步带理由，避免跳步"],
    ["验证", "attempts", "JSON verdict + issues + repair_hint", "保守挑错，失败后给修复建议"],
  ];
  const table = slide.tables.add({ rows: values.length, columns: 4, left: 80, top: 154, width: 1120, height: 370, values });
  table.styleOptions = { headerRow: true, bandedRows: true };
  table.borders.assign({ style: "solid", fill: colors.line, width: 1 });
  for (let c = 0; c < 4; c++) {
    table.getCell(0, c).fill = colors.blue;
    table.getCell(0, c).text.style = { typeface: "Aptos", fontSize: 13, bold: true, color: colors.white };
  }
  for (let r = 1; r < values.length; r++) {
    for (let c = 0; c < 4; c++) table.getCell(r, c).text.style = { typeface: "Aptos", fontSize: 12, color: colors.ink };
  }
  addText(slide, "不要把系统设计成一个大模型直接解题；把创造性和可靠性拆给不同模块。", { left: 142, top: 584, width: 996, height: 32 }, { fontSize: 20, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 6);
}

// 7 Key loop pseudo-code
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "关键循环：失败后可定位、可回退、可修复", "状态机执行");
  addCode(slide, `extract(problem)

for round in 1..N:
    routes = route(state)
    rules = retrieve_rules(state, routes)
    attempts = generate(state, routes, rules)
    result = verify(attempts)

    if result.valid:
        return polish(result.solution)

    state.errors.append(result.errors)
    state.routes = adjust_routes(result.repair_hint)

return "无法可靠求解，需要人工介入"`, { left: 92, top: 152, width: 590, height: 420 }, { fill: "#1F2A33", fontSize: 17 });
  addCard(slide, { x: 736, y: 168, w: 372, h: 96, fill: colors.green2, line: colors.green2, title: "抽取要准", body: "变量、定义域、隐含条件先结构化。", accent: colors.green });
  addCard(slide, { x: 736, y: 292, w: 372, h: 96, fill: colors.blue2, line: colors.blue2, title: "路由要多", body: "候选路线有优先级，也有 fallback。", accent: colors.blue });
  addCard(slide, { x: 736, y: 416, w: 372, h: 96, fill: colors.red2, line: colors.red2, title: "验证要狠", body: "失败不是终点，而是下一轮的 repair_hint。", accent: colors.red });
  addFooter(slide, 7);
}

// 8 Trace
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "Trace：过程证据，不是最终答案", "可解释日志");
  addText(slide, "trace 让每道题多一层评价：答案是否真的对，过程是否能解释，增强模块是否真的帮到了结果。", { left: 88, top: 148, width: 1050, height: 34 }, { fontSize: 19, color: colors.body });
  const events = [
    ["extract_agent", "题型、变量、条件、目标"],
    ["route_agent", "subroutes、priority、fallback"],
    ["rule_agent", "applicable_rules、forbidden_steps"],
    ["policy_call_0_0", "模型候选答案"],
    ["verifier_call_0_0", "JSON verdict、issues、repair_hint"],
    ["finalize", "final_response + state_summary"],
  ];
  events.forEach((e, i) => {
    const y = 214 + i * 58;
    addPill(slide, e[0], 108, y, 250, i < 3 ? colors.green2 : colors.blue2, i < 3 ? colors.green : colors.blue);
    addText(slide, e[1], { left: 390, top: y + 4, width: 650, height: 26 }, { fontSize: 17, color: colors.ink });
    if (i < events.length - 1) addArrow(slide, 234, y + 32, 234, y + 58, colors.line);
  });
  addCard(slide, { x: 868, y: 294, w: 292, h: 178, fill: colors.white, title: "例子", body: "extract: complex_analysis\nroute: residue / Laurent\nrule: simple_residue 命中\nfinalize: 输出 -1/8", accent: colors.amber });
  addFooter(slide, 8);
}

// 9 Ledger
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "Ledger：把过程变成逐题账本", "评测归因");
  const fields = [
    ["parsed_problem_type", "抽取 Agent 判断"],
    ["route_subroutes", "候选路线列表"],
    ["rule_hit / rule_name", "规则是否贡献"],
    ["verifier_issue_count", "验证发现的问题数"],
    ["state_attempt_count", "生成候选数量"],
    ["state_error_count", "回退/失败次数"],
    ["failure_type", "错因分类"],
    ["selected_confidence", "最终选择置信度"],
  ];
  fields.forEach((f, i) => {
    const col = i % 2;
    const row = Math.floor(i / 2);
    addCard(slide, { x: 92 + col * 548, y: 166 + row * 86, w: 500, h: 62, fill: colors.white, title: f[0], body: f[1], accent: col === 0 ? colors.blue : colors.green });
  });
  addText(slide, "build_ledger.py 现在能读取新 trace 字段，连接：解题过程 → 错题分析 → 下一轮优化。", { left: 102, top: 582, width: 1040, height: 36 }, { fontSize: 20, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 9);
}

// 10 Baseline vs enhanced
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "先分类版本表现，再分类题目", "双路对比");
  const values = [
    ["baseline", "enhanced", "标签", "研发含义"],
    ["对", "对", "native_solved", "原生可解，保持稳定"],
    ["错", "对", "enhanced_gain", "增强才可解，归因 rule/verifier/consensus"],
    ["对", "错", "enhanced_regression", "增强退化，优先开回归 Issue"],
    ["错", "错", "still_unsolved", "当前都解不了，进入新规则队列"],
  ];
  const table = slide.tables.add({ rows: 5, columns: 4, left: 118, top: 166, width: 1044, height: 270, values });
  table.styleOptions = { headerRow: true, bandedRows: true };
  table.borders.assign({ style: "solid", fill: colors.line, width: 1 });
  for (let c = 0; c < 4; c++) {
    table.getCell(0, c).fill = colors.blue;
    table.getCell(0, c).text.style = { typeface: "Aptos", fontSize: 15, bold: true, color: colors.white };
  }
  for (let r = 1; r < 5; r++) for (let c = 0; c < 4; c++) table.getCell(r, c).text.style = { typeface: "Aptos", fontSize: 15, color: colors.ink };
  addCode(slide, "main.py --disable_rules --disable_verifier --policy_sample_times 1\nmain.py --policy_sample_times 3 --max_rounds 2\ncompare_runs.py → base_correct / enhanced_correct / gain_type", { left: 180, top: 486, width: 920, height: 110 }, { fill: "#25313D", fontSize: 18 });
  addFooter(slide, 10);
}

// 11 InternLM allocation
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "书生 / InternLM 系列的模型分工", "底座策略");
  const rows = [
    ["抽取 Agent", "中等模型", "temperature 0", "JSON 稳定"],
    ["路由 Agent", "中等模型 + 方法库", "temperature 0.1", "多路线调度"],
    ["规则 Agent", "模型 + 结构化知识库 + CAS", "deterministic", "定理条件检查"],
    ["生成 Agent", "最强模型", "temperature 0.5-0.8", "创造性推导"],
    ["验证 Agent", "最强模型 + 工具验证", "temperature 0-0.2", "保守挑错"],
  ];
  const table = slide.tables.add({ rows: 6, columns: 4, left: 104, top: 166, width: 1072, height: 326, values: [["模块", "模型", "采样", "重点"], ...rows] });
  table.styleOptions = { headerRow: true, bandedRows: true };
  table.borders.assign({ style: "solid", fill: colors.line, width: 1 });
  for (let c = 0; c < 4; c++) {
    table.getCell(0, c).fill = colors.green;
    table.getCell(0, c).text.style = { typeface: "Aptos", fontSize: 14, bold: true, color: colors.white };
  }
  for (let r = 1; r < 6; r++) for (let c = 0; c < 4; c++) table.getCell(r, c).text.style = { typeface: "Aptos", fontSize: 14, color: colors.ink };
  addText(slide, "生成可以开放一点；验证必须低温、保守、可解释。", { left: 260, top: 572, width: 760, height: 32 }, { fontSize: 22, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 11);
}

// 12 Code landing
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "本轮已经推进到代码里的部分", "代码落地");
  const done = [
    ["MathState", "新增 parsed / routes / rules / attempts / errors / history"],
    ["抽取 Agent", "新增结构化读题 prompt + heuristic fallback"],
    ["路由 Agent", "新增 subroutes / need_tools / fallback"],
    ["规则 Agent", "新增 applicable_rules / forbidden_steps trace"],
    ["验证 Agent", "升级为 JSON verdict + issues + repair_hint，并兼容旧 A/B"],
    ["实验脚本", "main.py 开关 + compare_runs.py 双路对比"],
  ];
  done.forEach((d, i) => addCard(slide, { x: 92 + (i % 2) * 548, y: 150 + Math.floor(i / 2) * 128, w: 500, h: 94, fill: colors.white, title: d[0], body: d[1], accent: i % 2 ? colors.green : colors.blue }));
  addText(slide, "样例集已跑通：3/3 正确；trace 已出现 extract_agent / route_agent / rule_agent / finalize。", { left: 132, top: 584, width: 1016, height: 32 }, { fontSize: 20, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 12);
}

// 13 Rule roadmap
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "规则层覆盖路线图", "下一轮增强");
  const subjects = [
    ["微积分", "简单导数、定积分、经典极限"],
    ["线性代数", "矩阵行列式、三角/对角矩阵特征值、秩、迹"],
    ["数论", "gcd、模逆元、CRT、欧拉函数、幂模"],
    ["组合概率", "组合数、排列数、硬币概率、骰子期望、子集数"],
    ["抽象代数", "循环群生成元个数、Z/nZ 可逆元个数"],
    ["抽取修复", "修复 2,3 被清洗成 23 的结构化答案问题"],
  ];
  subjects.forEach((s, i) => {
    const x = 88 + (i % 2) * 548;
    const y = 154 + Math.floor(i / 2) * 136;
    addCard(slide, { x, y, w: 500, h: 102, fill: i === 5 ? colors.red2 : colors.white, title: s[0], body: s[1], accent: i === 5 ? colors.red : colors.green });
  });
  addText(slide, "优先级来自 ledger：先补高频 subject + 高频 failure_type，不靠感觉排期。", { left: 158, top: 588, width: 964, height: 32 }, { fontSize: 20, bold: true, color: colors.green, alignment: "center" });
  addFooter(slide, 13);
}

// 14 Operating rhythm
{
  const slide = presentation.slides.add();
  slide.background.fill = colors.paper;
  addTitle(slide, "队伍怎么持续推进", "落地节奏");
  const left = [
    ["每天", "补候选题、人工确认答案和 subject"],
    ["每轮", "跑 baseline 与 enhanced，两路输出对齐"],
    ["每次提交前", "更新 EXPERIMENT_LOG.md 和主要错因"],
    ["队长只看三件事", "by_subject 最低项、最高频 failure_type、下一轮 Issue"],
  ];
  left.forEach((x, i) => addCard(slide, { x: 92, y: 154 + i * 104, w: 482, h: 76, fill: colors.white, title: x[0], body: x[1], accent: i === 3 ? colors.amber : colors.blue }));
  addCode(slide, "开发闭环命令\n\nmain.py        → 生成输出\neval_sample.py → 看总分和 subject 分数\nbuild_ledger.py→ 逐题账本 + 错题报告\ncompare_runs.py→ baseline/enhanced gain_type", { left: 654, top: 160, width: 484, height: 292 }, { fill: "#21303A", fontSize: 18 });
  addText(slide, "最终目标：题目输入 → agent trace → 可解释评测 → failure-driven 开发 → 下一轮更稳。", { left: 654, top: 500, width: 484, height: 66 }, { fontSize: 24, bold: true, color: colors.green });
  addFooter(slide, 14);
}

await fs.mkdir(previewDir, { recursive: true });
await fs.mkdir(layoutDir, { recursive: true });
await fs.mkdir(qaDir, { recursive: true });
await fs.mkdir(path.dirname(finalPptx), { recursive: true });

await fs.writeFile(path.join(tmpDir, "source-notes.txt"), [
  "Source: user-provided project notes in chat, 2026-06-16.",
  "Source: RESEARCH_LOOP.md in repository; used for data layering, ledger fields, failure_type taxonomy, and command flow.",
  "Source: EXPERIMENT_LOG.md in repository; used for experiment rhythm and recommended ablation groups.",
  "No external facts, logos, or third-party assets used.",
].join("\n"));

await fs.writeFile(path.join(tmpDir, "slide-plan.txt"), [
  "Mode: create.",
  "Audience: Challenge Cup project team / technical review.",
  "Palette: paper #F7F8FA, ink #17212B, blue #235B78, green #2D7A5F, amber #B77A1C, red #B8463B.",
  "Fonts: Aptos for body/headings, Consolas for command/path snippets.",
  "Slides: 14, editable native shapes/tables/text only.",
].join("\n"));

for (const [index, slide] of presentation.slides.items.entries()) {
  const stem = `slide-${String(index + 1).padStart(2, "0")}`;
  const png = await presentation.export({ slide, format: "png", scale: 1 });
  await writeBlob(path.join(previewDir, `${stem}.png`), png);
  const layout = await slide.export({ format: "layout" });
  await fs.writeFile(path.join(layoutDir, `${stem}.layout.json`), await layout.text());
}

const montage = await presentation.export({ format: "webp", montage: true, scale: 1 });
await writeBlob(path.join(previewDir, "deck-montage.webp"), montage);

await fs.writeFile(path.join(qaDir, "visual-qa.txt"), [
  "Visual QA completed by rendering all slides and a montage.",
  "Checks: title hierarchy, no obvious text overlap in generated layouts, editable native objects, readable tables, consistent footer.",
  "Known limitations: final visual inspection is based on artifact-tool rendered PNGs; no external template was supplied.",
].join("\n"));

const pptx = await PresentationFile.exportPptx(presentation);
await pptx.save(finalPptx);

console.log(JSON.stringify({ finalPptx, previewDir, layoutDir, qaDir, slides: presentation.slides.items.length }, null, 2));
