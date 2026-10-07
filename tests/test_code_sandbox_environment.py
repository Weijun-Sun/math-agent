from __future__ import annotations

import sys
import json

from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import (
    CodeSandbox,
)


def test_sandbox_uses_host_interpreter_by_default() -> None:
    assert CodeSandbox().python_executable == sys.executable


def test_sandbox_scientific_stack_is_available() -> None:
    source = """
import networkx as nx
import numpy as np
import pandas as pd
from scipy.special import comb
from sympy import binomial
import mpmath as mp
import random
from statsmodels.api import OLS
import warnings

total = (
    int(np.array([1, 2, 3]).sum())
    + int(comb(6, 2, exact=True))
    + int(binomial(10, 3))
    + int(pd.Series([1, 2, 3]).sum())
    + nx.shortest_path_length(nx.path_graph(5), 0, 4)
)
random.seed(7)
warnings.filterwarnings("ignore")
model = OLS([1, 2, 3], [[1, 1], [1, 2], [1, 3]])
total += int(mp.mpf("1.5") * 2) + int(model.nobs) + random.randint(1, 1)
print(total)
"""

    result = CodeSandbox(timeout_seconds=30).run(source)

    assert result.accepted, result.rejection_reason
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "158"


def test_sandbox_accepts_an_explicit_python_executable() -> None:
    sandbox = CodeSandbox(python_executable=sys.executable)

    result = sandbox.run("print(2 + 3)")

    assert sandbox.python_executable == sys.executable
    assert result.returncode == 0
    assert result.stdout.strip() == "5"


def test_sandbox_uses_denylist_for_non_forbidden_modules() -> None:
    result = CodeSandbox(timeout_seconds=30).run(
        'import json\nprint(json.loads("{\\"value\\": 7}")["value"])'
    )

    assert result.accepted, result.rejection_reason
    assert result.returncode == 0
    assert result.stdout.strip() == "7"


def test_sandbox_still_denies_explicitly_forbidden_modules() -> None:
    valid, reason = CodeSandbox.validate("import os\nprint(os.getcwd())")

    assert not valid
    assert reason == "module_forbidden:os"
