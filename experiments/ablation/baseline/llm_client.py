import json
import os
import time
from typing import Dict, List

import requests


DEFAULT_API_BASE = "https://chat.intern-ai.org.cn/api/v1/chat/completions"
DEFAULT_MODEL = "intern-s2-preview"



#帮你调用书生 / Intern-S 的大模型接口，并返回模型回答文本
class InternChatClient:
    """Small OpenAI-compatible chat client for the competition sample."""

    def __init__(
        self,
        timeout: int = 120,
        retry: int = 3,
    ) -> None:
        raw_api_key = os.environ.get("INTERN_API_KEY") #从环境变量里读取 API key。
        #按照赛题要求，代码里不能硬编码 API key。README 里也明确说了：不要在代码中写死 API key。正式评测时，平台会提供官方 client，不会用你本地写进去的 key。
        #正确做法是用环境变量。本地调试：把 key 放到环境变量 INTERN_API_KEY
        #操作系统提前保存的一些“全局配置信息”，程序运行时可以读取它们。，这个就是环境变量
        if not raw_api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY.")
        self.authorization = (
            raw_api_key if raw_api_key.startswith("Bearer ") else f"Bearer {raw_api_key}"
        )
        self.api_base = os.environ.get("INTERN_API_BASE", DEFAULT_API_BASE)
        self.model = os.environ.get("INTERN_MODEL", DEFAULT_MODEL)
        self.timeout = timeout
        self.retry = retry

#这个 chat() 函数是真正调用大模型 API 的地方。
#你可以把它理解成：
# 输入 messages
# ↓
# 组装请求
# ↓
# 发送给书生 API
# ↓
# 拿到模型回复
# ↓
# 返回回复文本
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Content-Type": "application/json",
            "Authorization": self.authorization,
        }

        last_error = None
        for attempt in range(self.retry):
            try:
                response = requests.post(
                    self.api_base,
                    headers=headers,
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"]
            except Exception as exc:  # noqa: BLE001 - keep sample robust and simple.
                last_error = exc
                if attempt + 1 < self.retry:
                    time.sleep(2**attempt)

        raise RuntimeError(f"Chat completion failed after {self.retry} attempts: {last_error}")
