# scripts/sympy_calculator.py - 符号计算与表达式化简脚本
import sys
import json
import sympy as sp

def calculate_expr(expr_str):
    try:
        expr = sp.sympify(expr_str)
        simplified = sp.simplify(expr)
        return {"success": True, "result": str(simplified), "latex": sp.latex(simplified)}
    except Exception as e:
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
        res = calculate_expr(data.get('expr', ''))
        print(json.dumps(res, ensure_ascii=False))
