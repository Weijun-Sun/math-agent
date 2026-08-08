# scripts/sympy_proof_guard.py - 纯 Python 符号恒等性与数值反例攻击脚本
import sys
import json
import sympy as sp

def verify_claim(lhs_str, rhs_str):
    try:
        lhs = sp.sympify(lhs_str)
        rhs = sp.sympify(rhs_str)
        diff = sp.simplify(lhs - rhs)
        if diff == 0:
            return {"valid": True, "reason": "SymPy 符号化简恒等"}
        
        for val in [0, 1, -1, sp.I]:
            v_lhs = lhs.subs('x', val)
            v_rhs = rhs.subs('x', val)
            if v_lhs != v_rhs:
                return {"valid": False, "reason": f"在 x={val} 处反例测试失败: LHS={v_lhs}, RHS={v_rhs}"}
        return {"valid": True, "reason": "数值采样验证通过"}
    except Exception as e:
        return {"valid": False, "reason": f"解析异常: {str(e)}"}

if __name__ == "__main__":
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
        res = verify_claim(data.get('lhs', ''), data.get('rhs', ''))
        print(json.dumps(res, ensure_ascii=False))
