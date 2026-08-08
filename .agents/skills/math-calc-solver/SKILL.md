---
name: math-calc-solver
description: >
  Solve advanced mathematical calculations, ODEs, PDEs, matrix computations, 
  and integrals using deterministic SymPy script execution. Use this skill whenever 
  the prompt asks to "calculate", "compute", "find integral", or "solve ODE".
---

# 高阶数学计算题解题规范 (SymPy 确定性求解模式)

## 核心执行原则
1. **代码生成优先**：
   - 面对复杂的微积分、矩阵特征值或微分方程求解，强制输出 Python SymPy 代码块。
2. **确定性脚本化简**：
   - 自动调用 `scripts/sympy_calculator.py` 执行计算并化简分式。
3. **拒绝浮点近似**：
   - 优先保留极简精确分数或根式表达式（如 1/2, sqrt(2)/3），避免产生与标准答案冲突的浮点数。
