"""
app.py - Michigan Math Practice: Flask backend
"""
import json, os, random, sys
from flask import Flask, request, jsonify, render_template, send_from_directory

sys.path.insert(0, os.path.dirname(__file__))
from engine.randomizer  import get_instance, pick_variables
from engine.checker     import check_answer
from engine.pg_converter import convert

app = Flask(__name__)

# -- Load all problems at startup ---------------------------------------------
PROBLEMS: dict[str, dict] = {}

def load_problems():
    folder = os.path.join(os.path.dirname(__file__), "problems")
    for fname in sorted(os.listdir(folder)):
        if fname.endswith(".json"):
            with open(os.path.join(folder, fname)) as f:
                for p in json.load(f):
                    PROBLEMS[p["id"]] = p

load_problems()

def api_error(message: str, status: int = 400, code: str = "bad_request", details=None):
    payload = {"error": message, "code": code}
    if details:
        payload["details"] = details
    return jsonify(payload), status

def read_json_body(required_fields: list[str] | None = None):
    data = request.get_json(silent=True)
    if data is None:
        return None, api_error(
            "Request body must be a valid JSON object.",
            400,
            "invalid_json",
        )
    if not isinstance(data, dict):
        return None, api_error(
            "Request body must be a JSON object.",
            400,
            "invalid_json",
        )

    missing = []
    for field in required_fields or []:
        value = data.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)

    if missing:
        return None, api_error(
            "Missing required JSON field.",
            400,
            "missing_field",
            {"fields": missing},
        )

    return data, None

def require_string_fields(data: dict, fields: list[str]):
    invalid = []
    for field in fields:
        if not isinstance(data.get(field), str):
            invalid.append(field)

    if invalid:
        return api_error(
            "JSON field must be a string.",
            400,
            "invalid_field_type",
            {"fields": invalid},
        )

    return None

def parse_seed(value, default=None):
    if value is None or value == "":
        return default, None
    try:
        return int(value), None
    except (TypeError, ValueError):
        return None, api_error(
            "Seed must be an integer.",
            400,
            "invalid_seed",
        )

# -- Pages --------------------------------------------------------------------
@app.route("/")
def home():        return render_template("index.html")

@app.route("/practice")
def practice():    return render_template("practice.html")

@app.route("/browse")
def browse():      return render_template("browse.html")

@app.route("/converter")
def converter():   return render_template("converter.html")

@app.route("/<path:filename>")
def static_root_file(filename):
    if filename.startswith("google") and filename.endswith(".html"):
        return send_from_directory(app.static_folder, filename)
    return api_error("Not found.", 404, "not_found")

# -- API: course + topic list -------------------------------------------------
@app.route("/api/courses")
def api_courses():
    courses = {}
    for p in PROBLEMS.values():
        c, t = p["course"], p["topic"]
        courses.setdefault(c, set()).add(t)
    return jsonify({c: sorted(topics) for c, topics in sorted(courses.items())})

# -- API: problem list (filterable) -------------------------------------------
@app.route("/api/problems")
def api_problems():
    course = request.args.get("course", "")
    topic  = request.args.get("topic",  "")
    out = []
    for p in PROBLEMS.values():
        if course and p["course"] != course: continue
        if topic  and p["topic"]  != topic:  continue
        out.append({
            "id":         p["id"],
            "course":     p["course"],
            "topic":      p["topic"],
            "difficulty": p["difficulty"],
            "pg_source":  p.get("pg_source", ""),
            "preview":    p["template"][:80] + "..." if len(p["template"]) > 80 else p["template"],
        })
    return jsonify(out)

# -- API: get one problem instance --------------------------------------------
@app.route("/api/problem/<problem_id>")
def api_problem(problem_id):
    p = PROBLEMS.get(problem_id)
    if not p:
        return api_error("Problem not found.", 404, "problem_not_found")

    seed, error = parse_seed(request.args.get("seed"), random.randint(1, 99999))
    if error:
        return error

    instance = get_instance(p, seed)
    # Strip private keys before sending to browser
    instance.pop("_answer_sympy",   None)
    instance.pop("_answer_formula", None)
    return jsonify(instance)

# -- API: check answer ---------------------------------------------------------
@app.route("/api/check", methods=["POST"])
def api_check():
    data, error = read_json_body(["problem_id", "seed", "answer"])
    if error:
        return error

    error = require_string_fields(data, ["problem_id", "answer"])
    if error:
        return error

    problem_id     = data.get("problem_id", "")
    seed, error    = parse_seed(data.get("seed"))
    if error:
        return error

    student_answer = data.get("answer", "").strip()

    p = PROBLEMS.get(problem_id)
    if not p:
        return api_error("Problem not found.", 404, "problem_not_found")

    variables = pick_variables(p, seed)
    result    = check_answer(p, variables, student_answer)
    return jsonify(result)

# -- API: PG -> JSON converter --------------------------------------------------
@app.route("/api/convert", methods=["POST"])
def api_convert():
    data, error = read_json_body(["pg_code"])
    if error:
        return error

    error = require_string_fields(data, ["pg_code"])
    if error:
        return error

    pg_code = data.get("pg_code", "").strip()
    return jsonify(convert(pg_code))

# -- Run -----------------------------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "").lower() in {"1", "true", "yes"}
    app.run(debug=debug, host="0.0.0.0", port=port)
