"""
randomizer.py
-------------
Takes a problem template and a seed -> returns a concrete problem instance
with specific numbers filled in. Same seed always gives the same numbers
(so a student can reload without getting a different problem mid-session).
"""
import random
import re

try:
    from engine.safe_eval import SafeEvalError, safe_eval_number
except ImportError:
    from .safe_eval import SafeEvalError, safe_eval_number


def pick_variables(problem: dict, seed: int) -> dict:
    """
    Use the seed to pick one value from each variable's list.
    Also computes derived values (like a2 = a**2) if the problem defines them.
    """
    rng = random.Random(seed)
    chosen = {}

    for var_name, options in problem.get("variables", {}).items():
        chosen[var_name] = rng.choice(options)

    # Compute derived variables (e.g. {"a2": "a**2"})
    for derived_name, formula in problem.get("derived", {}).items():
        try:
            value = safe_eval_number(formula, chosen)
            chosen[derived_name] = int(value) if float(value).is_integer() else value
        except (SafeEvalError, SyntaxError, ValueError, ZeroDivisionError):
            chosen[derived_name] = "?"

    # Pre-compute a few common shorthand values used in hint templates
    a = chosen.get("a", 1)
    n = chosen.get("n", 1)
    b = chosen.get("b", 1)
    m = chosen.get("m", 1)
    val = chosen.get("val", 1)
    c = chosen.get("c", 0)

    chosen.setdefault("2a",   2 * a)
    chosen.setdefault("a*n",  a * n)
    chosen.setdefault("b*m",  b * m)
    chosen.setdefault("n-1",  n - 1)
    chosen.setdefault("m-1",  m - 1)
    chosen.setdefault("n+1",  n + 1)
    chosen.setdefault("a2",   a ** 2)

    return chosen


def render(template: str, variables: dict) -> str:
    """
    Replace {varname} placeholders in a template string with concrete values.
    Longer keys are substituted first to avoid partial replacements.
    """
    result = template
    for key in sorted(variables.keys(), key=len, reverse=True):
        result = result.replace("{" + str(key) + "}", str(variables[key]))
    return result


def get_instance(problem: dict, seed: int) -> dict:
    """
    Return a fully rendered problem instance ready to send to the browser.
    """
    variables = pick_variables(problem, seed)

    return {
        "id":            problem["id"],
        "course":        problem["course"],
        "topic":         problem["topic"],
        "difficulty":    problem["difficulty"],
        "pg_source":     problem.get("pg_source", ""),
        "pg_raw":        problem.get("pg_raw", ""),
        "question":      render(problem["template"], variables),
        "answer_prefix": render(problem.get("answer_prefix", "Answer ="), variables),
        "hints":         [render(h, variables) for h in problem.get("hints", [])],
        "variables":     variables,
        "seed":          seed,
        # These stay server-side for answer checking - not sent to browser
        "_answer_sympy": problem.get("answer_sympy", ""),
        "_answer_formula": problem.get("answer_formula", ""),
    }
