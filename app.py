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
            "message": f"Файл не найден: {template_path}"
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


@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({"error": "bad_request", "message": "Ожидается JSON"}), 400
    name = str(data.get("name", "")).strip()
    grade = str(data.get("grade", "")).strip()
    question = str(data.get("question", "")).strip()
    if not question:
        return jsonify({"error": "validation", "message": "Вопрос не может быть пустым"}), 400
    app.logger.info("Feedback: name=%s grade=%s question=%s", name, grade, question)
    return jsonify({"status": "ok", "message": "Спасибо! Вопрос получен."}), 200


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
