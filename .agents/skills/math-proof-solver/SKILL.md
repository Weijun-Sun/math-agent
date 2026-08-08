---
name: math-proof-solver
description: >
  Apply Danus Fact-Graph reasoning and Python SymPy logic verification to prove 
  university-level advanced math theorems. Use this skill whenever the prompt asks to 
  "prove", "show that", "demonstrate", or involves Abstract Algebra, Topology, 
  Differential Geometry, Real Analysis, or Measure Theory proofs.
---

# 纯数学证明题解题规范 (Danus + Python 符号防护模式)

## 核心执行原则
1. **原子化事实图谱 (Fact-Graph)**：
   - 每次推理只推导 1 个原子级 Claim（引理）。
   - 格式必须包含：`[[CLAIM_BEGIN]] ... [[CLAIM_END]]`。
2. **渐进式学科知识加载**：
   - 若属于抽象代数，优先查阅 `references/abstract_algebra_traps.md`。
   - 若属于数学分析/拓扑，优先查阅 `references/real_analysis_traps.md`。
3. **纯 Python 确定性符号校验**：
   - 推导中的任何代数恒等式，必须自动调用 `scripts/sympy_proof_guard.py` 验证。
   - 若验证通过，将 Claim 存入已验证图谱；若出现反例攻击失败，携带反例强制重新推导。

## 禁用声明
- 本 Skill 严禁依赖任何 Lean/Coq 代码，所有验证 100% 在 Python/SymPy 生态内闭环。
