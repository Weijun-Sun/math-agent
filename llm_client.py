import json
import os
from pathlib import Path
import time
from typing import Dict, List, Optional

import requests


DEFAULT_API_BASE = "https://chat.intern-ai.org.cn/api/v1/chat/completions"
DEFAULT_MODEL = "intern-s2-preview"


def _load_dotenv(path: Optional[Path] = None) -> None:
    """读取项目根目录 .env，已存在的系统环境变量优先。"""
    env_path = path or Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class InternChatClient:
    """Small OpenAI-compatible chat client for the competition sample."""

    def __init__(
        self,
        timeout: int = 120,
        retry: int = 3,
    ) -> None:
        _load_dotenv()
        raw_api_key = os.environ.get("INTERN_API_KEY")
        if not raw_api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY or create a local .env file.")
        self.authorization = (
            raw_api_key if raw_api_key.startswith("Bearer ") else f"Bearer {raw_api_key}"
        )
        self.api_base = os.environ.get("INTERN_API_BASE", DEFAULT_API_BASE)
        self.model = os.environ.get("INTERN_MODEL", DEFAULT_MODEL)
        self.timeout = timeout
        self.retry = retry

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **extra_params,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        payload.update({key: value for key, value in extra_params.items() if value is not None})
        headers = {
            "Content-Type": "application/json",
            "Authorization": self.authorization,
        }

        request_payloads = [payload]
        if "response_format" in payload:
            fallback_payload = dict(payload)
            fallback_payload.pop("response_format", None)
            request_payloads.append(fallback_payload)

        last_error = None
        for request_payload in request_payloads:
            for attempt in range(self.retry):
                try:
                    response = requests.post(
                        self.api_base,
                        headers=headers,
                        data=json.dumps(request_payload, ensure_ascii=False).encode("utf-8"),
                        timeout=self.timeout,
                    )
                    response.raise_for_status()
                    data = response.json()
                    if "choices" not in data:
                        message = data.get("msg") or data.get("message") or data
                        code = data.get("code", "unknown")
                        raise RuntimeError(f"Unexpected chat response: code={code}, message={message}")
                    return data["choices"][0]["message"]["content"]
                except Exception as exc:  # noqa: BLE001 - keep sample robust and simple.
                    last_error = exc
                    if attempt + 1 < self.retry:
                        time.sleep(2**attempt)

        raise RuntimeError(f"Chat completion failed after {self.retry} attempts: {last_error}")
