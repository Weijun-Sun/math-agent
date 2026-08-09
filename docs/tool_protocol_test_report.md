# Local Tool Protocol Test Report

## Targeted verification

Command:

```text
python -m pytest -q tests/test_local_tool_protocol.py tests/test_tool_transaction_layer.py tests/test_request_contract.py tests/test_code_agent_protocol_recovery.py
```

Result: **32 passed**.

## Covered behavior

- Golden path: valid request, execution, raw result, Artifact and next-context
  propagation.
- Unknown and disallowed tools do not invoke an executor.
- Invalid argument types do not invoke an executor.
- Unsupported top-level `tool_choice` is rejected.
- Identical scoped requests execute once and reuse the Artifact.
- Executor exceptions become `is_error=true` results with math-state isolation.
- Output schema violations do not create an Artifact.
- Stale graph versions are rejected before execution.
- Main `execute.py` performs the local protocol precheck before dispatching a
  request and keeps the existing transaction materializer as the state owner.
- Existing OpenAI-Math transaction invariants remain green, including
  successful-result-loss and successful-without-artifact checks.

The adjacent existing tool/error-contract regression group also passed:

```text
python -m pytest -q tests/test_native_math_tools.py tests/test_openai_math_error_contract.py
```

Result: **28 passed**.

## Full suite

The full repository suite passed:

```text
python -m pytest -q
```

Result: **328 passed**.

Provider-specific malformed native tool-call tests remain covered by the
existing request-contract and response-recovery suites.
