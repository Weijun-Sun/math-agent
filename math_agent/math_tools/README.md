# Math Tools

The tool library is organized by the 18 competition subjects plus one shared
directory. A function belongs to the subject that most directly owns its
mathematical operation. Shared parsing, formatting, equations, and elementary
symbolic operations belong to `basic_common`.

| Directory | Competition subject |
| --- | --- |
| `basic_common` | 基础公用工具 (Basic Common Tools) |
| `discrete_mathematics` | 离散数学 (Discrete Mathematics) |
| `numerical_analysis` | 数值分析 (Numerical Analysis) |
| `measure_integration` | 测度积分 (Measure Theory and Integration) |
| `differential_geometry` | 微分几何 (Differential Geometry) |
| `probability_theory` | 概率论 (Probability Theory) |
| `abstract_algebra` | 抽象代数 (Abstract Algebra) |
| `stochastic_processes` | 随机过程 (Stochastic Processes) |
| `complex_analysis` | 复分析 (Complex Analysis) |
| `ordinary_differential_equations` | 常微分方程 (Ordinary Differential Equations) |
| `statistical_inference` | 统计推断 (Statistical Inference) |
| `functional_analysis` | 泛函分析 (Functional Analysis) |
| `linear_regression` | 线性回归 (Linear Regression) |
| `partial_differential_equations` | 偏微分方程 (Partial Differential Equations) |
| `advanced_courses` | 非基础及进阶课程 (Non-Elementary and Advanced Courses) |
| `advanced_algebra` | 高等代数 (Advanced Algebra) |
| `operations_research` | 运筹学 (Operations Research) |
| `mathematical_analysis` | 数学分析 (Mathematical Analysis) |
| `topology` | 拓扑学 (Topology) |

`stochastic_processes`, `partial_differential_equations`,
`operations_research`, `topology`, and `advanced_courses` currently contain no
implemented tools. Their packages are retained so new tools have an explicit
subject-owned destination.

## Function Contracts

Each of the 19 subject directories owns a `tools.json` manifest. Its `tools`
array contains exact OpenAI-compatible native function objects. Runtime code
sends only these standard `type` and `function` fields to the model.

The sibling `contracts` object stores host-only metadata for each tool:

- `binding`: the Python module and callable that execute the tool;
- `exposure`: whether the model may call the tool;
- `conditions`: explicit applicability and input conditions;
- `returns`: the output type and meaning.

`tool_manifests.py` validates every manifest against the bound Python function.
Tool names, parameter names, required parameters, and callable signatures must
match exactly. A mismatch is a startup and test failure.

`scripts/export_math_tool_manifests.py` is a one-time migration utility. Do not
run it after descriptions have been manually refined because it exports the
current catalog and will overwrite subject-owned wording.

Every callable exposed to the LLM owns its native-tool semantics in its local
docstring:

```text
Description:
    What the function computes and when to use it.

Args:
    parameter_name: The exact accepted input and its mathematical meaning.

Returns:
    The result structure and mathematical meaning.
```

Descriptions must be in English. `tool_catalog.py` derives the OpenAI native
tool description and parameter descriptions from this local contract. It may
derive JSON types from Python annotations, but it must not infer mathematical
semantics from a central parameter-name dictionary.

`sympy_tools.py` is a compatibility import surface, not a separate subject.
Internal parsers and runtime helpers remain hidden from reasoning-tool schemas.
