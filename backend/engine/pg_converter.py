"""
pg_converter.py
---------------
Best-effort parser for WeBWorK PG files.

It extracts simple random variables, common derived values, PGML/TEXT question
text, basic answer expressions, and metadata. Complex WeBWorK features such as
MultiAnswer checkers are not executed; they are flagged for manual review.
"""
import re


def convert(pg_code: str) -> dict:
    notes = []
    result = {
        "id": "converted-001",
        "course": "Math 1XX",
        "topic": "General",
        "difficulty": "medium",
        "pg_source": "uploaded.pg",
        "pg_raw": pg_code,
        "metadata": {},
        "pg_objects": {
            "formulas": {},
            "vectors": {},
            "points": {},
        },
        "variables": {},
        "derived": {},
        "hints": [],
        "answer_formula": "",
        "answer_sympy": "",
        "template": "",
        "answer_prefix": "Answer =",
        "requires_manual_review": False,
    }

    _extract_metadata(pg_code, result, notes)
    _extract_variables(pg_code, result, notes)
    _extract_nested_randoms(pg_code, result, notes)
    _extract_pg_objects(pg_code, result, notes)
    _extract_derived(pg_code, result, notes)
    _extract_answer(pg_code, result, notes)
    _extract_question(pg_code, result, notes)
    _guess_topic(pg_code, result, notes)
    _detect_manual_review_cases(pg_code, result, notes)

    result["conversion_notes"] = notes
    return result


def _extract_metadata(pg_code: str, result: dict, notes: list[str]) -> None:
    metadata = {}
    for key, value in re.findall(r"^#:%\s*([\w_]+)\s*=\s*(.+?)\s*$", pg_code, re.MULTILINE):
        metadata[key] = value.strip()

    if not metadata:
        notes.append("Info: No #:% metadata block found.")
        return

    result["metadata"] = metadata
    title = metadata.get("name")
    if title:
        result["title"] = title
        result["id"] = _slugify(title)
        notes.append(f"OK Metadata title: {title}")

    subject = metadata.get("subject", "")
    categories = metadata.get("categories", "")
    if subject:
        notes.append(f"OK Metadata subject: {subject}")
    if categories:
        notes.append(f"OK Metadata categories: {categories}")


def _extract_variables(pg_code: str, result: dict, notes: list[str]) -> None:
    pattern = re.compile(
        r"\$(\w+)\s*=\s*(?:non_zero_)?random\s*\(\s*(-?\d+)\s*,\s*(-?\d+)(?:\s*,\s*(-?\d+))?\s*\)",
        re.IGNORECASE,
    )
    for m in pattern.finditer(pg_code):
        name = m.group(1)
        lo = int(m.group(2))
        hi = int(m.group(3))
        step = int(m.group(4) or 1)
        _add_variable(result, notes, name, lo, hi, step, f"${name}")

    if not result["variables"]:
        notes.append("Warning: No direct random() variables found - problem may use fixed values.")


def _extract_nested_randoms(pg_code: str, result: dict, notes: list[str]) -> None:
    pattern = re.compile(
        r"\$(\w+)\s*=\s*(.+?random\s*\(\s*(-?\d+)\s*,\s*(-?\d+)(?:\s*,\s*(-?\d+))?\s*\).*?);",
        re.IGNORECASE,
    )
    for m in pattern.finditer(pg_code):
        name = m.group(1)
        expr = m.group(2).strip()
        lo = int(m.group(3))
        hi = int(m.group(4))
        step = int(m.group(5) or 1)

        if re.fullmatch(r"(?:non_zero_)?random\s*\(.+\)", expr, re.IGNORECASE):
            continue

        helper_name = f"{name}_delta"
        _add_variable(result, notes, helper_name, lo, hi, step, f"${name} nested random")
        formula = re.sub(r"(?:non_zero_)?random\s*\(.+?\)", helper_name, expr)
        formula = _perl_to_template_formula(formula)
        result["derived"][name] = formula
        notes.append(f"OK Nested random ${name}: derived as {formula}")


def _extract_pg_objects(pg_code: str, result: dict, notes: list[str]) -> None:
    formulas = result["pg_objects"]["formulas"]
    for name, _, value in re.findall(r"\$(\w+)\s*=\s*Formula\s*\(\s*(['\"])(.*?)\2\s*\)\s*;", pg_code, re.DOTALL):
        formulas[name] = _perl_to_python(value)
        notes.append(f"OK Formula object ${name}: {formulas[name]}")

    vectors = result["pg_objects"]["vectors"]
    for name, _, value in re.findall(r"\$(\w+)\s*=\s*Vector\s*\(\s*(['\"])(.*?)\2\s*\)\s*;", pg_code, re.DOTALL):
        vectors[name] = _perl_to_python(value)
        notes.append(f"OK Vector object ${name}: {vectors[name]}")

    points = result["pg_objects"]["points"]
    for name, value in re.findall(r"\$(\w+)\s*=\s*Point\s*\((.*?)\)\s*;", pg_code, re.DOTALL):
        points[name] = _perl_to_template_formula(value)
        notes.append(f"OK Point object ${name}: {points[name]}")


def _extract_derived(pg_code: str, result: dict, notes: list[str]) -> None:
    pattern = re.compile(r"\$(\w+)\s*=\s*([^;#\n]+);", re.IGNORECASE)
    known_vars = set(result["variables"].keys())
    known_derived = set(result["derived"].keys())

    for m in pattern.finditer(pg_code):
        name = m.group(1)
        formula = m.group(2).strip()

        if name in known_vars or name in known_derived:
            continue
        if "random(" in formula.lower():
            continue
        if re.search(r"\b(Formula|Vector|Point|MultiAnswer|Context|loadMacros)\b", formula):
            continue
        if not _looks_like_simple_expression(formula):
            continue

        py_formula = _perl_to_template_formula(formula)
        result["derived"][name] = py_formula
        notes.append(f"OK Derived variable ${name} = {py_formula}")


def _extract_answer(pg_code: str, result: dict, notes: list[str]) -> None:
    ans_block = re.search(
        r"ANS\s*\(\s*(?:num_cmp|fun_cmp|formula_cmp|Real)\s*\(\s*\"?([^\"\)]+)\"?\s*\)",
        pg_code,
        re.IGNORECASE | re.DOTALL,
    )
    if ans_block:
        raw = ans_block.group(1).strip().strip("\"'")
        py = _perl_to_python(raw)
        result["answer_formula"] = py
        result["answer_sympy"] = py
        notes.append(f"OK Answer from ANS block: {raw} -> {py}")
        return

    ans_var = re.search(r"\$ans\s*=\s*([^;]+);", pg_code, re.IGNORECASE)
    if ans_var:
        raw = ans_var.group(1).strip()
        py = _perl_to_python(raw)
        result["answer_formula"] = py
        result["answer_sympy"] = py
        notes.append(f"OK Answer from $ans: {raw} -> {py}")
        return

    formula_answer = _find_pgml_formula_answer(pg_code, result)
    if formula_answer:
        prefix, formula = formula_answer
        result["answer_prefix"] = prefix
        result["answer_formula"] = formula
        result["answer_sympy"] = formula
        notes.append(f"OK Answer inferred from PGML formula blank: {prefix} {formula}")
        return

    vector_answer = _find_multianswer_vector(pg_code)
    if vector_answer:
        result["answer_formula"] = vector_answer
        result["answer_sympy"] = vector_answer
        result["answer_prefix"] = "Answer ="
        result["requires_manual_review"] = True
        notes.append(f"Warning: MultiAnswer vector answer detected ({vector_answer}); checker needs manual review.")
        return

    notes.append("Warning: Could not auto-detect a simple answer. Set answer_formula manually.")


def _extract_question(pg_code: str, result: dict, notes: list[str]) -> None:
    block_type = "BEGIN_TEXT"
    block = re.search(r"BEGIN_TEXT\s*\n(.*?)END_TEXT", pg_code, re.DOTALL | re.IGNORECASE)
    if not block:
        block_type = "BEGIN_PGML"
        block = re.search(r"BEGIN_PGML\s*\n(.*?)END_PGML", pg_code, re.DOTALL | re.IGNORECASE)

    if block:
        result["template"] = _clean_pg_text(block.group(1), result)
        notes.append(f"OK Question text extracted from {block_type} block.")
    else:
        result["template"] = "TODO: manually enter the question text here"
        notes.append("Warning: No BEGIN_TEXT or BEGIN_PGML block found - add question text manually.")


def _guess_topic(pg_code: str, result: dict, notes: list[str]) -> None:
    low = pg_code.lower()
    metadata_text = " ".join(str(v).lower() for v in result.get("metadata", {}).values())
    haystack = f"{low} {metadata_text}"

    if any(k in haystack for k in ["double integral", "multivariable calculus"]):
        result["topic"] = "Double Integrals"
        result["course"] = "Math 215"
    elif any(k in haystack for k in ["parametric", "vector", "curve in space"]):
        result["topic"] = "Vectors"
        result["course"] = "Math 215"
    elif any(k in haystack for k in ["derivative", "d/dx", "chain rule", "product rule", "quotient rule"]):
        result["topic"] = "Derivatives"
        result["course"] = "Math 115"
    elif any(k in haystack for k in ["integral", "antiderivative", "\\int", "integrate"]):
        result["topic"] = "Integrals"
        result["course"] = "Math 115"
    elif any(k in haystack for k in ["lim_", "limit", "\\lim", "continuity"]):
        result["topic"] = "Limits"
        result["course"] = "Math 115"
    elif any(k in haystack for k in ["solve for", "inequality", "linear equation"]):
        result["topic"] = "Algebra"
        result["course"] = "Math 105"
    elif any(k in haystack for k in ["f(x)", "function", "domain", "range"]):
        result["topic"] = "Functions"
        result["course"] = "Math 105"

    notes.append(f"OK Detected topic: {result['topic']} ({result['course']})")


def _detect_manual_review_cases(pg_code: str, result: dict, notes: list[str]) -> None:
    flags = []
    if "MultiAnswer(" in pg_code:
        flags.append("MultiAnswer checker")
    if "checker" in pg_code and "sub {" in pg_code:
        flags.append("custom checker")
    if re.search(r"do\s*\{.*?random", pg_code, re.DOTALL):
        flags.append("conditional randomization")
    if "Context(" in pg_code or "Context()->" in pg_code:
        flags.append("custom parser context")

    if flags:
        result["requires_manual_review"] = True
        notes.append("Warning: Manual review required for: " + ", ".join(sorted(set(flags))) + ".")


def _find_pgml_formula_answer(pg_code: str, result: dict) -> tuple[str, str] | None:
    formulas = result["pg_objects"]["formulas"]
    for prefix, var_name in re.findall(r"([A-Za-z][A-Za-z0-9 _-]*=)\s*\[_\]\{\$(\w+)\}(?:\{\d+\})?", pg_code):
        if var_name in formulas:
            return prefix.strip(), formulas[var_name]
    return None


def _find_multianswer_vector(pg_code: str) -> str:
    match = re.search(r"MultiAnswer\s*\(\s*Vector\s*\(\s*(['\"])(.*?)\1\s*\)", pg_code, re.DOTALL)
    if match:
        return _perl_to_python(match.group(2))
    return ""


def _add_variable(result: dict, notes: list[str], name: str, lo: int, hi: int, step: int, label: str) -> None:
    step = step or 1
    if step < 0:
        step = abs(step)
    options = list(range(lo, hi + 1, step))
    if not options:
        options = [lo]
    if name not in result["variables"]:
        result["variables"][name] = options
        notes.append(f"OK Variable {label}: random({lo}, {hi}, {step}) -> {options}")


def _looks_like_simple_expression(expr: str) -> bool:
    return bool(re.fullmatch(r"[\s\w\$+\-*/().^]+", expr))


def _perl_to_python(expr: str) -> str:
    expr = expr.strip().strip("\"'")
    expr = re.sub(r"\$(\w+)", r"\1", expr)
    expr = expr.replace("^", "**")
    return expr


def _perl_to_template_formula(expr: str) -> str:
    expr = expr.strip().strip("\"'")
    expr = re.sub(r"\$(\w+)", r"\1", expr)
    expr = expr.replace("^", "**")
    return expr


def _clean_pg_text(text: str, result: dict | None = None) -> str:
    text = re.sub(r"\[_\]\{\$\w+\}(?:\{\d+\})?", "___", text)
    text = re.sub(r"\[___\]\{\$\w+\}(?:\{\d+\})?", "___", text)
    text = re.sub(r"\[\$\s*(\w+)\s*\]", lambda m: _object_for_template(m.group(1), result), text)
    text = re.sub(r"\$(\w+)", r"{\1}", text)

    text = re.sub(r"\[`{1,2}(.*?)`{1,2}\]", r"$\1$", text, flags=re.DOTALL)
    text = text.replace("[___]", "___")
    text = text.replace("[_]", "___")
    text = re.sub(r"\[([^\[\]\n]+)\]", r"\1", text)

    text = re.sub(r"\\\(\s*", "$", text)
    text = re.sub(r"\s*\\\)", "$", text)
    text = re.sub(r"\\\[\s*", "$$", text)
    text = re.sub(r"\s*\\\]", "$$", text)

    text = text.replace("_Instructions:_", "Instructions:")
    text = text.replace(" .", ".")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _object_for_template(name: str, result: dict | None) -> str:
    if not result:
        return "{" + name + "}"

    objects = result.get("pg_objects", {})
    for object_type in ("formulas", "vectors", "points"):
        value = objects.get(object_type, {}).get(name)
        if value is None:
            continue
        if object_type == "points":
            value = f"({value})"
        return _add_template_placeholders(value, result)

    return "{" + name + "}"


def _add_template_placeholders(expr: str, result: dict) -> str:
    names = sorted(
        set(result.get("variables", {}).keys()) | set(result.get("derived", {}).keys()),
        key=len,
        reverse=True,
    )
    for name in names:
        expr = re.sub(rf"\b{re.escape(name)}\b", "{" + name + "}", expr)
    return expr


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "converted-001"
