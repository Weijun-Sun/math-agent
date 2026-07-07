# 架构设计文档：SymPy 工具链引入方案

> **项目**: 数学解题 Meta-Agent 系统（Challenge-Cup-2026）
> **架构师**: 高见远（Gao）
> **日期**: 2025-06-19
> **输入**: 架构评审报告 `reports/architecture_review_sympy_lagent.md` + 现有代码 `user_agent.py` / `agent_core/answer_check.py`
> **范围**: Rule Layer 工具链升级 — 用 SymPy 重写 6 条符号计算规则，保留 3 条纯整数规则

---

## 1. 实现方案与框架选型

### 1.1 核心技术挑战

| 挑战 | 描述 | 当前痛点 |
|------|------|----------|
| LaTeX → SymPy 表达式解析 | 题目以混合中英文 + LaTeX 格式存储（如 `求函数 $f(z)=\frac{1}{(z-2)(z-3)^2}$ 在简单极点 $z=2$ 处的留数`） | 当前正则匹配脆弱，仅覆盖固定句式；SymPy `parse_latex` 对嵌套 LaTeX 成功率约 85-90% |
| 题面意图识别 | 从自然语言题面判断操作类型（求导/积分/极限/行列式/留数…）及操作目标（在哪个点、对哪个变量） | 当前依赖关键词触发 + 正则提取参数，覆盖面窄 |
| 表达式规范化与答案等价 | SymPy `simplify()` 输出形式可能与标准答案不同（如 `1/2` vs `0.5`，`-1` vs `(-1)`） | 当前 `agent_core/answer_check.py` 仅做字符串/数值比对，无符号等价检查 |
| 计算超时风险 | 复杂符号积分/方程求解可能耗时数秒 | 当前手写规则 <10ms，SymPy 引入后单题增加 50-200ms |
| 混合模式兼容 | 3 条纯整数规则保留原样，6 条符号规则用 SymPy 重写，两套需在 `_try_rule_solve` 中协调 | 需设计清晰的 fallback 链，确保 SymPy 失败时回退到正则/LLM |

### 1.2 框架与库选型

| 组件 | 选择 | 版本 | 理由 |
|------|------|------|------|
| **符号计算引擎** | `sympy` | `>=1.12` | 纯 Python 实现，无 C 扩展依赖；MIT 协议；覆盖微积分、线性代数、数论、复分析全部需求 |
| **LaTeX 解析（主路径）** | `sympy.parsing.latex.parse_latex` | 随 sympy | SymPy 原生支持，解析成功后直接得到 SymPy 表达式对象；依赖 `antlr4-python3-runtime` |
| **LaTeX 解析（fallback）** | 自定义正则提取 + `sympy.sympify` | 随 sympy | 对 `parse_latex` 无法处理的复杂嵌套或中文混排场景，先用正则提取关键片段，再 `sympify` 转换 |
| **超时控制** | `signal.alarm` (Unix) / `concurrent.futures.ThreadPoolExecutor` + timeout | 标准库 | 防止复杂符号计算挂起；统一 5s 超时阈值 |
| **答案等价检查** | `sympy.simplify(a - b) == 0` | 随 sympy | 作为 `agent_core/answer_check.py` 字符串/数值比对的补充层 |

### 1.3 LaTeX 解析方案选择

**选择：`parse_latex` 为主 + 自定义正则提取为 fallback（双层方案）**

**不选纯 `parse_latex` 的理由**：
1. `parse_latex` 依赖 `antlr4-python3-runtime`，部分环境安装可能有兼容性问题
2. 题面是混合中英文 + LaTeX 的自然语言（如 `求函数 $f(z)=\frac{1}{(z-2)(z-3)^2}$ 在简单极点 $z=2$ 处的留数`），`parse_latex` 无法直接解析整段文本，需要先从题面中提取出 LaTeX 数学表达式片段
3. `parse_latex` 对复杂嵌套（如 `\frac{1}{(z-2)(z-3)^2}`）的解析成功率约 85-90%，剩余 10-15% 需要兜底

**不选纯正则提取的理由**：
1. 正则无法处理任意深度的 LaTeX 嵌套（如 `\frac{\frac{a}{b}}{c}`）
2. 正则提取的表达式需要手动转成 SymPy 格式，容易出错
3. 当前 6 条规则的正则解析已经证明了正则方案的脆弱性

**最终方案 — 三层 Fallback 链**：

```
Layer 1: parse_latex(latex_str)
    ↓ 失败/异常
Layer 2: _regex_extract_and_sympify(problem)  — 正则提取关键 LaTeX 片段 + sympy.sympify
    ↓ 失败/异常
Layer 3: 返回 None（触发 _try_rule_solve fallback 到下一条规则或 LLM）
```

### 1.4 整体架构模式

保持现有的 **Meta-Agent 编排模式**不变，仅在 Rule Layer 内部引入 SymPy 工具链：

```
solve(problem)
  ├── _extract_problem()        — LLM 题目解析（不变）
  ├── _route_problem()          — 路由分类（不变）
  ├── _retrieve_rules()         — 规则上下文检索（不变）
  ├── _try_rule_solve()         — ★ 规则求解（改造：SymPy 优先 + 正则 fallback）
  │     ├── [SymPy 规则组] 6 条重写规则
  │     │     ├── _elementary_calculus_sympy()
  │     │     ├── _linear_algebra_symbolic_sympy()
  │     │     ├── _simple_residue_sympy()
  │     │     ├── _number_theory_arithmetic_sympy()
  │     │     ├── _inverse_integral_derivative_sympy()
  │     │     └── _combinatorics_counting_sympy()
  │     └── [纯整数规则组] 3 条保留规则
  │           ├── _finite_field_generator_count()     — 不变
  │           ├── _cyclic_group_generator_count()      — 不变
  │           └── _zn_unit_count()                     — 不变
  ├── _generate_candidates()    — LLM 生成候选（不变）
  ├── _score_candidates()       — LLM 验证打分（不变）
  └── _finish()                 — 结果输出（不变）

agent_core/answer_check.py
  └── answers_match()           — ★ 新增 SymPy 等价检查层
```

---

## 2. 文件列表及相对路径

### 2.1 新增文件

| 文件路径 | 用途 | 预估行数 |
|----------|------|----------|
| `agent_core/sympy_tools.py` | SymPy 工具模块：LaTeX 解析层、表达式规范化、超时控制、6 条 SymPy 规则求解器 | ~450 行 |

### 2.2 修改文件

| 文件路径 | 修改内容 | 预估变更行数 |
|----------|----------|-------------|
| `requirements.txt` | 新增 `sympy>=1.12` 和 `antlr4-python3-runtime>=4.11,<4.12` | +2 行 |
| `user_agent.py` | 1. 新增 `from sympy_tools import ...` 导入<br>2. `_try_rule_solve` 方法改造（新增 SymPy 规则分发 + fallback 逻辑）<br>3. 新增 6 个 `_xxx_sympy` classmethod 作为 SymPy 规则入口（委托给 `agent_core/sympy_tools.py`）<br>4. `_tools_for_subject` 更新返回真实工具名<br>5. 3 条纯整数规则**不动** | ~120 行修改/新增 |
| `agent_core/answer_check.py` | 新增 `sympy_equivalent()` 函数；在 `answers_match()` 中文本比对失败后增加 SymPy 等价检查分支 | ~40 行新增 |

### 2.3 不变文件

| 文件路径 | 说明 |
|----------|------|
| `llm_client.py` | LLM 客户端，不受影响 |
| `main.py` | 主入口，不受影响 |
| `tools/evaluation/eval_sample.py` | 评测脚本，不受影响 |

---

## 3. 数据结构与接口

### 3.1 类图

```mermaid
classDiagram
    class SympyLatexParser {
        +parse_latex_safe(latex_str: str) -> Optional[Expr]
        +regex_extract_and_sympify(problem: str) -> Optional[Expr]
        +extract_latex_fragments(text: str) -> List[str]
        -_clean_latex(raw: str) -> str
        -_preprocess_for_parse_latex(latex: str) -> str
    }

    class SympyExprNormalizer {
        +normalize_result(expr: Expr) -> str
        +to_rational(expr: Expr) -> Expr
        +format_answer(expr: Expr) -> str
        -_simplify_safe(expr: Expr) -> Expr
    }

    class SympyTimeoutGuard {
        +run_with_timeout(func: Callable, args: tuple, timeout: float) -> Any
        -_timeout_handler(signum: int, frame: Any) -> None
    }

    class SympyRuleSolvers {
        +elementary_calculus(problem: str) -> Optional[str]
        +linear_algebra_symbolic(problem: str) -> Optional[str]
        +simple_residue(problem: str) -> Optional[str]
        +number_theory_arithmetic(problem: str) -> Optional[str]
        +inverse_integral_derivative(problem: str) -> Optional[str]
        +combinatorics_counting(problem: str) -> Optional[str]
        -_detect_calculus_op(problem: str) -> Optional[CalculusOp]
        -_extract_matrix(problem: str) -> Optional[Matrix]
        -_extract_residue_params(problem: str) -> Optional[tuple]
        -_extract_nt_params(problem: str) -> Optional[NTParams]
        -_extract_inverse_fn_params(problem: str) -> Optional[InverseFnParams]
        -_extract_combinatorics_params(problem: str) -> Optional[CombParams]
    }

    class CalculusOp {
        +op_type: str
        +expr_latex: str
        +var: str
        +point: Optional[Expr]
        +lower: Optional[Expr]
        +upper: Optional[Expr]
    }

    class NTParams {
        +op_type: str
        +args: List[int]
    }

    class InverseFnParams {
        +f_expr_latex: str
        +point: Expr
    }

    class CombParams {
        +op_type: str
        +args: List[int]
    }

    class ReasoningAgent {
        +_try_rule_solve(problem: str, route: RouteDecision) -> Dict
        +_elementary_calculus_sympy(problem: str) -> Optional[str]
        +_linear_algebra_symbolic_sympy(problem: str) -> Optional[str]
        +_simple_residue_sympy(problem: str) -> Optional[str]
        +_number_theory_arithmetic_sympy(problem: str) -> Optional[str]
        +_inverse_integral_derivative_sympy(problem: str) -> Optional[str]
        +_combinatorics_counting_sympy(problem: str) -> Optional[str]
        -_finite_field_generator_count(problem: str) -> int
        -_cyclic_group_generator_count(problem: str) -> int
        -_zn_unit_count(problem: str) -> int
    }

    class AnswerChecker {
        +answers_match(prediction, gold, tolerance, options) -> AnswerCheckResult
        +sympy_equivalent(pred: str, gold: str) -> Optional[bool]
        -_try_sympy_compare(pred_str: str, gold_str: str) -> Optional[bool]
    }

    SympyRuleSolvers ..> SympyLatexParser : uses
    SympyRuleSolvers ..> SympyExprNormalizer : uses
    SympyRuleSolvers ..> SympyTimeoutGuard : uses
    SympyRuleSolvers ..> CalculusOp : creates
    SympyRuleSolvers ..> NTParams : creates
    SympyRuleSolvers ..> InverseFnParams : creates
    SympyRuleSolvers ..> CombParams : creates
    ReasoningAgent ..> SympyRuleSolvers : delegates
    AnswerChecker ..> SympyExprNormalizer : uses
```

### 3.2 核心函数签名

#### 3.2.1 `agent_core/sympy_tools.py` — 公开接口

```python
# ============ LaTeX 解析层 ============

def parse_latex_safe(latex_str: str) -> sympy.Expr | None:
    """
    安全地调用 sympy.parse_latex，捕获所有异常。
    
    Args:
        latex_str: 纯 LaTeX 数学表达式（不含 $ 符号和中文字符）
                   如 "\\frac{1}{(z-2)(z-3)^2}"
    Returns:
        SymPy 表达式对象，或 None（解析失败）
    """

def extract_latex_fragments(text: str) -> list[str]:
    """
    从混合中英文 + LaTeX 的题面中提取所有 $...$ 或 $$...$$ 包裹的数学表达式。
    
    Args:
        text: 完整题目文本
               如 "求函数 $f(z)=\\frac{1}{(z-2)(z-3)^2}$ 在简单极点 $z=2$ 处的留数。"
    Returns:
        LaTeX 片段列表，如 ["f(z)=\\frac{1}{(z-2)(z-3)^2}", "z=2"]
    """

def regex_extract_and_sympify(problem: str) -> sympy.Expr | None:
    """
    Fallback 解析：用正则从题面提取关键数学表达式，再用 sympy.sympify 转换。
    对 parse_latex 失败的场景做兜底。
    
    Args:
        problem: 完整题目文本
    Returns:
        SymPy 表达式对象，或 None
    """

def latex_to_sympy(problem: str) -> sympy.Expr | None:
    """
    三层 Fallback 主入口：
    1. extract_latex_fragments → parse_latex_safe
    2. regex_extract_and_sympify
    3. 返回 None
    """


# ============ 表达式规范化 ============

def normalize_result(expr: sympy.Expr) -> str:
    """
    将 SymPy 计算结果规范化为字符串答案。
    
    规则：
    - 整数 → str(int)，如 3 → "3"
    - 有理数 → "分子/分母"，如 Rational(1,4) → "1/4"
    - 负数 → "-x"，如 -1 → "-1"
    - 矩阵特征值列表 → "v1,v2,v3"（逗号分隔）
    - 其他 → str(expr)
    """

def format_answer(expr: sympy.Expr | int | str) -> str:
    """
    统一答案格式化入口，兼容 SymPy 对象、Python int、字符串输入。
    """


# ============ 超时控制 ============

def run_with_timeout(func: Callable, args: tuple = (), kwargs: dict | None = None,
                     timeout: float = 5.0) -> Any:
    """
    在限定时间内执行函数，超时返回 None。
    
    使用 signal.alarm（Unix）实现，Windows 回退到 ThreadPoolExecutor。
    """


# ============ 6 条 SymPy 规则求解器 ============

def elementary_calculus(problem: str) -> str | None:
    """
    用 SymPy 求解初等微积分题（导数、定积分、极限）。
    
    识别模式：
    - 导数：题面含 "导数"/"derivative"/"f'(x)" + 求值点 → sympy.diff(expr, x).subs(x, point)
    - 定积分：题面含 \\int_a^b → sympy.integrate(expr, (x, a, b))
    - 极限：题面含 \\lim → sympy.limit(expr, x, point)
    
    Returns: 答案字符串（如 "3" 或 "1/4"），或 None（不匹配/解析失败）
    """

def linear_algebra_symbolic(problem: str) -> str | None:
    """
    用 SymPy Matrix 求解线性代数题（行列式、秩、迹、特征值）。
    
    识别模式：
    - 提取 \\begin{pmatrix}...\\end{pmatrix} 矩阵
    - "行列式"/"determinant" → Matrix.det()
    - "秩"/"rank" → Matrix.rank()
    - "迹"/"trace" → Matrix.trace()
    - "特征值"/"eigenvalue" → Matrix.eigenvals()
    
    Returns: 答案字符串，或 None
    """

def simple_residue(problem: str) -> str | None:
    """
    用 sympy.residue 计算留数。
    
    识别模式：
    - 题面含 "留数"/"residue" + 极点位置 z=a
    - 提取 f(z) 的 LaTeX 表达式
    - sympy.residue(expr, z, z0)
    
    支持任意阶极点（不限于简单极点）。
    
    Returns: 答案字符串，或 None
    """

def number_theory_arithmetic(problem: str) -> str | None:
    """
    用 SymPy 数论模块求解（gcd、模逆、CRT、Euler phi、模幂）。
    
    识别模式：
    - "最大公约数"/"gcd" → sympy.gcd(a, b)
    - "乘法逆元"/"modular inverse" → sympy.mod_inverse(a, m)
    - CRT（多个同余式）→ sympy.ntheory.modular.crt()
    - "欧拉函数"/"\\varphi" → sympy.totient(n)
    - 模幂 a^b mod m → pow(a, b, m)
    
    Returns: 答案字符串，或 None
    """

def inverse_integral_derivative(problem: str) -> str | None:
    """
    用 SymPy 求解反函数积分导数问题。
    
    识别模式：
    - 题面含 "反函数"/"inverse function" + F'(x) 在某点的值
    - 步骤：f_expr → f_inv = sympy.solve(y - f(x), x) → F(x) = integrate(f_inv, x) → F'(point)
    - 或利用反函数导数公式：F'(y0) = 1 / f'(f_inv(y0))
    
    Returns: 答案字符串，或 None
    """

def combinatorics_counting(problem: str) -> str | None:
    """
    用 SymPy 组合函数求解计数问题。
    
    识别模式：
    - "选出...个"/"组合" → sympy.binomial(n, k)
    - "有序选出"/"排列" → sympy.factorial(n) / sympy.factorial(n-k)
    - 子集数 → 2**n
    - 简单概率/期望 → 仍用正则提取 + Fraction 计算（SymPy 无直接优势）
    
    Returns: 答案字符串，或 None
    """
```

#### 3.2.2 `user_agent.py` — `_try_rule_solve` 新分发逻辑

```python
@classmethod
def _try_rule_solve(cls, problem: str, route: RouteDecision) -> Dict:
    """
    新的分发逻辑：SymPy 规则优先 → 纯整数规则 → 空结果（触发 LLM fallback）。
    
    分发策略：
    1. 按 route.rule_priority + fallback_order 的顺序遍历所有规则
    2. 每条规则先尝试 SymPy 版本（_xxx_sympy）
    3. SymPy 版本返回 None 时，尝试对应的正则版本（保留原有 _xxx 方法作为 fallback）
    4. 纯整数规则（finite_field/cyclic_group/zn_unit）只有正则版本，直接调用
    5. 任一规则返回非 None 即结束
    """
    # SymPy 规则映射：规则名 → (sympy_solver, regex_fallback_solver)
    sympy_rules = {
        "elementary_calculus":       (cls._elementary_calculus_sympy,       cls._elementary_calculus),
        "linear_algebra_symbolic":   (cls._linear_algebra_symbolic_sympy,  cls._linear_algebra_symbolic),
        "simple_residue":            (cls._simple_residue_sympy,           cls._simple_residue),
        "number_theory_arithmetic":  (cls._number_theory_arithmetic_sympy, cls._number_theory_arithmetic),
        "inverse_integral_derivative": (cls._inverse_integral_derivative_sympy, cls._inverse_integral_derivative),
        "combinatorics_counting":    (cls._combinatorics_counting_sympy,   cls._combinatorics_counting),
    }
    # 纯整数规则：只有正则版本
    integer_rules = {
        "finite_field_generator_count": cls._finite_field_generator_count,
        "cyclic_group_generator_count": cls._cyclic_group_generator_count,
        "zn_unit_count":                cls._zn_unit_count,
    }

    fallback_order = [
        "simple_residue",
        "elementary_calculus",
        "linear_algebra_symbolic",
        "number_theory_arithmetic",
        "combinatorics_counting",
        "inverse_integral_derivative",
        "finite_field_generator_count",
        "cyclic_group_generator_count",
        "zn_unit_count",
    ]
    ordered_rule_names = list(dict.fromkeys(route.rule_priority + fallback_order))

    for rule_name in ordered_rule_names:
        if rule_name in sympy_rules:
            sympy_solver, regex_solver = sympy_rules[rule_name]
            # Layer 1: Try SymPy
            answer = sympy_solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "sympy"}
            # Layer 2: Fallback to regex
            answer = regex_solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "regex"}
        elif rule_name in integer_rules:
            solver = integer_rules[rule_name]
            answer = solver(problem)
            if answer is not None:
                return {"rule": rule_name, "answer": str(answer), "engine": "integer"}
    return {}
```

#### 3.2.3 `user_agent.py` — SymPy 规则入口（委托模式）

每条 SymPy 规则入口都是 `ReasoningAgent` 的 classmethod，内部委托给 `agent_core/sympy_tools.py`：

```python
@classmethod
def _elementary_calculus_sympy(cls, problem: str) -> str | None:
    """SymPy 版初等微积分，委托给 sympy_tools.elementary_calculus。"""
    return sympy_tools.elementary_calculus(problem)

@classmethod
def _linear_algebra_symbolic_sympy(cls, problem: str) -> str | None:
    return sympy_tools.linear_algebra_symbolic(problem)

@classmethod
def _simple_residue_sympy(cls, problem: str) -> str | None:
    return sympy_tools.simple_residue(problem)

@classmethod
def _number_theory_arithmetic_sympy(cls, problem: str) -> str | None:
    return sympy_tools.number_theory_arithmetic(problem)

@classmethod
def _inverse_integral_derivative_sympy(cls, problem: str) -> str | None:
    return sympy_tools.inverse_integral_derivative(problem)

@classmethod
def _combinatorics_counting_sympy(cls, problem: str) -> str | None:
    return sympy_tools.combinatorics_counting(problem)
```

#### 3.2.4 `agent_core/answer_check.py` — SymPy 等价检查

```python
def sympy_equivalent(pred: str, gold: str) -> bool | None:
    """
    用 SymPy 判断两个数学表达式是否等价。
    
    策略：
    1. 尝试将 pred 和 gold 都解析为 SymPy 表达式
    2. 计算 simplify(pred_expr - gold_expr)
    3. 如果结果 == 0，返回 True（等价）
    4. 如果结果 != 0，返回 False（不等价）
    5. 如果解析失败，返回 None（无法判断，交给上层继续用其他方法）
    
    适用场景：
    - "1/2" vs "0.5" → True
    - "-1" vs "(-1)" → True
    - "1/4" vs "0.25" → True
    - "3" vs "3.0" → True
    - "1/9" vs "0.111..." → True
    """

# 在 answers_match() 中的集成位置：
# 现有逻辑：text 比对失败后返回 False
# 新逻辑：text 比对失败后，尝试 sympy_equivalent()
#         - 返回 True → gold_match=True
#         - 返回 False → gold_match=False
#         - 返回 None → gold_match=False（保持原行为）
```

### 3.3 `_try_rule_solve` 分发流程图

```
_try_rule_solve(problem, route)
│
├─ 构建 ordered_rule_names = route.rule_priority + fallback_order
│
└─ for rule_name in ordered_rule_names:
    │
    ├─ rule_name ∈ sympy_rules?
    │   ├─ YES → 调用 sympy_solver(problem)
    │   │         ├─ 返回非 None → return {rule, answer, engine="sympy"}  ✓ 命中
    │   │         └─ 返回 None → 调用 regex_solver(problem)  [保留原有方法]
    │   │                        ├─ 返回非 None → return {rule, answer, engine="regex"}  ✓ 命中
    │   │                        └─ 返回 None → continue  [尝试下一条规则]
    │   │
    │   └─ NO (纯整数规则) → 调用 integer_solver(problem)
    │                         ├─ 返回非 None → return {rule, answer, engine="integer"}  ✓ 命中
    │                         └─ 返回 None → continue
    │
    └─ 所有规则均未命中 → return {}  [触发 LLM fallback]
```

---

## 4. 程序调用流程（时序图）

### 4.1 引入 SymPy 后 `solve()` 的完整调用链

```mermaid
sequenceDiagram
    participant Main as main.py
    participant Agent as ReasoningAgent
    participant RuleSolve as _try_rule_solve
    participant SymPyTools as agent_core/sympy_tools.py
    participant SymPy as SymPy Library
    participant RegexRules as 正则规则(保留)
    participant LLM as LLM (InternChatClient)
    participant AnsCheck as agent_core/answer_check.py

    Main->>Agent: solve(problem, metadata)
    
    Note over Agent: Step 1: 题目解析（不变）
    Agent->>LLM: _extract_problem(problem)
    LLM-->>Agent: ParsedProblem
    
    Note over Agent: Step 2: 路由分类（不变）
    Agent->>Agent: _route_problem(problem, parsed)
    Agent-->>Agent: RouteDecision
    
    Note over Agent: Step 3: 规则上下文（不变）
    Agent->>Agent: _retrieve_rules(parsed, route)
    Agent-->>Agent: RuleContext
    
    Note over Agent: Step 4: ★ 规则求解（改造）
    Agent->>RuleSolve: _try_rule_solve(problem, route)
    
    Note over RuleSolve: 按 route.rule_priority + fallback_order 遍历
    
    alt 规则名 ∈ SymPy 规则组 (6条)
        RuleSolve->>SymPyTools: xxx_sympy(problem)
        
        Note over SymPyTools: Layer 1: LaTeX → SymPy
        SymPyTools->>SymPyTools: extract_latex_fragments(problem)
        SymPyTools->>SymPy: parse_latex(latex_str)
        
        alt parse_latex 成功
            SymPy-->>SymPyTools: Expr
            SymPyTools->>SymPy: diff/integrate/residue/Matrix.det/...
            SymPy-->>SymPyTools: result Expr
            SymPyTools->>SymPyTools: normalize_result(expr)
            SymPyTools-->>RuleSolve: answer_str ✓
        else parse_latex 失败
            Note over SymPyTools: Layer 2: 正则 + sympify
            SymPyTools->>SymPyTools: regex_extract_and_sympify(problem)
            alt sympify 成功
                SymPyTools->>SymPy: 计算...
                SymPy-->>SymPyTools: result
                SymPyTools-->>RuleSolve: answer_str ✓
            else sympify 也失败
                SymPyTools-->>RuleSolve: None
                Note over RuleSolve: Layer 3: 回退到正则规则
                RuleSolve->>RegexRules: _xxx(problem) [保留的原有方法]
                RegexRules-->>RuleSolve: answer 或 None
            end
        end
    else 规则名 ∈ 纯整数规则组 (3条)
        RuleSolve->>RegexRules: _finite_field/_cyclic_group/_zn_unit(problem)
        RegexRules-->>RuleSolve: answer 或 None
    end
    
    alt 任一规则命中
        RuleSolve-->>Agent: {rule, answer, engine}
        Agent-->>Main: {final_response: answer, trace}
    else 所有规则未命中
        RuleSolve-->>Agent: {} (空)
        
        Note over Agent: Step 5: LLM 生成候选（不变）
        Agent->>LLM: _generate_candidates(problem, ...)
        LLM-->>Agent: candidates[]
        
        Note over Agent: Step 6: LLM 验证打分（不变）
        Agent->>LLM: _score_candidates(problem, candidates, ...)
        LLM-->>Agent: scored_candidates[]
        
        Agent->>Agent: _select_final_candidate(scored_candidates)
        Agent-->>Main: {final_response: best_answer, trace}
    end
    
    Note over Main: 评测阶段
    Main->>AnsCheck: answers_match(prediction, gold)
    
    alt 数值/文本比对成功
        AnsCheck-->>Main: AnswerCheckResult(gold_match=True)
    else 文本比对失败
        AnsCheck->>AnsCheck: sympy_equivalent(pred, gold)
        alt SymPy 解析成功
            AnsCheck->>SymPy: simplify(pred - gold)
            SymPy-->>AnsCheck: 0 or non-zero
            AnsCheck-->>Main: AnswerCheckResult(gold_match=True/False)
        else SymPy 解析失败
            AnsCheck-->>Main: AnswerCheckResult(gold_match=False)
        end
    end
```

### 4.2 单条 SymPy 规则的内部调用流程（以 `_simple_residue_sympy` 为例）

```mermaid
sequenceDiagram
    participant RuleSolve as _try_rule_solve
    participant Solver as sympy_tools.simple_residue
    participant Parser as latex_to_sympy
    participant SymPy as SymPy
    participant Timeout as run_with_timeout

    RuleSolve->>Solver: simple_residue(problem)
    
    Note over Solver: Step 1: 意图识别
    Solver->>Solver: 检查题面含 "留数"/"residue"
    alt 不含 → 返回 None
        Solver-->>RuleSolve: None
    end
    
    Note over Solver: Step 2: 提取极点位置 z0
    Solver->>Solver: 正则提取 z=a
    alt 提取失败 → 返回 None
        Solver-->>RuleSolve: None
    end
    
    Note over Solver: Step 3: 提取 f(z) 表达式
    Solver->>Parser: latex_to_sympy(problem)
    Parser->>Parser: extract_latex_fragments(problem)
    Parser->>Parser: parse_latex_safe(fragment)
    alt parse_latex 成功
        Parser-->>Solver: Expr(f(z))
    else parse_latex 失败
        Parser->>Parser: regex_extract_and_sympify(problem)
        alt sympify 成功
            Parser-->>Solver: Expr(f(z))
        else 全部失败
            Parser-->>Solver: None
            Solver-->>RuleSolve: None
        end
    end
    
    Note over Solver: Step 4: 调用 sympy.residue（带超时）
    Solver->>Timeout: run_with_timeout(sympy.residue, (f, z, z0), timeout=5s)
    Timeout->>SymPy: residue(f, z, z0)
    
    alt 计算成功
        SymPy-->>Timeout: result_expr
        Timeout-->>Solver: result_expr
        Solver->>Solver: normalize_result(result_expr)
        Solver-->>RuleSolve: "1/9" ✓
    else 超时/异常
        Timeout-->>Solver: None
        Solver-->>RuleSolve: None
    end
```

---

## 5. 任务列表（有序、含依赖关系）

### T01: 项目基础设施 — 依赖声明与 SymPy 工具模块骨架

| 字段 | 内容 |
|------|------|
| **任务 ID** | T01 |
| **描述** | 1. 在 `requirements.txt` 中新增 `sympy>=1.12` 和 `antlr4-python3-runtime>=4.11`<br>2. 创建 `agent_core/sympy_tools.py` 文件骨架：模块级 import、常量定义、函数占位（所有公开函数签名 + `pass`/`return None`）<br>3. 在 `user_agent.py` 顶部新增 `import sympy_tools` |
| **涉及文件** | `requirements.txt`, `agent_core/sympy_tools.py` (新建), `user_agent.py` (仅 import 行) |
| **依赖任务** | 无 |
| **优先级** | P0 |
| **预估行数** | ~80 行 |

### T02: LaTeX 解析层实现

| 字段 | 内容 |
|------|------|
| **任务 ID** | T02 |
| **描述** | 实现 `agent_core/sympy_tools.py` 中的 LaTeX 解析层：<br>1. `extract_latex_fragments(text)` — 从题面提取 `$...$` 包裹的 LaTeX 片段<br>2. `parse_latex_safe(latex_str)` — 安全调用 `sympy.parse_latex`，捕获所有异常，含 LaTeX 预处理（去除 `\left`/`\right`/`\text` 等干扰）<br>3. `regex_extract_and_sympify(problem)` — 正则 fallback：提取关键表达式片段 + `sympy.sympify`<br>4. `latex_to_sympy(problem)` — 三层 fallback 主入口 |
| **涉及文件** | `agent_core/sympy_tools.py` (解析层部分) |
| **依赖任务** | T01 |
| **优先级** | P0 |
| **预估行数** | ~120 行 |

### T03: 表达式规范化与超时控制

| 字段 | 内容 |
|------|------|
| **任务 ID** | T03 |
| **描述** | 实现 `agent_core/sympy_tools.py` 中的基础设施：<br>1. `normalize_result(expr)` — SymPy 结果 → 字符串（整数直接 str，有理数 "分子/分母"，列表 "v1,v2,v3"）<br>2. `format_answer(expr)` — 统一入口，兼容 Expr/int/str 输入<br>3. `run_with_timeout(func, args, kwargs, timeout)` — 超时控制（signal.alarm 为主，ThreadPoolExecutor 为 fallback） |
| **涉及文件** | `agent_core/sympy_tools.py` (规范化 + 超时部分) |
| **依赖任务** | T01 |
| **优先级** | P0 |
| **预估行数** | ~80 行 |

### T04: 微积分 + 线性代数 + 留数规则实现（SymPy）

| 字段 | 内容 |
|------|------|
| **任务 ID** | T04 |
| **描述** | 实现 `agent_core/sympy_tools.py` 中 3 条 SymPy 规则求解器：<br>1. `elementary_calculus(problem)` — 意图识别（导数/积分/极限）→ 提取表达式和参数 → `sympy.diff`/`integrate`/`limit`<br>2. `linear_algebra_symbolic(problem)` — 提取 pmatrix → `Matrix.det()`/`.rank()`/`.trace()`/`.eigenvals()`<br>3. `simple_residue(problem)` — 提取极点 z0 + f(z) → `sympy.residue(f, z, z0)`<br>每条规则内部使用 `run_with_timeout` 包裹 SymPy 调用，使用 `latex_to_sympy` 解析表达式 |
| **涉及文件** | `agent_core/sympy_tools.py` (3 条规则求解器) |
| **依赖任务** | T02, T03 |
| **优先级** | P0 |
| **预估行数** | ~150 行 |

### T05: 数论 + 反函数 + 组合计数规则实现（SymPy）

| 字段 | 内容 |
|------|------|
| **任务 ID** | T05 |
| **描述** | 实现 `agent_core/sympy_tools.py` 中剩余 3 条 SymPy 规则求解器：<br>1. `number_theory_arithmetic(problem)` — gcd/mod_inverse/CRT/totient/模幂<br>2. `inverse_integral_derivative(problem)` — 反函数导数：`solve(y-f(x),x)` → `integrate` → `diff` 或利用 `1/f'(f_inv(y0))`<br>3. `combinatorics_counting(problem)` — `binomial`/`factorial`/`2**n` + 保留正则提取参数<br>每条规则使用 `run_with_timeout` 和 `latex_to_sympy` |
| **涉及文件** | `agent_core/sympy_tools.py` (3 条规则求解器) |
| **依赖任务** | T02, T03 |
| **优先级** | P0 |
| **预估行数** | ~120 行 |

### T06: `_try_rule_solve` 分发逻辑改造 + SymPy 规则入口

| 字段 | 内容 |
|------|------|
| **任务 ID** | T06 |
| **描述** | 1. 在 `user_agent.py` 的 `ReasoningAgent` 中新增 6 个 `_xxx_sympy` classmethod（委托给 `sympy_tools`）<br>2. 重写 `_try_rule_solve` 方法：构建 sympy_rules/integer_rules 映射，按优先级遍历，SymPy 优先 + 正则 fallback<br>3. 更新 `_tools_for_subject` 返回真实工具名（如 `"sympy_calculus"`, `"sympy_matrix"` 等）<br>4. 确保 3 条纯整数规则完全不动 |
| **涉及文件** | `user_agent.py` (`_try_rule_solve`, 6 个新 classmethod, `_tools_for_subject`) |
| **依赖任务** | T04, T05 |
| **优先级** | P0 |
| **预估行数** | ~100 行修改/新增 |

### T07: `agent_core/answer_check.py` SymPy 等价检查集成

| 字段 | 内容 |
|------|------|
| **任务 ID** | T07 |
| **描述** | 1. 在 `agent_core/answer_check.py` 中新增 `sympy_equivalent(pred, gold)` 函数：尝试将两侧解析为 SymPy 表达式，`simplify(a-b)==0` 判断等价<br>2. 在 `answers_match()` 的文本比对失败分支中插入 SymPy 等价检查<br>3. 确保 SymPy 解析失败时返回 `None`，不影响原有逻辑流程<br>4. 新增 `import sympy_tools` 或直接 `import sympy` |
| **涉及文件** | `agent_core/answer_check.py` (`sympy_equivalent`, `answers_match` 修改) |
| **依赖任务** | T02 |
| **优先级** | P1 |
| **预估行数** | ~40 行新增 |

### T08: 回归测试与调试

| 字段 | 内容 |
|------|------|
| **任务 ID** | T08 |
| **描述** | 1. 使用 `data/dev_extra.jsonl`（30 题）对改造前后的系统做对照测试<br>2. 验证 SymPy 规则命中率提升<br>3. 验证 fallback 链正常工作（SymPy 失败 → 正则 → LLM）<br>4. 验证 `agent_core/answer_check.py` 等价检查减少误判<br>5. 确认 3 条纯整数规则行为不变<br>6. 性能验证：单题 SymPy 计算耗时 < 200ms |
| **涉及文件** | `user_agent.py`, `agent_core/sympy_tools.py`, `agent_core/answer_check.py` (调试修改) |
| **依赖任务** | T06, T07 |
| **优先级** | P0 |
| **预估行数** | ~30 行修复/调整 |

---

## 6. 依赖包列表

### `requirements.txt` 变更

```diff
 requests>=2.31.0
 lagent @ git+https://github.com/InternLM/lagent.git@0ab2e2f550477884743cd63fbca7bc4aa7b00290
 openai
 anthropic
 aiohttp
 asyncache
 asyncer
 tenacity
 ray
+sympy>=1.12
+antlr4-python3-runtime>=4.11
```

| 新增包 | 版本约束 | 用途 | 依赖关系 |
|--------|----------|------|----------|
| `sympy` | `>=1.12` | 符号计算引擎：微积分、线性代数、数论、留数 | 无额外 C 扩展依赖 |
| `antlr4-python3-runtime` | `>=4.11,<4.12` | `sympy.parsing.latex.parse_latex` 的运行时依赖 | sympy LaTeX 解析的必需依赖。**必须 4.11.x**：sympy 1.14 的版本检查硬编码为 `startswith('4.11')`，4.12+ 会被拒绝 |

> **注意**：`antlr4-python3-runtime` 是 `parse_latex` 的硬依赖。如果不安装此包，`parse_latex` 会抛出 `ImportError`，此时 `parse_latex_safe` 会捕获异常并返回 None，自动 fallback 到正则解析层。但为了获得最佳解析效果，建议安装。

---

## 7. 共享知识（跨文件约定）

### 7.1 LaTeX 表达式传递格式

| 约定 | 说明 |
|------|------|
| **题面输入** | `problem: str` — 原始题目文本，混合中英文 + LaTeX（如 `"求函数 $f(z)=\\frac{1}{(z-2)(z-3)^2}$ 在简单极点 $z=2$ 处的留数。"`） |
| **规则间传递** | 规则求解器返回 `str | None`：成功返回答案字符串（如 `"1/9"`, `"-1"`, `"3,5,7"`），失败返回 `None` |
| **SymPy 内部** | `agent_core/sympy_tools.py` 内部使用 `sympy.Expr` 对象进行计算，最终通过 `normalize_result()` 转为字符串 |
| **不传递 SymPy 对象** | `user_agent.py` 与 `agent_core/sympy_tools.py` 之间的接口只传 `str`（题面）和 `str | None`（答案），不传 SymPy 对象，保持松耦合 |

### 7.2 错误处理约定

| 场景 | 约定 |
|------|------|
| **LaTeX 解析失败** | `latex_to_sympy()` 返回 `None`，调用方检测到 None 后尝试正则 fallback 或返回 None |
| **SymPy 计算异常** | 所有 SymPy 调用包裹在 `run_with_timeout()` 中，异常/超时统一返回 `None` |
| **规则不匹配** | 规则求解器在题面不含对应关键词时立即返回 `None`（不做任何计算） |
| **`_try_rule_solve` 全部失败** | 返回空字典 `{}`，`solve()` 检测到后进入 LLM 生成流程 |
| **`agent_core/answer_check.py` SymPy 解析失败** | `sympy_equivalent()` 返回 `None`，`answers_match()` 保持原有行为 |

### 7.3 答案等价性检查接口约定

```
answers_match(prediction, gold)
  │
  ├─ 1. 选择题 → 选项比对（不变）
  ├─ 2. 数值序列 → 序列比对（不变）
  ├─ 3. 数值 → 数值比对（不变，tolerance=1e-9）
  ├─ 4. 文本 → 大小写不敏感比对
  │     ├─ 匹配 → return True
  │     └─ 不匹配 → 进入 Step 5
  └─ 5. ★ 新增：SymPy 等价检查
        ├─ sympy_equivalent(pred, gold) == True  → return True
        ├─ sympy_equivalent(pred, gold) == False → return False
        └─ sympy_equivalent(pred, gold) == None  → return False（保持原行为）
```

### 7.4 SymPy 规则命名约定

| 规则名 | SymPy 入口（agent_core/sympy_tools.py） | user_agent.py 入口 | 对应正则 fallback |
|--------|------------------------------|---------------------|-------------------|
| `elementary_calculus` | `elementary_calculus()` | `_elementary_calculus_sympy()` | `_elementary_calculus()` |
| `linear_algebra_symbolic` | `linear_algebra_symbolic()` | `_linear_algebra_symbolic_sympy()` | `_linear_algebra_symbolic()` |
| `simple_residue` | `simple_residue()` | `_simple_residue_sympy()` | `_simple_residue()` |
| `number_theory_arithmetic` | `number_theory_arithmetic()` | `_number_theory_arithmetic_sympy()` | `_number_theory_arithmetic()` |
| `inverse_integral_derivative` | `inverse_integral_derivative()` | `_inverse_integral_derivative_sympy()` | `_inverse_integral_derivative()` |
| `combinatorics_counting` | `combinatorics_counting()` | `_combinatorics_counting_sympy()` | `_combinatorics_counting()` |

### 7.5 超时阈值约定

| 操作 | 超时阈值 | 理由 |
|------|----------|------|
| `parse_latex` | 5s | 正常 <100ms，5s 足够兜底 |
| `sympy.diff/integrate/limit` | 5s | 正常 <200ms，复杂积分可达 2-3s |
| `sympy.residue` | 5s | 正常 <100ms |
| `Matrix.det/eigenvals` | 5s | 正常 <100ms，大矩阵可能更慢 |
| `sympy.solve` (反函数) | 5s | 正常 <500ms |
| `simplify(a-b)` (answer_check) | 3s | 正常 <50ms |

---

## 8. 待明确事项

### 8.1 需要确认的设计决策

| 编号 | 问题 | 当前假设 | 备选方案 | 影响 |
|------|------|----------|----------|------|
| Q1 | `antlr4-python3-runtime` 是否必须安装？ | 建议安装（获得 `parse_latex` 能力）；不安装时自动 fallback 到正则 | 不安装，仅用 `sympify` + 正则 | 影响 LaTeX 解析成功率约 10-15% |
| Q2 | 组合计数规则（`combinatorics_counting`）的参数提取是否仍用正则？ | 是。SymPy 负责计算（`binomial`/`factorial`），参数提取仍用正则 | 改用 LLM 提取参数 | 正则方案简单可靠，LLM 增加延迟和不确定性 |
| Q3 | `_tools_for_subject` 更新后的值是否影响下游逻辑？ | 仅影响 trace 记录和 prompt 拼接中的"可用工具"展示，不影响实际计算 | — | 需确认 `route.need_tools` 是否在其他地方被消费 |
| Q4 | `_try_rule_solve` 返回的 dict 新增 `engine` 字段是否影响下游？ | `solve()` 方法中仅读 `rule_result["answer"]` 和 `rule_result["rule"]`，新增字段不影响 | — | 已确认无影响（见 `user_agent.py` L207-224） |
| Q5 | 是否需要为 SymPy 规则编写单元测试？ | T08 回归测试覆盖，但建议为 `agent_core/sympy_tools.py` 单独编写测试 | — | 取决于孟皓的测试策略偏好 |
| Q6 | `agent_core/answer_check.py` 的 SymPy 等价检查是否需要超时控制？ | 建议加 3s 超时（用 `run_with_timeout`），防止 `simplify` 在复杂表达式上卡住 | 不加超时 | 复杂表达式 `simplify` 可能耗时数秒 |

### 8.2 假设清单

1. **Python 版本**：假设运行环境为 Python 3.10+（项目使用 `.venv310`），`sympy>=1.12` 兼容
2. **SymPy 冷启动**：首次 `import sympy` 约 0.5-1s，在批量评测中可接受（瓶颈在 LLM API 调用 2-5s/次）
3. **现有正则规则保留**：6 条 SymPy 规则对应的原有正则方法**保留不删除**，作为 fallback 使用
4. **纯整数规则不变**：`_finite_field_generator_count`、`_cyclic_group_generator_count`、`_zn_unit_count` 完全不动
5. **lagent 替换不在本次范围**：本次仅引入 SymPy，lagent 替换是独立任务（见架构评审报告 P1 建议）

---

## 9. 任务依赖图

```mermaid
graph TD
    T01[T01: 项目基础设施<br/>依赖声明 + 模块骨架]
    T02[T02: LaTeX 解析层]
    T03[T03: 表达式规范化 + 超时控制]
    T04[T04: 微积分+线性代数+留数规则]
    T05[T05: 数论+反函数+组合计数规则]
    T06[T06: _try_rule_solve 分发改造]
    T07[T07: answer_check SymPy 等价检查]
    T08[T08: 回归测试与调试]

    T01 --> T02
    T01 --> T03
    T02 --> T04
    T03 --> T04
    T02 --> T05
    T03 --> T05
    T04 --> T06
    T05 --> T06
    T02 --> T07
    T06 --> T08
    T07 --> T08

    style T01 fill:#e1f5fe
    style T08 fill:#c8e6c9
```

---

## 附录 A：6 条 SymPy 规则的详细设计

### A.1 `elementary_calculus(problem)` — 初等微积分

**意图识别**：
- 导数：题面含 `导数`/`derivative`/`f'(x)`/`y'`
- 定积分：题面含 `\int`
- 极限：题面含 `\lim`

**参数提取**：
- 导数：表达式 `f(x)=...`，求值点 `x=a` 或 `f'(a)`
- 定积分：`\int_a^b f(x) dx`，提取 a, b, f(x)
- 极限：`\lim_{x \to a} f(x)`，提取 a, f(x)

**SymPy 调用**：
```python
x = sympy.Symbol('x')
expr = latex_to_sympy(expr_latex)  # f(z) 的表达式
# 导数
result = sympy.diff(expr, x).subs(x, point)
# 定积分
result = sympy.integrate(expr, (x, lower, upper))
# 极限
result = sympy.limit(expr, x, point)
return normalize_result(result)
```

### A.2 `linear_algebra_symbolic(problem)` — 线性代数

**矩阵提取**：复用现有 `_extract_latex_matrix` 的正则，但解析为 SymPy Matrix：
```python
# 提取 \begin{pmatrix}...\end{pmatrix}
matrix_data = extract_matrix_entries(problem)  # List[List[str]]
# 转 SymPy Matrix
mat = sympy.Matrix([[sympy.sympify(cell) for cell in row] for row in matrix_data])
```

**SymPy 调用**：
```python
if "行列式" in problem or "determinant" in problem:
    return normalize_result(mat.det())
if "秩" in problem or "rank" in problem:
    return str(mat.rank())
if "迹" in problem or "trace" in problem:
    return normalize_result(mat.trace())
if "特征值" in problem or "eigenvalue" in problem:
    eigenvals = mat.eigenvals()  # {value: multiplicity}
    return ",".join(str(v) for v in sorted(eigenvals.keys()))
```

### A.3 `simple_residue(problem)` — 留数

**参数提取**：
- 极点位置 z0：正则提取 `z=a`（复用现有 `_extract_residue_target`）
- 函数 f(z)：从 LaTeX 片段提取

**SymPy 调用**：
```python
z = sympy.Symbol('z')
f_expr = latex_to_sympy(f_latex)
z0 = sympy.sympify(z0_str)
result = sympy.residue(f_expr, z, z0)
return normalize_result(result)
```

**优势**：支持任意阶极点（当前正则仅支持简单极点）。

### A.4 `number_theory_arithmetic(problem)` — 数论

**参数提取**：复用现有正则提取整数参数，但计算用 SymPy：
```python
# gcd
result = sympy.gcd(a, b)
# 模逆
result = sympy.mod_inverse(a, m)
# CRT
result = sympy.ntheory.modular.crt(mods, rems)[0]  # 最小非负解
# Euler phi
result = sympy.totient(n)
# 模幂（Python 内置更快）
result = pow(base, exponent, modulus)
```

### A.5 `inverse_integral_derivative(problem)` — 反函数积分导数

**参数提取**：
- f(x) 表达式：`f(x)=...`
- 求值点：`F'(a)`

**SymPy 调用**（利用反函数导数公式 `F'(y) = 1/f'(f⁻¹(y))`）：
```python
x = sympy.Symbol('x')
y = sympy.Symbol('y')
f_expr = latex_to_sympy(f_latex)
f_prime = sympy.diff(f_expr, x)
# 求反函数 f_inv(y)：解 y = f(x) 得 x
f_inv = sympy.solve(y - f_expr, x)
if len(f_inv) == 1:
    result = 1 / f_prime.subs(x, f_inv[0]).subs(y, y0)
    return normalize_result(result)
```

**优势**：不再受枚举范围 [-20, 20] 限制，支持任意初等函数。

### A.6 `combinatorics_counting(problem)` — 组合计数

**参数提取**：保留现有正则提取参数，计算用 SymPy：
```python
# 组合 C(n,k)
result = sympy.binomial(n, k)
# 排列 P(n,k)
result = sympy.factorial(n) // sympy.factorial(n - k)
# 子集数
result = 2 ** n
```

---

## 附录 B：`agent_core/sympy_tools.py` 模块结构概览

```python
# agent_core/sympy_tools.py — SymPy 工具模块

import re
import signal
import sympy
from functools import partial
from typing import Any, Callable, Optional

# ==================== 常量 ====================
SYMPY_TIMEOUT = 5.0  # 秒
ANSWER_CHECK_TIMEOUT = 3.0  # 秒

# ==================== LaTeX 解析层 ====================
def extract_latex_fragments(text: str) -> list[str]: ...
def parse_latex_safe(latex_str: str) -> Optional[sympy.Expr]: ...
def regex_extract_and_sympify(problem: str) -> Optional[sympy.Expr]: ...
def latex_to_sympy(problem: str) -> Optional[sympy.Expr]: ...

# ==================== 表达式规范化 ====================
def normalize_result(expr: sympy.Expr) -> str: ...
def format_answer(expr: Any) -> str: ...

# ==================== 超时控制 ====================
def run_with_timeout(func: Callable, args: tuple = (),
                     kwargs: dict | None = None, timeout: float = SYMPY_TIMEOUT) -> Any: ...

# ==================== 6 条 SymPy 规则求解器 ====================
def elementary_calculus(problem: str) -> Optional[str]: ...
def linear_algebra_symbolic(problem: str) -> Optional[str]: ...
def simple_residue(problem: str) -> Optional[str]: ...
def number_theory_arithmetic(problem: str) -> Optional[str]: ...
def inverse_integral_derivative(problem: str) -> Optional[str]: ...
def combinatorics_counting(problem: str) -> Optional[str]: ...

# ==================== 答案等价检查 ====================
def sympy_equivalent(pred: str, gold: str) -> Optional[bool]: ...
```
