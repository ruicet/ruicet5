import json
import os
from pathlib import Path
from flask import Flask, jsonify, render_template, request, abort

BASE_DIR = Path(__file__).parent
DATA_FILE = BASE_DIR / "data" / "institutions.json"
TEMPLATE_DIR = BASE_DIR / "templates"

app = Flask(__name__, template_folder=str(TEMPLATE_DIR))


def load_institutions():
    with DATA_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Корневой элемент institutions.json должен быть массивом")
    return data


@app.route("/")
def index():
    template_path = TEMPLATE_DIR / "index.html"
    if not template_path.exists():
        return jsonify({
            "error": "template_not_found",
            "message": f"Файл не найден: {template_path}. Убедитесь, что в репозитории есть папка templates с файлом index.html"
        }), 500
    try:
        institutions = load_institutions()
        return render_template("index.html", institutions=institutions)
    except json.JSONDecodeError as exc:
        return jsonify({
            "error": "invalid_json",
            "message": f"Ошибка в data/institutions.json: {exc.msg} (строка {exc.lineno})"
        }), 500
    except Exception as exc:
        app.logger.exception("Ошибка загрузки данных")
        return jsonify({"error": "internal_error", "message": str(exc)}), 500


@app.route("/api/institutions")
def api_institutions():
    try:
        institutions = load_institutions()
    except Exception as exc:
        return jsonify({"error": "internal_error", "message": str(exc)}), 500

    type_filter = request.args.get("type")
    if type_filter is not None:
        if type_filter not in {"university", "college"}:
            return jsonify({
                "error": "invalid_type",
                "message": "Параметр type должен быть 'university' или 'college'"
            }), 400
        institutions = [i for i in institutions if i.get("type") == type_filter]

    q = request.args.get("q")
    if q is not None:
        if not isinstance(q, str) or not q.strip():
            return jsonify({
                "error": "invalid_query",
                "message": "Параметр q должен быть непустой строкой"
            }), 400
        q_lower = q.strip().lower()
        institutions = [i for i in institutions if q_lower in i.get("name", "").lower()]

    return jsonify(institutions)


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
