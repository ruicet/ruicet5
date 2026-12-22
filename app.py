import json
import os
from pathlib import Path
from flask import Flask, jsonify, render_template, request, abort

app = Flask(__name__)

DATA_FILE = Path(__file__).parent / "data" / "institutions.json"


def load_institutions():
    with DATA_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


@app.route("/")
def index():
    institutions = load_institutions()
    return render_template("index.html", institutions=institutions)


@app.route("/api/institutions")
def api_institutions():
    institutions = load_institutions()

    type_filter = request.args.get("type")
    if type_filter is not None:
        if type_filter not in {"university", "college"}:
            return jsonify({
                "error": "invalid_type",
                "message": "Параметр type должен быть 'university' или 'college'"
            }), 400
        institutions = [i for i in institutions if i["type"] == type_filter]

    q = request.args.get("q")
    if q is not None:
        if not isinstance(q, str) or not q.strip():
            return jsonify({
                "error": "invalid_query",
                "message": "Параметр q должен быть непустой строкой"
            }), 400
        q_lower = q.strip().lower()
        institutions = [i for i in institutions if q_lower in i["name"].lower()]

    return jsonify(institutions)


@app.route("/api/institutions/<institution_id>")
def api_institution(institution_id):
    if not isinstance(institution_id, str) or not institution_id.strip():
        abort(400)
    institutions = load_institutions()
    found = next((i for i in institutions if i["id"] == institution_id), None)
    if found is None:
        return jsonify({
            "error": "not_found",
            "message": f"Учреждение с id={institution_id!r} не найдено"
        }), 404
    return jsonify(found)


@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"}), 200


@app.errorhandler(400)
def bad_request(_):
    return jsonify({"error": "bad_request", "message": "Некорректный запрос"}), 400


@app.errorhandler(404)
def not_found(_):
    return jsonify({"error": "not_found", "message": "Ресурс не найден"}), 404


@app.errorhandler(405)
def method_not_allowed(_):
    return jsonify({"error": "method_not_allowed", "message": "Метод не поддерживается"}), 405


@app.errorhandler(500)
def internal_error(_):
    return jsonify({"error": "internal_error", "message": "Внутренняя ошибка сервера"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=False)
