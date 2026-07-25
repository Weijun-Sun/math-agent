import json
import os
import random
from pathlib import Path
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Tuple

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
        rate_limit_retry: int = 5,
        rate_limit_base_delay: float = 10.0,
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
        self.rate_limit_retry = rate_limit_retry
        self.rate_limit_base_delay = rate_limit_base_delay

    @staticmethod
    def _jittered_backoff(base: float, attempt: int) -> float:
        """Return exponential backoff with 20 percent jitter."""
        return base * (2 ** attempt) * random.uniform(0.8, 1.2)

    @staticmethod
    def _retry_after_seconds(response: requests.Response) -> Optional[float]:
        raw_value = response.headers.get("Retry-After")
        if not raw_value:
            return None
        try:
            return max(0.0, float(raw_value))
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(raw_value)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                return None

    def _is_rate_limited(
        self,
        response: requests.Response,
        data: Optional[dict] = None,
    ) -> Tuple[bool, Optional[float]]:
        retry_after = self._retry_after_seconds(response)
        if response.status_code == 429:
            return True, retry_after

        code = None
        if isinstance(data, dict):
            code = data.get("code")
            error = data.get("error")
            if code is None and isinstance(error, dict):
                code = error.get("code")
        if str(code) == "-20048":
            return True, retry_after

        if response.status_code >= 500:
            return True, retry_after
        return False, None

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

        last_error: Optional[Exception] = None
        for request_payload in request_payloads:
            rate_limit_attempts = 0
            normal_attempts = 0
            while normal_attempts < self.retry:
                try:
                    response = requests.post(
                        self.api_base,
                        headers=headers,
                        data=json.dumps(request_payload, ensure_ascii=False).encode("utf-8"),
                        timeout=self.timeout,
                    )

                    # Inspect the body before HTTP error handling because Intern
                    # reports rate limiting as HTTP 400 with code -20048.
                    data: Optional[dict] = None
                    try:
                        parsed = response.json()
                        if isinstance(parsed, dict):
                            data = parsed
                    except ValueError:
                        pass

                    is_rate_limited, retry_after = self._is_rate_limited(response, data)
                    if is_rate_limited:
                        rate_limit_attempts += 1
                        if rate_limit_attempts > self.rate_limit_retry:
                            raise RuntimeError(
                                f"Rate limited after {self.rate_limit_retry} retries: "
                                f"status={response.status_code}"
                            )
                        delay = (
                            retry_after
                            if retry_after is not None
                            else self._jittered_backoff(
                                self.rate_limit_base_delay, rate_limit_attempts - 1
                            )
                        )
                        print(
                            f"  [rate-limit] attempt {rate_limit_attempts}/"
                            f"{self.rate_limit_retry}, sleeping {delay:.1f}s "
                            f"(status={response.status_code})"
                        )
                        time.sleep(delay)
                        continue

                    if response.status_code >= 400:
                        normal_attempts += 1
                        last_error = RuntimeError(
                            f"HTTP {response.status_code}: {data or response.reason}"
                        )
                    elif data and "choices" in data:
                        return data["choices"][0]["message"]["content"]
                    else:
                        normal_attempts += 1
                        code = data.get("code", "unknown") if data else "unknown"
                        message = (
                            data.get("msg") or data.get("message") or data
                            if data
                            else "no JSON body"
                        )
                        last_error = RuntimeError(
                            f"Unexpected chat response: code={code}, message={message}"
                        )
                except requests.RequestException as exc:
                    last_error = exc
                    normal_attempts += 1

                if normal_attempts < self.retry:
                    time.sleep(2 ** (normal_attempts - 1))

        raise RuntimeError(
            f"Chat completion failed after trying all payload variants: {last_error}"
        )
