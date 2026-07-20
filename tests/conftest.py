"""pytest 共享 fixtures。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture
def sample_item() -> dict[str, Any]:
    """标准测试题目记录。"""
    return {
        "idx": 0,
        "id": "test:001",
        "problem": "求矩阵 $\\begin{pmatrix} 2 & 1 \\\\ 0 & 3 \\end{pmatrix}$ 的特征值。",
        "answer": "2, 3",
        "subject": "linear_algebra",
        "subfield": "eigen_diagonalization",
        "difficulty": "medium",
        "tags": ["matrix", "eigenvalue"],
        "source": {"name": "test", "url": "", "license": "", "collected_at": "2026-07-18"},
        "verification_status": "verified",
    }


@pytest.fixture
def sample_output_correct() -> dict[str, Any]:
    """正确输出（含 trace）。"""
    return {
        "status": "ok",
        "final_response": "FINAL_ANSWER: 2, 3",
        "trace": [
            {
                "step": "extract_agent",
                "content": {
                    "problem_type": ["eigenvalue"],
                    "possible_methods": ["characteristic_polynomial"],
                    "target": "eigenvalues",
                },
            },
            {
                "step": "meta_route",
                "content": {
                    "subject": "linear_algebra",
                    "subfield": "eigen_diagonalization",
                    "rule_priority": ["eigen_diagonalization", "linear_algebra_symbolic"],
                    "candidate_count": 1,
                    "verifier_enabled": True,
                },
            },
            {
                "step": "rule_solver",
                "content": {
                    "rule": "eigen_diagonalization",
                    "answer": "2, 3",
                    "engine": "sympy",
                },
            },
            {
                "step": "select_final_response",
                "content": {
                    "answer": "2, 3",
                    "confidence_score": 0.95,
                    "consensus_score": 1.0,
                    "verifier_score": 1.0,
                },
            },
            {
                "step": "finalize",
                "content": {
                    "final_response": "FINAL_ANSWER: 2, 3",
                    "state_summary": {"attempt_count": 1, "error_count": 0},
                },
            },
        ],
    }


@pytest.fixture
def sample_output_wrong_route() -> dict[str, Any]:
    """路由错误输出（subject 不匹配）。"""
    return {
        "status": "ok",
        "final_response": "FINAL_ANSWER: 6",
        "trace": [
            {
                "step": "extract_agent",
                "content": {
                    "problem_type": ["eigenvalue"],
                    "possible_methods": [],
                },
            },
            {
                "step": "meta_route",
                "content": {
                    "subject": "calculus",
                    "subfield": "derivatives_extrema",
                    "rule_priority": ["elementary_calculus"],
                },
            },
            {
                "step": "policy_call_0_0",
                "content": {"answer": "6", "confidence_score": 0.6},
            },
            {
                "step": "select_final_response",
                "content": {
                    "answer": "6",
                    "confidence_score": 0.6,
                    "consensus_score": 0.5,
                    "verifier_score": "",
                },
            },
            {
                "step": "finalize",
                "content": {"final_response": "FINAL_ANSWER: 6"},
            },
        ],
    }


@pytest.fixture
def sample_output_runtime_error() -> dict[str, Any]:
    """运行时错误输出。"""
    return {
        "status": "error",
        "error": {
            "type": "ValueError",
            "message": "matrix is not square",
        },
        "final_response": "",
        "trace": [],
    }


@pytest.fixture
def sample_output_rule_error() -> dict[str, Any]:
    """规则计算错误输出。"""
    return {
        "status": "ok",
        "final_response": "FINAL_ANSWER: 5",
        "trace": [
            {
                "step": "extract_agent",
                "content": {"problem_type": ["eigenvalue"]},
            },
            {
                "step": "meta_route",
                "content": {
                    "subject": "linear_algebra",
                    "subfield": "eigen_diagonalization",
                    "rule_priority": ["eigen_diagonalization"],
                },
            },
            {
                "step": "rule_solver",
                "content": {
                    "rule": "eigen_diagonalization",
                    "answer": "5",
                    "engine": "sympy",
                },
            },
            {
                "step": "select_final_response",
                "content": {"answer": "5", "confidence_score": 0.9},
            },
            {
                "step": "finalize",
                "content": {"final_response": "FINAL_ANSWER: 5"},
            },
        ],
    }


@pytest.fixture
def sample_output_parse_error() -> dict[str, Any]:
    """解析失败输出。"""
    return {
        "status": "ok",
        "final_response": "FINAL_ANSWER: 42",
        "trace": [
            {
                "step": "extract_agent",
                "content": {
                    "problem_type": ["unknown"],
                    "possible_methods": [],
                },
            },
            {
                "step": "meta_route",
                "content": {
                    "subject": "linear_algebra",
                    "subfield": "eigen_diagonalization",
                    "rule_priority": ["eigen_diagonalization"],
                },
            },
            {
                "step": "policy_call_0_0",
                "content": {"answer": "42", "confidence_score": 0.3},
            },
            {
                "step": "select_final_response",
                "content": {"answer": "42", "confidence_score": 0.3},
            },
            {
                "step": "finalize",
                "content": {"final_response": "FINAL_ANSWER: 42"},
            },
        ],
    }


@pytest.fixture
def sample_error_case() -> dict[str, Any]:
    """ErrorCase 的 dict 表示。"""
    return {
        "problem_id": "test:001",
        "expected": "2, 3",
        "prediction": "6",
        "subject": "linear_algebra",
        "subfield": "eigen_diagonalization",
        "route_subject": "calculus",
        "route_subfield": "derivatives_extrema",
        "rule_name": "",
        "failure_stage": "route",
        "failure_type": "route_error",
        "failure_reason": "大类路由错误: 期望 linear_algebra，实际路由到 calculus",
        "evidence": {
            "trace_steps": ["meta_route"],
            "route_subject": "calculus",
            "expected_subject": "linear_algebra",
        },
        "confidence": 0.86,
    }


@pytest.fixture
def sample_correct_case() -> dict[str, Any]:
    """CorrectCase 的 dict 表示。"""
    return {
        "problem_id": "test:002",
        "problem": "求行列式的值",
        "subject": "linear_algebra",
        "subfield": "determinant_matrix_ops",
        "route_subject": "linear_algebra",
        "route_subfield": "determinant_matrix_ops",
        "answer": "6",
        "rule_name": "linear_algebra_symbolic",
        "content_hash": "abc123def456abcd",
    }


@pytest.fixture
def tmp_jsonl(tmp_path: Path) -> Path:
    """创建临时 JSONL 文件。"""
    path = tmp_path / "test.jsonl"
    records = [
        {
            "id": "src:1",
            "problem": "求矩阵的特征值",
            "answer": "2, 3",
            "subject": "linear_algebra",
            "source": {"name": "test"},
        },
        {
            "id": "src:2",
            "problem": "求矩阵的特征值",
            "answer": "2, 3",
            "subject": "linear_algebra",
            "source": {"name": "test"},
        },
        {
            "id": "src:3",
            "problem": "求导数 f'(x) = 2x",
            "answer": "2x",
            "subject": "calculus",
            "source": {"name": "test"},
        },
    ]
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


@pytest.fixture
def tmp_output_dir(tmp_path: Path, sample_output_correct: dict[str, Any]) -> Path:
    """创建临时输出目录，含一个正确输出文件。"""
    output_dir = tmp_path / "outputs"
    output_dir.mkdir()
    with (output_dir / "0.json").open("w", encoding="utf-8") as f:
        json.dump(sample_output_correct, f)
    return output_dir
