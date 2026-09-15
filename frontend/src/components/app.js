import katex from 'katex';
import 'katex/dist/katex.min.css';

function escapeHtml(value = '') {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;').replaceAll("'", '&#039;');
}

const MATH_TOKEN = /(\\begin\{(?:aligned|align\*?|gathered|gather\*?|equation\*?|cases|matrix|pmatrix|bmatrix|array)\}[\s\S]*?\\end\{[^}]+\}|\\\[[\s\S]*?\\\]|\$\$[\s\S]*?\$\$|\\\([\s\S]*?\\\)|(?<!\\)\$[^$\n]+?\$)/g;

function renderLatex(source, displayMode) {
  let tex = String(source || '').trim();
  tex = tex.replace(/^\\\[|\\\]$/g, '').replace(/^\$\$|\$\$$/g, '');
  tex = tex.replaceAll('\\begin{align*}', '\\begin{aligned}').replaceAll('\\end{align*}', '\\end{aligned}');
  tex = tex.replaceAll('\\begin{align}', '\\begin{aligned}').replaceAll('\\end{align}', '\\end{aligned}');
  tex = tex.replaceAll('\\begin{equation*}', '\\begin{aligned}').replaceAll('\\end{equation*}', '\\end{aligned}');
  tex = tex.replaceAll('\\begin{equation}', '\\begin{aligned}').replaceAll('\\end{equation}', '\\end{aligned}');
  if (tex.startsWith('\\(') && tex.endsWith('\\)')) tex = tex.slice(2, -2);
  if (tex.startsWith('$') && tex.endsWith('$')) tex = tex.slice(1, -1);
  return katex.renderToString(tex.trim(), {
    displayMode,
    throwOnError: false,
    strict: 'ignore',
    output: 'htmlAndMathml',
  });
}

function renderMathText(value) {
  const source = String(value || '');
  let cursor = 0;
  let html = '';
  for (const match of source.matchAll(MATH_TOKEN)) {
    const index = match.index ?? 0;
    html += escapeHtml(source.slice(cursor, index)).replaceAll('\n', '<br>');
    const token = match[0];
    const displayMode = token.startsWith('$$') || token.startsWith('\\[') || token.startsWith('\\begin');
    html += displayMode
      ? `<div class="math-block">${renderLatex(token, true)}</div>`
      : renderLatex(token, false);
    cursor = index + token.length;
  }
  html += escapeHtml(source.slice(cursor)).replaceAll('\n', '<br>');
  return html;
}

const views = [
  { id: 'workspace', icon: 'layout-dashboard', label: '解题工作台' },
  { id: 'history', icon: 'history', label: '历史会话', count: '12' },
  { id: 'settings', icon: 'sliders-horizontal', label: '运行配置' },
];

function formatDuration(ms) { return ms ? `${(Number(ms) / 1000).toFixed(1)}s` : '刚刚'; }

function activityItems(result) {
  return (Array.isArray(result.trace) ? result.trace : []).map((event, index) => ({
    agent: event.step || '推理流程',
    round: index + 1,
    summary: event.content?.next
      ? `${event.content.next}${event.content.context_tokens ? ` · 上下文 ${event.content.context_tokens} tokens` : ''}`
      : event.content?.reason || event.event_type || '已完成工作流事件',
    duration_ms: event.content?.elapsed_seconds ? Number(event.content.elapsed_seconds) * 1000 : 0,
  }));
}

function renderSidebar(state) {
  return `<aside class="sidebar"><div class="brand"><div class="brand-mark">∴</div><div><strong>Reasoning Desk</strong><span>Challenge Cup 2026</span></div></div><button class="new-session" id="new-session"><i data-lucide="plus"></i><span>新建解题</span><kbd>N</kbd></button><nav class="nav" aria-label="主导航">${views.map((view) => `<button class="nav-item ${state.activeView === view.id ? 'active' : ''}" data-view="${view.id}"><i data-lucide="${view.icon}"></i><span>${view.label}</span>${view.count ? `<em>${view.count}</em>` : ''}</button>`).join('')}</nav><div class="sidebar-bottom"><div class="model-chip"><span class="pulse"></span><div><strong>Intern-S2-Preview</strong><small>本地推理引擎</small></div><i data-lucide="chevron-right"></i></div><div class="user"><div class="avatar">AI</div><div><strong>研究工作区</strong><small>本地环境</small></div><span class="online-dot"></span></div></div></aside>`;
}

function renderTopbar(state) {
  const title = views.find((view) => view.id === state.activeView)?.label || '解题工作台';
  const backendOnline = state.backendStatus === 'online';
  const backendLabel = state.backendStatus === 'checking' ? 'CHECKING' : backendOnline ? 'API ONLINE' : 'API OFFLINE';
  return `<header class="topbar"><div class="crumb"><span>工作台</span><i data-lucide="chevron-right"></i><strong>${title}</strong></div><div class="top-actions"><span class="local-badge ${backendOnline ? '' : 'is-offline'}"><span class="pulse"></span>${backendLabel}</span><button class="icon-button" title="复制会话 ID" aria-label="复制会话 ID"><i data-lucide="hash"></i></button><button class="avatar small" title="研究工作区">AI</button></div></header>`;
}

function renderPipeline(state, result) {
  const stages = [['01', '推理者', '展开证明路径'], ['02', '证明状态', '提交可核查结论'], ['03', '覆盖检查', '判断材料是否完整'], ['04', '答案整理', '输出最终证明']];
  const done = !state.running && Boolean(state.result);
  return `<div class="pipeline">${stages.map(([number, title, detail], index) => `<div class="pipeline-step ${done ? 'done' : state.running && index === 0 ? 'active' : ''}"><span class="step-number">${done ? '✓' : number}</span><div><strong>${title}</strong><small>${detail}</small></div>${index < 3 ? '<span class="step-line"></span>' : ''}</div>`).join('')}</div>`;
}

function renderActivity(result) {
  return activityItems(result).map((item, index, all) => `<div class="activity-item"><div class="activity-marker ${index === all.length - 1 ? 'current' : ''}">${index === all.length - 1 ? '•' : '✓'}</div><div class="activity-content"><div class="activity-meta"><strong>${escapeHtml(item.agent || '推理流程')}</strong><span>${formatDuration(item.duration_ms)}</span></div><p>${escapeHtml(item.summary || item.reason || '已完成处理')}</p><small>ROUND ${String(item.round || index + 1).padStart(2, '0')}</small></div></div>`).join('') || '<div class="empty-state">启动推理后，这里会显示每一轮处理节点。</div>';
}

function renderProofState(result) {
  const proof = result.proof_state || {};
  const confirmed = Array.isArray(proof.confirmed) ? proof.confirmed : [];
  const blockers = Array.isArray(result.proof_state_blockers) ? result.proof_state_blockers : [];
  const status = result.proof_state_ready ? '已闭合' : '待推进';
  const details = confirmed.length
    ? confirmed.slice(-4).map((item) => `<li>${escapeHtml(item.claim || item.proof || '')}</li>`).join('')
    : '<li>尚未提交可核查结论</li>';
  return `<div class="panel proof-state-panel"><div class="panel-head compact"><div><h3>证明状态</h3><span class="answer-status"><span></span>${status}</span></div><span class="round-label">${confirmed.length} 条结论</span></div><div class="proof-state-body"><strong>当前义务</strong><p>${escapeHtml(proof.current_obligation || '无')}</p><strong>已确认结论</strong><ul>${details}</ul>${blockers.length ? `<div class="proof-state-blockers"><strong>待处理</strong><p>${escapeHtml(blockers.join('；'))}</p></div>` : ''}</div></div>`;
}

function renderWorkspace(state) {
  const result = state.result || {};
  const coverageComplete = result.latest_coverage_check?.status === 'sufficient' || result.latest_coverage_check?.status === 'complete';
  return `<div class="content"><section class="intro"><div><p class="eyebrow">数学推理工作台 / ${state.result ? 'LIVE SESSION' : 'READY'}</p><h1>把一道题，交给<br><em>多轮推理。</em></h1></div><div class="intro-meta"><span>当前模式</span><strong>自主证明</strong><span>证明状态</span><strong>启用 · 唯一权威记忆</strong><span>覆盖检查</span><strong>答案整理前执行</strong></div></section>${state.notice ? `<div class="notice"><i data-lucide="info"></i><span>${escapeHtml(state.notice)}</span><button id="clear-notice" title="关闭提示" aria-label="关闭提示"><i data-lucide="x"></i></button></div>` : ''}<section class="solve-grid"><div class="panel problem-panel"><div class="panel-head"><div><span class="panel-kicker">01 / INPUT</span><h2>题目</h2></div><span class="char-count" id="char-count">${state.problem.length} 字</span></div><textarea id="problem-input" placeholder="在这里输入数学问题…" aria-label="数学题目">${escapeHtml(state.problem)}</textarea><div class="input-footer"><span class="input-hint">支持自然语言与 TeX 公式</span><button class="run-button" id="run-solve" ${state.running ? 'disabled' : ''}><i data-lucide="play"></i><span>${state.running ? '推理进行中' : '开始推理'}</span></button></div></div><div class="panel status-panel"><div class="panel-head"><div><span class="panel-kicker">02 / PIPELINE</span><h2>运行状态</h2></div><span class="status-live ${state.running ? 'is-running' : state.result ? 'is-done' : ''}">${state.running ? 'RUNNING' : state.result ? 'COMPLETED' : 'STANDBY'}</span></div><div class="timer"><strong id="run-timer">${state.elapsed}</strong><span>本次会话</span></div>${renderPipeline(state, result)}</div></section><section class="section-heading"><div><span class="panel-kicker">03 / OBSERVABILITY</span><h2>推理现场</h2></div><div class="section-tabs"><button class="tab active">全部活动</button><button class="tab">原始轨迹</button></div></section><section class="observability-grid"><div class="panel activity-panel"><div class="panel-head compact"><h3>活动流</h3><span class="live-label"><span class="pulse"></span>实时</span></div><div class="activity-list">${renderActivity(result)}</div></div><div class="panel coverage-panel"><div class="panel-head compact"><h3>覆盖检查</h3><span class="round-label">第 ${result.rounds || 0} 轮</span></div><div class="coverage-state"><div class="coverage-ring ${coverageComplete ? 'success' : 'danger'}">${coverageComplete ? '✓' : '!'}</div><div><strong>${coverageComplete ? '材料已覆盖题目要求' : '等待检查结果'}</strong><p>${escapeHtml(result.latest_coverage_check?.reason || '完成一轮推理后，覆盖检查器会在这里报告。')}</p></div></div><div class="coverage-foot"><span>检查目标</span><strong>结论完整性 · 推导闭合 · 边界条件</strong></div></div></section><section class="section-heading answer-heading"><div><span class="panel-kicker">04 / OUTPUT</span><h2>解题结果</h2></div><button class="text-button" id="copy-answer"><i data-lucide="copy"></i>复制答案</button></section><section class="output-grid"><div class="panel answer-panel"><div class="panel-head compact"><div><h3>最终证明</h3><span class="answer-status"><span></span>${state.result ? '已完成整理' : '等待后端结果'}</span></div><span class="answer-id">ANSWER / 075</span></div><div class="answer-copy">${renderMathText(result.final_response || '运行推理后，最终证明会显示在这里。')}</div></div>${renderProofState(result)}</section></div>`;
}

function renderHistory() {
  return `<div class="content simple-view"><div class="view-header"><div><p class="eyebrow">SESSION ARCHIVE</p><h1>历史会话</h1><p>保留每次推理的输入、轮次和最终答案。</p></div><button class="run-button" data-view="workspace"><i data-lucide="plus"></i>新建解题</button></div><div class="panel table-panel"><div class="table-row table-head"><span>会话</span><span>题目摘要</span><span>轮次</span><span>状态</span><span>更新时间</span></div>${['相邻因子与平方数', '组合恒等式证明', '数论边界讨论'].map((item, i) => `<div class="table-row"><strong>SESSION ${String(75 - i).padStart(3, '0')}</strong><span>${item}</span><span>${3 + i} 轮</span><span class="tag pass">已完成</span><span>${i ? '昨天' : '刚刚'}</span></div>`).join('')}</div></div>`;
}

function renderSettings() {
  return `<div class="content simple-view"><div class="view-header"><div><p class="eyebrow">RUNTIME CONFIG</p><h1>运行配置</h1><p>查看当前智能体链路的关键运行参数。</p></div></div><div class="settings-list panel"><label><span><strong>推理模型</strong><small>负责展开数学证明路径</small></span><select><option>Intern-S2-Preview</option><option>本地自定义模型</option></select></label><label><span><strong>证明状态记忆</strong><small>保留已提交结论和待关闭义务</small></span><input type="checkbox" checked></label><label><span><strong>覆盖检查</strong><small>答案整理前执行一次完整性检查</small></span><input type="checkbox" checked></label></div></div>`;
}

export function renderApp(state) {
  const body = state.activeView === 'workspace' ? renderWorkspace(state) : state.activeView === 'history' ? renderHistory() : renderSettings();
  return `<div class="shell">${renderSidebar(state)}<main class="main">${renderTopbar(state)}${body}</main></div>`;
}
