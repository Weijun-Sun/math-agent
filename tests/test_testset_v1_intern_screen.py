from __future__ import annotations

import json
from pathlib import Path

import pytest
import requests

from scripts.testset_v1 import screen_intern_blind as screen


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def create(self, payload):
        self.requests.append(payload)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def _success(*, model="intern-s1-fixed", content="The answer is 42.", finish="stop"):
    return screen.HTTPResult(
        status_code=200,
        json_body={
            "id": "chatcmpl-fixture",
            "model": model,
            "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 21, "completion_tokens": 8, "total_tokens": 29},
        },
    )


def _write_blind(path: Path, rows=None) -> Path:
    rows = rows or [
        {"id": "T1-AAAA", "problem": "Compute 6 times 7."},
        {"id": "T1-BBBB", "problem": "Prove the stated extremal bound."},
        {"id": "T1-CCCC", "problem": "Determine the unique solution."},
    ]
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return path


def _config(**changes):
    values = {
        "endpoint": "https://intern.example/v1/chat/completions",
        "model": "intern-s1-fixed",
        "temperature": 0.0,
        "top_p": 0.9,
        "max_tokens": 4096,
        "thinking_mode": True,
        "timeout_seconds": 30.0,
        "attempts_per_id": 1,
        "credential_env": "INTERNLM_API_KEY",
    }
    values.update(changes)
    return screen.ScreenConfig(**values)


def _run(tmp_path: Path, client, **kwargs):
    blind = kwargs.pop("blind_path", _write_blind(tmp_path / "questions.jsonl"))
    output = kwargs.pop("output_dir", tmp_path / "private-screen")
    result = screen.run_screening(
        blind_path=blind,
        output_dir=output,
        config=kwargs.pop("config", _config()),
        client=client,
        **kwargs,
    )
    return blind, output, result


def test_blind_reader_rejects_gold_or_routing_fields(tmp_path):
    path = _write_blind(
        tmp_path / "not-blind.jsonl",
        [{"id": "T1-X", "problem": "P", "answer": "secret", "module": "algebra"}],
    )
    with pytest.raises(ValueError, match="forbidden fields"):
        screen.read_blind_jsonl(path)


def test_selection_honours_requested_id_order_then_limit(tmp_path):
    rows = screen.read_blind_jsonl(_write_blind(tmp_path / "questions.jsonl"))
    selected = screen.select_rows(rows, ["T1-CCCC", "T1-AAAA"], 1)
    assert [row["id"] for row in selected] == ["T1-CCCC"]
    with pytest.raises(ValueError, match="not found"):
        screen.select_rows(rows, ["T1-MISSING"], None)
    assert screen.parse_requested_ids(["T1-BBBB,T1-AAAA"]) == ["T1-BBBB", "T1-AAAA"]


def test_output_inside_repository_is_rejected(tmp_path):
    blind = _write_blind(tmp_path / "questions.jsonl")
    with pytest.raises(ValueError, match="outside"):
        screen.run_screening(
            blind_path=blind,
            output_dir=screen.ROOT / "tmp" / "forbidden-screen",
            config=_config(),
            client=FakeClient([_success()]),
            limit=1,
        )


def test_success_writes_hashed_response_and_manifest_without_secret(tmp_path):
    secret = "intern-secret-must-never-be-written"
    client = FakeClient([_success()])
    _, output, result = _run(tmp_path, client, requested_ids=["T1-BBBB"])

    assert result.manifest["selection"]["ids"] == ["T1-BBBB"]
    assert result.manifest["protocol_contract"] == {
        "version": screen.HOSTED_PROTOCOL_VERSION,
        "official_documentation": screen.HOSTED_API_DOC_URL,
        "adaptive_max_tokens_value": 0,
        "thinking_control": "thinking_mode",
    }
    assert result.created_attempts == 1
    entry = result.manifest["attempts"][0]
    assert entry["served_model"] == "intern-s1-fixed"
    assert entry["finish_reason"] == "stop"
    assert entry["token_usage"]["total_tokens"] == 29
    assert entry["screening_evidence_status"] == "scoreable_pending_gold"
    assert entry["mathematical_outcome"] == "not_assessed"
    assert len(entry["prompt_sha256"]) == 64
    assert len(entry["config_sha256"]) == 64
    assert len(entry["request_sha256"]) == 64
    assert len(entry["response_sha256"]) == 64
    artifact_path = output / entry["response_artifact"]
    assert screen.sha256_file(artifact_path) == entry["response_artifact_sha256"]
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert artifact["request"]["thinking_mode"] is True
    assert artifact["request"]["top_p"] == 0.9
    assert "enable_thinking" not in artifact["request"]
    assert "spaces_between_special_tokens" not in artifact["request"]
    assert artifact["request"]["model"] == "intern-s1-fixed"
    assert secret not in (output / screen.MANIFEST_NAME).read_text(encoding="utf-8")
    assert secret not in artifact_path.read_text(encoding="utf-8")
    screen.validate_manifest(
        json.loads((output / screen.MANIFEST_NAME).read_text(encoding="utf-8")), output
    )


def test_resume_skips_scoreable_attempt_and_preserves_artifact(tmp_path):
    first_client = FakeClient([_success()])
    blind, output, first = _run(tmp_path, first_client, limit=1)
    first_entry = first.manifest["attempts"][0]
    first_bytes = (output / first_entry["response_artifact"]).read_bytes()

    second_client = FakeClient([])
    resumed = screen.run_screening(
        blind_path=blind,
        output_dir=output,
        config=_config(),
        client=second_client,
        limit=1,
    )
    assert resumed.created_attempts == 0
    assert len(resumed.manifest["attempts"]) == 1
    assert second_client.requests == []
    assert (output / first_entry["response_artifact"]).read_bytes() == first_bytes


def test_length_and_timeout_are_invalid_infrastructure_not_math_failures_and_retry(tmp_path):
    first_client = FakeClient(
        [_success(content="partial", finish="length"), requests.Timeout("fixture timeout")]
    )
    blind, output, first = _run(tmp_path, first_client, limit=2)
    assert [entry["invalid_reason"] for entry in first.manifest["attempts"]] == [
        "non_stop_finish:length",
        "request_timeout",
    ]
    assert all(
        entry["screening_evidence_status"] == "invalid_screening_evidence"
        for entry in first.manifest["attempts"]
    )
    assert all(
        entry["mathematical_outcome"] == "not_assessed"
        for entry in first.manifest["attempts"]
    )
    original_paths = {entry["response_artifact"] for entry in first.manifest["attempts"]}

    retry_client = FakeClient([_success(), _success()])
    retried = screen.run_screening(
        blind_path=blind,
        output_dir=output,
        config=_config(),
        client=retry_client,
        limit=2,
    )
    assert retried.created_attempts == 2
    assert len(retried.manifest["attempts"]) == 4
    assert sum(
        entry["screening_evidence_status"] == "scoreable_pending_gold"
        for entry in retried.manifest["attempts"]
    ) == 2
    assert original_paths.issubset(
        {entry["response_artifact"] for entry in retried.manifest["attempts"]}
    )
    assert len(list((output / "attempts").glob("*.response.json"))) == 4


def test_served_model_drift_is_invalid_evidence_not_a_math_failure(tmp_path):
    _, _, result = _run(
        tmp_path,
        FakeClient([_success(model="Intern-S1-Pro")]),
        config=_config(model="intern-s1"),
        limit=1,
    )
    entry = result.manifest["attempts"][0]
    assert entry["served_model"] == "Intern-S1-Pro"
    assert entry["screening_evidence_status"] == "invalid_screening_evidence"
    assert entry["invalid_reason"] == "served_model_mismatch"
    assert entry["mathematical_outcome"] == "not_assessed"


def test_canonical_intern_echo_is_accepted_but_snapshot_suffix_is_significant(tmp_path):
    assert screen.canonical_model_id("Intern‐S1") == screen.canonical_model_id("intern-s1")
    assert screen.canonical_model_id("Intern-S1-Pro") != screen.canonical_model_id("intern-s1")
    _, _, result = _run(
        tmp_path,
        FakeClient([_success(model="Intern-S1")]),
        config=_config(model="intern-s1"),
        limit=1,
    )
    assert result.manifest["attempts"][0]["screening_evidence_status"] == "scoreable_pending_gold"


def test_resume_rejects_changed_fixed_config_and_tampered_artifact(tmp_path):
    blind, output, result = _run(tmp_path, FakeClient([_success()]), limit=1)
    with pytest.raises(ValueError, match="configuration changed"):
        screen.run_screening(
            blind_path=blind,
            output_dir=output,
            config=_config(max_tokens=8192),
            client=FakeClient([]),
            limit=1,
        )

    with pytest.raises(ValueError, match="configuration changed"):
        screen.run_screening(
            blind_path=blind,
            output_dir=output,
            config=_config(top_p=0.95),
            client=FakeClient([]),
            limit=1,
        )

    artifact_path = output / result.manifest["attempts"][0]["response_artifact"]
    artifact_path.write_text(artifact_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(ValueError, match="artifact file hash mismatch"):
        screen.run_screening(
            blind_path=blind,
            output_dir=output,
            config=_config(),
            client=FakeClient([]),
            limit=1,
        )


def test_orphan_response_is_adopted_on_resume_without_overwrite(tmp_path):
    blind = _write_blind(tmp_path / "questions.jsonl")
    output = tmp_path / "private-screen"
    config = _config()
    client = FakeClient([_success()])
    first = screen.run_screening(
        blind_path=blind,
        output_dir=output,
        config=config,
        client=client,
        limit=1,
    )
    manifest_path = output / screen.MANIFEST_NAME
    persisted = json.loads(manifest_path.read_text(encoding="utf-8"))
    persisted["attempts"] = []
    persisted["chain_head_sha256"] = screen.ZERO_HASH
    persisted["updated_at"] = screen.utc_now()
    persisted["manifest_sha256"] = screen._manifest_hash(persisted)
    manifest_path.write_text(screen.render_json(persisted), encoding="utf-8")
    original_artifact = output / first.manifest["attempts"][0]["response_artifact"]
    original_bytes = original_artifact.read_bytes()

    resumed = screen.run_screening(
        blind_path=blind,
        output_dir=output,
        config=config,
        client=FakeClient([]),
        limit=1,
    )
    assert resumed.created_attempts == 0
    assert len(resumed.manifest["attempts"]) == 1
    assert original_artifact.read_bytes() == original_bytes


def test_key_aliases_are_supported_and_conflicting_values_fail():
    assert screen.resolve_api_key({"INTERNLM_API_KEY": "a"}) == ("a", "INTERNLM_API_KEY")
    assert screen.resolve_api_key({"INTERN_API_KEY": "b"}) == ("b", "INTERN_API_KEY")
    assert screen.resolve_api_key({"INTERNLM_API_KEY": "same", "INTERN_API_KEY": "same"})[0] == "same"
    with pytest.raises(ValueError, match="differ"):
        screen.resolve_api_key({"INTERNLM_API_KEY": "a", "INTERN_API_KEY": "b"})
    with pytest.raises(ValueError, match="missing"):
        screen.resolve_api_key({})


def test_official_hosted_controls_and_adaptive_maximum_are_validated():
    adaptive = _config(max_tokens=0, top_p=1.0, thinking_mode=True)
    adaptive.validate()
    payload = screen.request_payload(adaptive, [{"role": "user", "content": "P"}])
    assert payload == {
        "model": "intern-s1-fixed",
        "messages": [{"role": "user", "content": "P"}],
        "temperature": 0.0,
        "top_p": 1.0,
        "max_tokens": 0,
        "stream": False,
        "thinking_mode": True,
    }
    with pytest.raises(ValueError, match="top_p"):
        _config(top_p=0.0).validate()
    with pytest.raises(ValueError, match="max_tokens"):
        _config(max_tokens=-1).validate()


def test_requests_client_uses_openai_compatible_endpoint_without_live_call(monkeypatch):
    captured = {}

    class FakeResponse:
        status_code = 200
        text = '{"choices":[]}'

        @staticmethod
        def json():
            return {"choices": []}

    def fake_post(endpoint, *, headers, json, timeout):
        captured.update(
            endpoint=endpoint,
            headers=headers,
            payload=json,
            timeout=timeout,
        )
        return FakeResponse()

    monkeypatch.setattr(screen.requests, "post", fake_post)
    client = screen.RequestsOpenAIClient("https://intern.example/v1", "private-key", 12.5)
    payload = {"model": "intern-s1-fixed", "messages": []}
    result = client.create(payload)
    assert result.status_code == 200
    assert captured["endpoint"] == "https://intern.example/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer private-key"
    assert captured["payload"] == payload
    assert captured["timeout"] == 12.5
