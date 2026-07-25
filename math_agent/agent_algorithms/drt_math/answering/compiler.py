from __future__ import annotations

from math_agent.answering import compiler as answer_compiler

compile = answer_compiler.compile
compile_answer = answer_compiler.compile_answer
compile_from_verified_claims = answer_compiler.compile_from_verified_claims

__all__ = ["compile", "compile_answer", "compile_from_verified_claims"]

