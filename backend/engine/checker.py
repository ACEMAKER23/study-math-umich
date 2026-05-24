"""
checker.py - supports single-variable (105/115) and two-variable (215) expressions.

Methods in order:
  1. Symbolic (SymPy)       - catches algebraically equivalent forms
  2. Numeric sampling       - tests both expressions at 5 (x,y) points
  3. Constant comparison    - for plain numbers (limits, vectors, algebra)
  4. Normalized string      - last resort
"""
import re, math
from sympy import sympify, simplify, symbols, SympifyError

try:
    from engine.randomizer import render
    from engine.safe_eval import SafeEvalError, safe_eval_number
except ImportError:
    from .randomizer import render
    from .safe_eval import SafeEvalError, safe_eval_number

x, y = symbols('x y')

def _normalize(expr: str, variables: dict) -> str:
    for k in sorted(variables.keys(), key=len, reverse=True):
        expr = expr.replace(str(k), str(variables[k]))
    expr = expr.replace("^", "**")
    expr = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', expr)
    expr = re.sub(r'([a-zA-Z])(\d)', r'\1*\2', expr)
    return expr

def _numeric_value(expr: str, xv: float, yv: float) -> float | None:
    try:
        r = safe_eval_number(expr, {"x": xv, "y": yv, "C": 0})
        if isinstance(r, (int, float)) and math.isfinite(r):
            return float(r)
    except (SafeEvalError, SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        pass
    return None

def _correct_expression(problem: dict, variables: dict) -> str:
    if problem.get("answer_sympy"):
        return render(problem["answer_sympy"], variables)
    return _normalize(problem.get("answer_formula", ""), variables)

def check_answer(problem: dict, variables: dict, student_answer: str) -> dict:
    correct_expr    = _correct_expression(problem, variables)
    student_expr    = _normalize(student_answer.strip(), {})

    # 1. Symbolic
    try:
        if simplify(sympify(correct_expr) - sympify(student_expr)) == 0:
            return _pass("Correct! Great work.", "symbolic", correct_expr)
    except (SympifyError, Exception):
        pass

    # 2. Numeric sampling
    test_points = [(1.0,1.0),(2.0,3.0),(3.0,7.0),(5.0,2.0),(7.0,4.0)]
    c_vals = [_numeric_value(correct_expr, xv, yv) for xv, yv in test_points]
    s_vals = [_numeric_value(student_expr, xv, yv) for xv, yv in test_points]

    if None not in c_vals and None not in s_vals:
        # Detect if expression is constant (same value at all points)
        c_is_const = len(set(round(v,8) for v in c_vals)) == 1
        s_is_const = len(set(round(v,8) for v in s_vals)) == 1

        if c_is_const and s_is_const:
            # Both constants - use generous tolerance for rounded decimal answers
            tol = max(0.01, abs(c_vals[0]) * 0.005)
            if abs(c_vals[0] - s_vals[0]) <= tol:
                return _pass("Correct!", "numeric_constant", correct_expr)
            else:
                return _fail(correct_expr)
        else:
            # Expression with x/y - tight tolerance
            tol = 1e-6
            if all(abs(cv-sv) <= max(tol, abs(cv)*tol) for cv,sv in zip(c_vals,s_vals)):
                return _pass("Correct! Great work.", "numeric", correct_expr)
            else:
                return _fail(correct_expr)

    # 3. String fallback
    def clean(s): return s.lower().replace(" ","").replace("**","^")
    if clean(student_expr) == clean(correct_expr):
        return _pass("Correct!", "string", correct_expr)

    return {
        "correct": False,
        "correct_answer": correct_expr,
        "feedback": "Couldn't parse your answer. For expressions use: 6*x**2 or 3*x*y",
        "method": "parse_error"
    }

def _pass(msg, method, correct):
    return {"correct": True,  "correct_answer": correct, "feedback": msg, "method": method}
def _fail(correct):
    return {"correct": False, "correct_answer": correct, "feedback": "Not quite - check your work and try again.", "method": "numeric"}
