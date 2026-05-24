"""
Restricted arithmetic evaluator for problem formulas and numeric checks.

This intentionally supports only the expression features used by the problem
bank and student numeric answers: numbers, variables, arithmetic operators,
and a small set of math functions/constants.
"""
import ast
import math
import operator


class SafeEvalError(ValueError):
    pass


_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "log": math.log,
    "sqrt": math.sqrt,
    "abs": abs,
}

_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}


def safe_eval_number(expr: str, variables: dict | None = None) -> float | int:
    tree = ast.parse(expr, mode="eval")
    return _eval_node(tree.body, variables or {})


def _eval_node(node, variables: dict):
    if isinstance(node, ast.Constant):
        if type(node.value) in (int, float):
            return node.value
        raise SafeEvalError("Only numeric constants are allowed.")

    if isinstance(node, ast.Name):
        if node.id in variables:
            value = variables[node.id]
            if type(value) in (int, float):
                return value
            raise SafeEvalError(f"Variable {node.id} is not numeric.")
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise SafeEvalError(f"Unknown name: {node.id}")

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _BIN_OPS:
            raise SafeEvalError("Operator is not allowed.")
        return _BIN_OPS[op_type](
            _eval_node(node.left, variables),
            _eval_node(node.right, variables),
        )

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _UNARY_OPS:
            raise SafeEvalError("Unary operator is not allowed.")
        return _UNARY_OPS[op_type](_eval_node(node.operand, variables))

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
            raise SafeEvalError("Function is not allowed.")
        if node.keywords:
            raise SafeEvalError("Keyword arguments are not allowed.")
        args = [_eval_node(arg, variables) for arg in node.args]
        return _FUNCTIONS[node.func.id](*args)

    raise SafeEvalError("Expression element is not allowed.")
