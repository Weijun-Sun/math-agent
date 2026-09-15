import { createIcons, icons } from 'lucide';
import './styles.css';
import { checkHealth, solveProblem } from './services/solver-api.js';
import { createStore } from './state/store.js';
import { renderApp } from './components/app.js';

const store = createStore({ problem: '', result: null, running: false, elapsed: '00:00', activeView: 'workspace', notice: '', usingDemo: false, backendStatus: 'checking' });
const app = document.querySelector('#app');
let timerId;

function formatElapsed(seconds) {
  const minutes = Math.floor(seconds / 60);
  const remainder = seconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(remainder).padStart(2, '0')}`;
}

function render() {
  app.innerHTML = renderApp(store.getState());
  createIcons({ icons });
  bindEvents();
}

function bindEvents() {
  document.querySelector('#problem-input')?.addEventListener('input', (event) => {
    store.setState({ problem: event.target.value }, { silent: true });
    const counter = document.querySelector('#char-count');
    if (counter) counter.textContent = `${event.target.value.length} 字`;
  });
  document.querySelector('#run-solve')?.addEventListener('click', runSolve);
  document.querySelector('#new-session')?.addEventListener('click', () => {
    store.setState({ problem: '', result: null, usingDemo: false, activeView: 'workspace', notice: '已创建新的解题会话' });
    render();
    document.querySelector('#problem-input')?.focus();
  });
  document.querySelector('#copy-answer')?.addEventListener('click', copyAnswer);
  document.querySelectorAll('[data-view]').forEach((button) => button.addEventListener('click', () => {
    store.setState({ activeView: button.dataset.view, notice: '' });
    render();
  }));
  document.querySelector('#clear-notice')?.addEventListener('click', () => { store.setState({ notice: '' }); render(); });
}

async function runSolve() {
  const { problem } = store.getState();
  if (!problem.trim()) {
    store.setState({ notice: '请先输入一道数学题' });
    render();
    document.querySelector('#problem-input')?.focus();
    return;
  }
  const startedAt = Date.now();
  store.setState({ result: null, running: true, elapsed: '00:00', notice: '推理者已启动，正在展开证明路径…', usingDemo: false });
  render();
  timerId = window.setInterval(() => {
    const seconds = Math.floor((Date.now() - startedAt) / 1000);
    const elapsed = formatElapsed(seconds);
    store.setState({ elapsed }, { silent: true });
    const timer = document.querySelector('#run-timer');
    if (timer) timer.textContent = elapsed;
  }, 500);
  try {
    const { result, usingDemo } = await solveProblem(problem);
    store.setState({ result, usingDemo, notice: result.status === 'success' ? '解题完成' : '后端返回了失败结果' });
  } catch (error) {
    store.setState({ usingDemo: false, notice: `后端请求失败：${error.message}` });
  } finally {
    window.clearInterval(timerId);
    store.setState({ running: false });
    render();
  }
}

async function copyAnswer() {
  const answer = store.getState().result?.final_response || '';
  try {
    await navigator.clipboard.writeText(answer);
    store.setState({ notice: '最终证明已复制到剪贴板' });
  } catch {
    store.setState({ notice: '当前浏览器不允许访问剪贴板' });
  }
  render();
}

store.subscribe(render);
render();

checkHealth()
  .then(() => store.setState({ backendStatus: 'online' }))
  .catch(() => store.setState({ backendStatus: 'offline' }));
