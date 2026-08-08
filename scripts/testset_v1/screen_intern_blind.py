"""Run an auditable Intern-S screen against a physically blind JSONL package.

Only the blind allowlist (``id``, ``problem``, optional ``assets``) is read.  The
command never opens a judge/gold file and refuses to place responses inside the
repository.  A run is resumable when its blind-file hash, selection, prompt,
and generation configuration are unchanged.

This harness records model responses; it does not decide mathematical
correctness.  Only a non-empty response with ``finish_reason == "stop"`` is
eligible for later gold scoring.  Truncation, timeouts, HTTP failures, and
other non-stop finishes are invalid screening evidence, never mathematical
failures.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import tempfile
import unicodedata
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlparse

import requests


ROOT = Path(__file__).resolve().parents[2]
MANIFEST_NAME = "run_manifest.json"
MANIFEST_VERSION = "testset-v1-intern-screen-2"
ARTIFACT_VERSION = "testset-v1-intern-response-2"
PROMPT_RENDERER_VERSION = "raw-math-v1"
SCREEN_MODE = "raw_no_skill"
HOSTED_PROTOCOL_VERSION = "intern-hosted-chatapi-2026-08-05"
HOSTED_API_DOC_URL = "https://internlm.intern-ai.org.cn/api/document?lang=zh"
BLIND_KEYS = {"id", "problem", "assets"}
KEY_ENV_NAMES = ("INTERNLM_API_KEY", "INTERN_API_KEY")
FIXED_CONFIG_KEYS = (
    "endpoint",
    "model",
    "temperature",
    "top_p",
    "max_tokens",
    "thinking_mode",
    "timeout_seconds",
    "attempts_per_id",
)
ZERO_HASH = "0" * 64
SYSTEM_PROMPT = (
    "Solve the following mathematics problem independently. Give a precise final answer "
    "and enough rigorous reasoning to verify it. Do not assume access to hidden metadata, "
    "reference answers, judges, or external tools."
)


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def canonical_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(value)).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def ensure_outside_repository(path: Path, repository: Path = ROOT) -> None:
    try:
        path.resolve().relative_to(repository.resolve())
    except ValueError:
        return
    raise ValueError("screening output must be outside the repository")


def resolve_api_key(environment: Mapping[str, str]) -> Tuple[str, str]:
    found = [(name, environment[name].strip()) for name in KEY_ENV_NAMES if environment.get(name, "").strip()]
    if not found:
        joined = " or ".join(KEY_ENV_NAMES)
        raise ValueError(f"missing API credential: set {joined}")
    distinct = {value for _, value in found}
    if len(distinct) > 1:
        raise ValueError("INTERNLM_API_KEY and INTERN_API_KEY are both set but differ")
    return found[0][1], found[0][0]


def normalize_endpoint(base_url: str) -> str:
    value = base_url.strip().rstrip("/")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("base URL must be an absolute http(s) URL")
    if value.endswith("/chat/completions"):
        return value
    return value + "/chat/completions"


def canonical_model_id(model_id: str) -> str:
    """Normalize only case and hyphen glyphs; never collapse model suffixes.

    Intern's service may echo ``Intern-S1`` for a requested ``intern-s1``.
    Snapshot-bearing suffixes remain significant, so ``intern-s1`` and
    ``intern-s1-pro`` cannot compare equal.
    """

    value = unicodedata.normalize("NFC", model_id).strip().casefold()
    value = re.sub(r"[\u058a\u05be\u1400\u1806\u2010-\u2015\u2e17\u2e1a\u2e3a-\u2e3b\u2e40\u301c\u3030\u30a0\ufe31-\ufe32\ufe58\ufe63\uff0d]", "-", value)
    return re.sub(r"-+", "-", value)


def read_blind_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid blind JSON at line {line_number}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"blind line {line_number} is not an object")
            extra = set(row) - BLIND_KEYS
            if extra:
                raise ValueError(
                    f"blind line {line_number} contains forbidden fields: {sorted(extra)}"
                )
            item_id = row.get("id")
            problem = row.get("problem")
            if not isinstance(item_id, str) or not item_id.strip():
                raise ValueError(f"blind line {line_number} has no non-empty id")
            if item_id in seen:
                raise ValueError(f"duplicate blind id: {item_id}")
            if not isinstance(problem, str) or not problem.strip():
                raise ValueError(f"blind line {line_number} has no non-empty problem")
            if "assets" in row and not isinstance(row["assets"], list):
                raise ValueError(f"blind line {line_number} assets must be an array")
            seen.add(item_id)
            rows.append(row)
    if not rows:
        raise ValueError("blind JSONL contains no questions")
    return rows


def parse_requested_ids(values: Sequence[str]) -> List[str]:
    requested: List[str] = []
    seen: set[str] = set()
    for value in values:
        for item_id in value.split(","):
            normalized = item_id.strip()
            if not normalized:
                continue
            if normalized in seen:
                raise ValueError(f"duplicate requested id: {normalized}")
            seen.add(normalized)
            requested.append(normalized)
    return requested


def select_rows(
    rows: Sequence[Dict[str, Any]], requested_ids: Sequence[str], limit: Optional[int]
) -> List[Dict[str, Any]]:
    if limit is not None and limit <= 0:
        raise ValueError("limit must be positive")
    by_id = {row["id"]: row for row in rows}
    if requested_ids:
        missing = [item_id for item_id in requested_ids if item_id not in by_id]
        if missing:
            raise ValueError(f"requested blind ids not found: {missing}")
        selected = [by_id[item_id] for item_id in requested_ids]
    else:
        selected = list(rows)
    return selected[:limit] if limit is not None else selected


def render_messages(row: Mapping[str, Any]) -> List[Dict[str, Any]]:
    user_content = str(row["problem"]).strip()
    assets = row.get("assets")
    if assets:
        user_content += "\n\nBlind asset descriptors (verbatim JSON):\n" + json.dumps(
            assets, ensure_ascii=False, sort_keys=True, allow_nan=False
        )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]


@dataclass(frozen=True)
class ScreenConfig:
    endpoint: str
    model: str
    temperature: float
    top_p: float
    max_tokens: int
    thinking_mode: bool
    timeout_seconds: float
    attempts_per_id: int
    credential_env: str

    def validate(self) -> None:
        normalize_endpoint(self.endpoint)
        if not self.model.strip():
            raise ValueError("model must be non-empty")
        if not math.isfinite(self.temperature) or self.temperature < 0:
            raise ValueError("temperature must be a finite non-negative number")
        if not math.isfinite(self.top_p) or not 0 < self.top_p <= 1:
            raise ValueError("top_p must be finite and in (0, 1]")
        if self.max_tokens < 0:
            raise ValueError("max_tokens must be non-negative; 0 requests the service maximum")
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.attempts_per_id <= 0:
            raise ValueError("attempts_per_id must be positive")
        if self.credential_env not in KEY_ENV_NAMES:
            raise ValueError("credential_env is not an approved Intern key name")

    def public_dict(self) -> Dict[str, Any]:
        value = asdict(self)
        value["endpoint"] = normalize_endpoint(self.endpoint)
        return value

    def fixed_dict(self) -> Dict[str, Any]:
        public = self.public_dict()
        return {key: public[key] for key in FIXED_CONFIG_KEYS}


def fixed_config_dict(value: Mapping[str, Any]) -> Dict[str, Any]:
    try:
        return {key: value[key] for key in FIXED_CONFIG_KEYS}
    except KeyError as exc:
        raise ValueError(f"run configuration is missing {exc.args[0]}") from exc


@dataclass
class HTTPResult:
    status_code: int
    json_body: Optional[Any]
    text_body: str = ""


@dataclass
class ScreenRunResult:
    manifest: Dict[str, Any]
    created_attempts: int


class RequestsOpenAIClient:
    def __init__(self, endpoint: str, api_key: str, timeout_seconds: float) -> None:
        self.endpoint = normalize_endpoint(endpoint)
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def create(self, payload: Mapping[str, Any]) -> HTTPResult:
        response = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=dict(payload),
            timeout=self.timeout_seconds,
        )
        try:
            body: Optional[Any] = response.json()
        except (ValueError, json.JSONDecodeError):
            body = None
        return HTTPResult(status_code=response.status_code, json_body=body, text_body=response.text)


def request_payload(config: ScreenConfig, messages: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "model": config.model,
        "messages": list(messages),
        "temperature": config.temperature,
        "top_p": config.top_p,
        "max_tokens": config.max_tokens,
        "stream": False,
        # The official Intern API documents ``thinking_mode`` for Intern-S.
        # Do not send vLLM-only or undocumented controls: the hosted service
        # may silently ignore them, making an ostensibly fixed run ambiguous.
        "thinking_mode": config.thinking_mode,
    }


def response_details(raw: Any) -> Tuple[Optional[str], Optional[str], Dict[str, Any], bool]:
    if not isinstance(raw, dict):
        return None, None, {}, False
    served_model = raw.get("model") if isinstance(raw.get("model"), str) else None
    usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
    choices = raw.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return served_model, None, usage, False
    first = choices[0]
    finish_reason = first.get("finish_reason") if isinstance(first.get("finish_reason"), str) else None
    message = first.get("message")
    content: Any = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        has_content = bool(content.strip())
    elif isinstance(content, list):
        has_content = any(
            isinstance(part, dict)
            and isinstance(part.get("text"), str)
            and bool(part["text"].strip())
            for part in content
        )
    else:
        has_content = False
    return served_model, finish_reason, usage, has_content


def classify_response(
    *,
    http_status: Optional[int],
    raw: Any,
    error_type: Optional[str],
    requested_model: Optional[str] = None,
) -> Tuple[str, str]:
    """Return (evidence_status, reason); never infer mathematical correctness."""

    if error_type == "request_timeout":
        return "invalid_screening_evidence", "request_timeout"
    if error_type:
        return "invalid_screening_evidence", error_type
    if http_status is None or not 200 <= http_status < 300:
        return "invalid_screening_evidence", f"http_status_{http_status}"
    served_model, finish_reason, _, has_content = response_details(raw)
    if finish_reason != "stop":
        return "invalid_screening_evidence", f"non_stop_finish:{finish_reason or 'missing'}"
    if not has_content:
        return "invalid_screening_evidence", "empty_response"
    if not served_model:
        return "invalid_screening_evidence", "missing_served_model"
    if (
        requested_model is not None
        and canonical_model_id(served_model) != canonical_model_id(requested_model)
    ):
        return "invalid_screening_evidence", "served_model_mismatch"
    return "scoreable_pending_gold", ""


def _artifact_material(result: HTTPResult) -> Dict[str, Any]:
    if result.json_body is not None:
        return {"kind": "json", "value": result.json_body}
    return {"kind": "text", "value": result.text_body}


def build_attempt_artifact(
    *,
    item: Mapping[str, Any],
    repetition: int,
    config: ScreenConfig,
    client: Any,
) -> Dict[str, Any]:
    attempt_id = uuid.uuid4().hex
    started_at = utc_now()
    messages = render_messages(item)
    payload = request_payload(config, messages)
    prompt_sha256 = canonical_sha256(messages)
    config_sha256 = canonical_sha256(config.fixed_dict())
    request_sha256 = canonical_sha256(payload)
    http_status: Optional[int] = None
    response_material: Dict[str, Any]
    error_type: Optional[str] = None

    try:
        result = client.create(payload)
        if not isinstance(result, HTTPResult):
            raise TypeError("client.create must return HTTPResult")
        http_status = result.status_code
        response_material = _artifact_material(result)
    except requests.Timeout as exc:
        error_type = "request_timeout"
        response_material = {"kind": "error", "type": error_type, "message": str(exc)}
    except requests.RequestException as exc:
        error_type = "request_error"
        response_material = {"kind": "error", "type": error_type, "message": str(exc)}
    except Exception as exc:  # injected clients and protocol errors are also non-mathematical
        error_type = "client_error"
        response_material = {
            "kind": "error",
            "type": error_type,
            "exception_class": type(exc).__name__,
            "message": str(exc),
        }

    raw = response_material.get("value") if response_material.get("kind") == "json" else None
    served_model, finish_reason, usage, _ = response_details(raw)
    evidence_status, invalid_reason = classify_response(
        http_status=http_status,
        raw=raw,
        error_type=error_type,
        requested_model=config.model,
    )
    return {
        "schema_version": ARTIFACT_VERSION,
        "screen_mode": SCREEN_MODE,
        "attempt_id": attempt_id,
        "item_id": item["id"],
        "repetition": repetition,
        "started_at": started_at,
        "completed_at": utc_now(),
        "prompt_renderer_version": PROMPT_RENDERER_VERSION,
        "blind_problem_sha256": hashlib.sha256(str(item["problem"]).encode("utf-8")).hexdigest(),
        "prompt_sha256": prompt_sha256,
        "config_sha256": config_sha256,
        "request_sha256": request_sha256,
        "request": payload,
        "http_status": http_status,
        "response_sha256": canonical_sha256(response_material),
        "response": response_material,
        "served_model": served_model,
        "finish_reason": finish_reason,
        "token_usage": usage,
        "screening_evidence_status": evidence_status,
        "invalid_reason": invalid_reason or None,
        "mathematical_outcome": "not_assessed",
    }


def render_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def _exclusive_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def _manifest_hash(manifest: Mapping[str, Any]) -> str:
    return canonical_sha256({key: value for key, value in manifest.items() if key != "manifest_sha256"})


def _attempt_entry(artifact: Mapping[str, Any], relative_path: str, artifact_sha256: str) -> Dict[str, Any]:
    return {
        key: artifact[key]
        for key in (
            "attempt_id",
            "screen_mode",
            "item_id",
            "repetition",
            "started_at",
            "completed_at",
            "blind_problem_sha256",
            "prompt_sha256",
            "config_sha256",
            "request_sha256",
            "response_sha256",
            "served_model",
            "finish_reason",
            "token_usage",
            "screening_evidence_status",
            "invalid_reason",
            "mathematical_outcome",
        )
    } | {"response_artifact": relative_path, "response_artifact_sha256": artifact_sha256}


def _append_chain(manifest: Dict[str, Any], entry: Dict[str, Any]) -> None:
    previous = manifest["chain_head_sha256"]
    entry["previous_attempt_sha256"] = previous
    entry["attempt_sha256"] = canonical_sha256(
        {key: value for key, value in entry.items() if key != "attempt_sha256"}
    )
    manifest["attempts"].append(entry)
    manifest["chain_head_sha256"] = entry["attempt_sha256"]
    manifest["updated_at"] = utc_now()
    manifest["manifest_sha256"] = _manifest_hash(manifest)


def new_manifest(
    *, blind_path: Path, rows: Sequence[Mapping[str, Any]], selected: Sequence[Mapping[str, Any]], config: ScreenConfig
) -> Dict[str, Any]:
    created = utc_now()
    manifest: Dict[str, Any] = {
        "schema_version": MANIFEST_VERSION,
        "screen_mode": SCREEN_MODE,
        "run_id": uuid.uuid4().hex,
        "created_at": created,
        "updated_at": created,
        "blind_input": {
            "filename": blind_path.name,
            "sha256": sha256_file(blind_path),
            "question_count": len(rows),
        },
        "selection": {
            "ids": [row["id"] for row in selected],
            "sha256": canonical_sha256([row["id"] for row in selected]),
            "count": len(selected),
        },
        "prompt_contract": {
            "renderer_version": PROMPT_RENDERER_VERSION,
            "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        },
        "protocol_contract": {
            "version": HOSTED_PROTOCOL_VERSION,
            "official_documentation": HOSTED_API_DOC_URL,
            "adaptive_max_tokens_value": 0,
            "thinking_control": "thinking_mode",
        },
        "config": config.public_dict(),
        "config_sha256": canonical_sha256(config.fixed_dict()),
        "attempts": [],
        "chain_head_sha256": ZERO_HASH,
        "manifest_sha256": "",
    }
    manifest["manifest_sha256"] = _manifest_hash(manifest)
    return manifest


def _safe_artifact_path(output_dir: Path, relative: str) -> Path:
    candidate = (output_dir / relative).resolve()
    try:
        candidate.relative_to(output_dir.resolve())
    except ValueError as exc:
        raise ValueError("response artifact escapes output directory") from exc
    return candidate


def validate_artifact(artifact: Mapping[str, Any], config: Mapping[str, Any]) -> None:
    config_sha256 = canonical_sha256(fixed_config_dict(config))
    if artifact.get("schema_version") != ARTIFACT_VERSION:
        raise ValueError("response artifact schema mismatch")
    if artifact.get("screen_mode") != SCREEN_MODE:
        raise ValueError("response artifact screen mode mismatch")
    if artifact.get("config_sha256") != config_sha256:
        raise ValueError("response artifact belongs to a different configuration")
    for field in (
        "attempt_id",
        "item_id",
        "blind_problem_sha256",
        "prompt_sha256",
        "request_sha256",
        "response_sha256",
    ):
        if not isinstance(artifact.get(field), str) or not artifact[field]:
            raise ValueError(f"response artifact has invalid {field}")
    if not re.fullmatch(r"[0-9a-f]{32}", artifact["attempt_id"]):
        raise ValueError("response artifact attempt id is not a UUID hex value")
    if not re.fullmatch(r"[0-9a-f]{64}", artifact["blind_problem_sha256"]):
        raise ValueError("response artifact problem hash is invalid")
    if artifact["request_sha256"] != canonical_sha256(artifact.get("request")):
        raise ValueError("response artifact request hash mismatch")
    if artifact["response_sha256"] != canonical_sha256(artifact.get("response")):
        raise ValueError("response artifact response hash mismatch")
    request = artifact.get("request")
    if not isinstance(request, dict) or set(request) != {
        "model",
        "messages",
        "temperature",
        "top_p",
        "max_tokens",
        "stream",
        "thinking_mode",
    }:
        raise ValueError("response artifact request contract mismatch")
    if request["model"] != config["model"]:
        raise ValueError("response artifact requested model mismatch")
    if request["temperature"] != config["temperature"]:
        raise ValueError("response artifact temperature mismatch")
    if request["top_p"] != config["top_p"]:
        raise ValueError("response artifact top_p mismatch")
    if request["max_tokens"] != config["max_tokens"]:
        raise ValueError("response artifact max_tokens mismatch")
    if (
        request["thinking_mode"] != config["thinking_mode"]
        or request["stream"] is not False
    ):
        raise ValueError("response artifact thinking/stream contract mismatch")
    if artifact["prompt_sha256"] != canonical_sha256(request["messages"]):
        raise ValueError("response artifact prompt hash mismatch")
    if artifact.get("mathematical_outcome") != "not_assessed":
        raise ValueError("screening harness must not assign a mathematical outcome")
    raw = (
        (artifact.get("response") or {}).get("value")
        if (artifact.get("response") or {}).get("kind") == "json"
        else None
    )
    served_model, finish_reason, usage, _ = response_details(raw)
    if artifact.get("served_model") != served_model:
        raise ValueError("response artifact served model mismatch")
    if artifact.get("finish_reason") != finish_reason:
        raise ValueError("response artifact finish reason mismatch")
    if artifact.get("token_usage") != usage:
        raise ValueError("response artifact token usage mismatch")
    expected_status, expected_reason = classify_response(
        http_status=artifact.get("http_status"),
        raw=raw,
        error_type=(artifact.get("response") or {}).get("type")
        if (artifact.get("response") or {}).get("kind") == "error"
        else None,
        requested_model=str(config["model"]),
    )
    if artifact.get("screening_evidence_status") != expected_status:
        raise ValueError("response artifact evidence classification mismatch")
    if artifact.get("invalid_reason") != (expected_reason or None):
        raise ValueError("response artifact invalid reason mismatch")


def validate_manifest(manifest: Mapping[str, Any], output_dir: Path) -> None:
    if manifest.get("schema_version") != MANIFEST_VERSION:
        raise ValueError("run manifest schema mismatch")
    if manifest.get("screen_mode") != SCREEN_MODE:
        raise ValueError("run manifest screen mode mismatch")
    if manifest.get("manifest_sha256") != _manifest_hash(manifest):
        raise ValueError("run manifest hash mismatch")
    config_sha256 = manifest.get("config_sha256")
    config = manifest.get("config")
    if not isinstance(config, dict) or config_sha256 != canonical_sha256(fixed_config_dict(config)):
        raise ValueError("run manifest config hash mismatch")
    try:
        ScreenConfig(**config).validate()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"run manifest configuration is invalid: {exc}") from exc
    selection = manifest.get("selection")
    if not isinstance(selection, dict) or not isinstance(selection.get("ids"), list):
        raise ValueError("run manifest selection is invalid")
    selected_ids = selection["ids"]
    if (
        not selected_ids
        or not all(isinstance(item_id, str) and item_id for item_id in selected_ids)
        or len(selected_ids) != len(set(selected_ids))
    ):
        raise ValueError("run manifest selected ids must be non-empty and unique")
    if selection.get("count") != len(selected_ids) or selection.get("sha256") != canonical_sha256(selected_ids):
        raise ValueError("run manifest selection hash/count mismatch")
    prompt_contract = manifest.get("prompt_contract")
    if prompt_contract != {
        "renderer_version": PROMPT_RENDERER_VERSION,
        "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
    }:
        raise ValueError("run manifest prompt contract mismatch")
    if manifest.get("protocol_contract") != {
        "version": HOSTED_PROTOCOL_VERSION,
        "official_documentation": HOSTED_API_DOC_URL,
        "adaptive_max_tokens_value": 0,
        "thinking_control": "thinking_mode",
    }:
        raise ValueError("run manifest hosted protocol contract mismatch")
    attempts = manifest.get("attempts")
    if not isinstance(attempts, list):
        raise ValueError("run manifest attempts must be an array")
    previous = ZERO_HASH
    seen: set[str] = set()
    referenced: set[str] = set()
    for entry in attempts:
        if not isinstance(entry, dict):
            raise ValueError("run manifest attempt is not an object")
        attempt_id = entry.get("attempt_id")
        if attempt_id in seen:
            raise ValueError(f"duplicate attempt id in manifest: {attempt_id}")
        seen.add(attempt_id)
        if entry.get("item_id") not in selected_ids:
            raise ValueError(f"attempt belongs to an unselected id: {entry.get('item_id')}")
        repetition = entry.get("repetition")
        if not isinstance(repetition, int) or isinstance(repetition, bool) or not 1 <= repetition <= config["attempts_per_id"]:
            raise ValueError("attempt repetition is outside the fixed run contract")
        if entry.get("previous_attempt_sha256") != previous:
            raise ValueError("run manifest attempt chain is broken")
        expected = canonical_sha256(
            {key: value for key, value in entry.items() if key != "attempt_sha256"}
        )
        if entry.get("attempt_sha256") != expected:
            raise ValueError("run manifest attempt hash mismatch")
        previous = expected
        relative = entry.get("response_artifact")
        if not isinstance(relative, str) or relative in referenced:
            raise ValueError("invalid or repeated response artifact path")
        referenced.add(relative)
        artifact_path = _safe_artifact_path(output_dir, relative)
        if not artifact_path.is_file():
            raise ValueError(f"missing response artifact: {relative}")
        if sha256_file(artifact_path) != entry.get("response_artifact_sha256"):
            raise ValueError(f"response artifact file hash mismatch: {relative}")
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        validate_artifact(artifact, config)
        projected = _attempt_entry(artifact, relative, sha256_file(artifact_path))
        for key, value in projected.items():
            if entry.get(key) != value:
                raise ValueError(f"manifest/artifact mismatch for {relative}: {key}")
    if manifest.get("chain_head_sha256") != previous:
        raise ValueError("run manifest chain head mismatch")


def validate_attempt_bindings(
    manifest: Mapping[str, Any], selected: Sequence[Mapping[str, Any]], output_dir: Path
) -> None:
    """Bind every recorded attempt to the exact selected blind question and prompt."""

    by_id = {str(row["id"]): row for row in selected}
    for entry in manifest["attempts"]:
        row = by_id.get(entry["item_id"])
        if row is None:
            raise ValueError(f"attempt is not bound to a selected blind id: {entry['item_id']}")
        problem_hash = hashlib.sha256(str(row["problem"]).encode("utf-8")).hexdigest()
        prompt_hash = canonical_sha256(render_messages(row))
        if entry["blind_problem_sha256"] != problem_hash:
            raise ValueError(f"attempt problem hash mismatch for {entry['item_id']}")
        if entry["prompt_sha256"] != prompt_hash:
            raise ValueError(f"attempt prompt hash mismatch for {entry['item_id']}")
        artifact_path = _safe_artifact_path(output_dir, entry["response_artifact"])
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        if artifact["blind_problem_sha256"] != problem_hash or artifact["prompt_sha256"] != prompt_hash:
            raise ValueError(f"response artifact is bound to another problem: {entry['item_id']}")


def _atomic_update_manifest(
    output_dir: Path, manifest: Dict[str, Any], expected_previous_hash: Optional[str]
) -> None:
    path = output_dir / MANIFEST_NAME
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing.get("manifest_sha256") != expected_previous_hash:
            raise RuntimeError("run manifest changed concurrently; response artifact was preserved for recovery")
    elif expected_previous_hash is not None:
        raise RuntimeError("run manifest disappeared during update")
    fd, temporary_name = tempfile.mkstemp(prefix=".run-manifest-", suffix=".json", dir=output_dir)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(render_json(manifest))
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _adopt_orphan_artifacts(manifest: Dict[str, Any], output_dir: Path) -> int:
    attempts_dir = output_dir / "attempts"
    if not attempts_dir.exists():
        return 0
    referenced = {entry["response_artifact"] for entry in manifest["attempts"]}
    attempt_ids = {entry["attempt_id"] for entry in manifest["attempts"]}
    orphans = [
        path
        for path in sorted(attempts_dir.glob("*.response.json"))
        if path.relative_to(output_dir).as_posix() not in referenced
    ]
    for path in orphans:
        artifact = json.loads(path.read_text(encoding="utf-8"))
        validate_artifact(artifact, manifest["config"])
        if artifact["item_id"] not in manifest["selection"]["ids"]:
            raise ValueError(f"orphan response has an unselected id: {artifact['item_id']}")
        if artifact["attempt_id"] in attempt_ids:
            raise ValueError(f"orphan response repeats attempt id: {artifact['attempt_id']}")
        attempt_ids.add(artifact["attempt_id"])
        relative = path.relative_to(output_dir).as_posix()
        _append_chain(manifest, _attempt_entry(artifact, relative, sha256_file(path)))
    return len(orphans)


def assert_resume_contract(
    manifest: Mapping[str, Any], *, blind_path: Path, selected: Sequence[Mapping[str, Any]], config: ScreenConfig
) -> None:
    if manifest["blind_input"]["sha256"] != sha256_file(blind_path):
        raise ValueError("blind input changed; start a new output directory")
    selected_ids = [row["id"] for row in selected]
    if manifest["selection"]["sha256"] != canonical_sha256(selected_ids):
        raise ValueError("selected ids or order changed; start a new output directory")
    if manifest["config_sha256"] != canonical_sha256(config.fixed_dict()):
        raise ValueError("fixed model/generation configuration changed; start a new output directory")


def run_screening(
    *,
    blind_path: Path,
    output_dir: Path,
    config: ScreenConfig,
    client: Any,
    requested_ids: Sequence[str] = (),
    limit: Optional[int] = None,
) -> ScreenRunResult:
    ensure_outside_repository(output_dir)
    config.validate()
    rows = read_blind_jsonl(blind_path)
    selected = select_rows(rows, requested_ids, limit)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / MANIFEST_NAME

    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        validate_manifest(manifest, output_dir)
        assert_resume_contract(manifest, blind_path=blind_path, selected=selected, config=config)
        validate_attempt_bindings(manifest, selected, output_dir)
        previous_hash = manifest["manifest_sha256"]
        adopted = _adopt_orphan_artifacts(manifest, output_dir)
        if adopted:
            validate_manifest(manifest, output_dir)
            validate_attempt_bindings(manifest, selected, output_dir)
            _atomic_update_manifest(output_dir, manifest, previous_hash)
    else:
        if any(output_dir.iterdir()):
            raise FileExistsError("non-empty output directory has no run manifest")
        manifest = new_manifest(blind_path=blind_path, rows=rows, selected=selected, config=config)
        _exclusive_write(manifest_path, render_json(manifest))

    # Invalid infrastructure attempts do not fill a repetition slot.  A later
    # resume can obtain valid evidence without deleting or overwriting them.
    completed = {
        (entry["item_id"], entry["repetition"])
        for entry in manifest["attempts"]
        if entry["screening_evidence_status"] == "scoreable_pending_gold"
    }
    created = 0
    for item in selected:
        for repetition in range(1, config.attempts_per_id + 1):
            if (item["id"], repetition) in completed:
                continue
            artifact = build_attempt_artifact(
                item=item, repetition=repetition, config=config, client=client
            )
            relative = f"attempts/{artifact['attempt_id']}.response.json"
            artifact_path = output_dir / relative
            _exclusive_write(artifact_path, render_json(artifact))
            previous_hash = manifest["manifest_sha256"]
            _append_chain(manifest, _attempt_entry(artifact, relative, sha256_file(artifact_path)))
            _atomic_update_manifest(output_dir, manifest, previous_hash)
            created += 1

    validate_manifest(manifest, output_dir)
    validate_attempt_bindings(manifest, selected, output_dir)
    return ScreenRunResult(manifest=manifest, created_attempts=created)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind", type=Path, required=True, help="blind questions.jsonl only")
    parser.add_argument("--output-dir", type=Path, required=True, help="private path outside repository")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("INTERNLM_BASE_URL") or os.environ.get("INTERN_API_BASE"),
        help="OpenAI-compatible base URL; may end in /chat/completions",
    )
    parser.add_argument("--model", required=True, help="fixed served model snapshot/name")
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-p", type=float, default=0.9)
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=0,
        help="0 asks the hosted Intern API to adapt to its maximum supported output length",
    )
    parser.add_argument("--timeout-seconds", type=float, default=600.0)
    parser.add_argument("--attempts-per-id", type=int, default=1)
    thinking = parser.add_mutually_exclusive_group()
    thinking.add_argument(
        "--enable-thinking", "--thinking-mode", dest="thinking_mode", action="store_true"
    )
    thinking.add_argument(
        "--disable-thinking", "--no-thinking-mode", dest="thinking_mode", action="store_false"
    )
    parser.set_defaults(thinking_mode=True)
    parser.add_argument(
        "--id",
        action="append",
        default=[],
        help="blind ID to run; repeat or pass comma-separated values",
    )
    parser.add_argument("--limit", type=int, help="take the first N after ID filtering")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.base_url:
        raise SystemExit("--base-url or INTERNLM_BASE_URL/INTERN_API_BASE is required")
    try:
        api_key, credential_env = resolve_api_key(os.environ)
        requested = parse_requested_ids(args.id)
        config = ScreenConfig(
            endpoint=normalize_endpoint(args.base_url),
            model=args.model,
            temperature=args.temperature,
            top_p=args.top_p,
            max_tokens=args.max_tokens,
            thinking_mode=args.thinking_mode,
            timeout_seconds=args.timeout_seconds,
            attempts_per_id=args.attempts_per_id,
            credential_env=credential_env,
        )
        client = RequestsOpenAIClient(config.endpoint, api_key, config.timeout_seconds)
        result = run_screening(
            blind_path=args.blind,
            output_dir=args.output_dir,
            config=config,
            client=client,
            requested_ids=requested,
            limit=args.limit,
        )
    except (ValueError, FileExistsError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from exc
    manifest = result.manifest
    valid = sum(
        entry["screening_evidence_status"] == "scoreable_pending_gold"
        for entry in manifest["attempts"]
    )
    invalid = len(manifest["attempts"]) - valid
    print(
        f"run {manifest['run_id']}: {len(manifest['selection']['ids'])} selected, "
        f"{result.created_attempts} new attempts, {valid} scoreable, {invalid} invalid"
    )
    print(f"manifest: {args.output_dir / MANIFEST_NAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
