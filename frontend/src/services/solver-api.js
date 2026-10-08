const API_BASE = import.meta.env.VITE_SOLVER_API || '/api';
const REQUEST_TIMEOUT_MS = Number(import.meta.env.VITE_SOLVER_TIMEOUT_MS || 50 * 60 * 1000);

export async function checkHealth() {
  const response = await fetch(`${API_BASE}/health`, {
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

export async function solveProblem(problem) {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const response = await fetch(`${API_BASE}/solve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ problem, metadata: { source: 'reasoning-desk' } }),
      signal: controller.signal,
    });
    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const body = await response.json();
        detail = body.message || body.error || detail;
      } catch {
        // Keep the HTTP status when the server did not return JSON.
      }
      throw new Error(detail);
    }
    const result = await response.json();
    if (!result || typeof result !== 'object') {
      throw new Error('后端返回了无效结果');
    }
    return { result, usingDemo: false };
  } finally {
    window.clearTimeout(timeout);
  }
}
