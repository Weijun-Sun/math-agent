# Reasoning Desk

Challenge Cup 2026 数学解题智能体的轻量前端工作台。

## 目录

```text
frontend/
├── public/                  # 静态资源
├── src/
│   ├── components/          # 页面与视图片段
│   ├── data/                # 本地演示数据
│   ├── services/            # 后端 API 适配层
│   ├── state/               # 前端状态容器
│   ├── main.js              # 应用入口与事件绑定
│   └── styles.css           # 全局样式与响应式布局
├── index.html
├── package.json
└── README.md
```

## 启动

先在项目根目录启动真实后端：

```powershell
python api_server.py
```

再在 `frontend` 目录启动前端：

```powershell
npm install
npm run dev -- --port 5180
```

开发服务器会把 `/api` 代理到 `http://127.0.0.1:8000`。后端提供 `POST /api/solve` 和 `GET /api/health`：

```json
{
  "problem": "题目内容",
  "metadata": { "source": "reasoning-desk" }
}
```

也可以通过 `VITE_SOLVER_API` 指定后端 API 前缀，通过 `VITE_SOLVER_TIMEOUT_MS` 调整浏览器请求超时时间。后端不可用时，页面会显示错误，不会伪造演示答案。
