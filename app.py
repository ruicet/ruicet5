import html
import json
import os
import urllib.error
import urllib.parse
import urllib.request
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


def send_to_telegram(text: str) -> tuple[bool, str]:
    token = os.environ.get("TG_BOT_TOKEN")
    chat_id = os.environ.get("TG_CHAT_ID")
    if not token or not chat_id:
        return False, "TG_BOT_TOKEN или TG_CHAT_ID не заданы в Environment Render"

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": text[:4000],
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200 and '"ok":true' in body:
                return True, ""
            return False, f"Telegram HTTP {resp.status}: {body[:300]}"
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return False, f"Telegram HTTPError {exc.code}: {body[:300]}"
    except Exception as exc:
        return False, f"Ошибка запроса к Telegram: {exc}"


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

    name = str(data.get("name", "")).strip()[:100]
    grade = str(data.get("grade", "")).strip()[:50]
    contact = str(data.get("contact", "")).strip()[:150]
    question = str(data.get("question", "")).strip()[:2000]

    if not question:
        return jsonify({"error": "validation", "message": "Вопрос не может быть пустым"}), 400
    if not contact:
        return jsonify({"error": "validation", "message": "Укажите контакт для ответа (Telegram, ВК или email)"}), 400

    safe_name = html.escape(name or "не указано")
    safe_grade = html.escape(grade or "не указан")
    safe_contact = html.escape(contact)
    safe_question = html.escape(question)

    text = (
        "📩 <b>Новый вопрос с карты</b>\n"
        f"👤 Имя: {safe_name}\n"
        f"🎓 Класс: {safe_grade}\n"
        f"📬 Контакт для ответа: {safe_contact}\n"
        f"❓ Вопрос: {safe_question}"
    )

    sent, error = send_to_telegram(text)
    app.logger.info("Feedback telegram_sent=%s error=%s contact=%s", sent, error, contact)

    if not sent:
        return jsonify({
            "error": "telegram_send_failed",
            "message": f"Не удалось отправить вопрос в Telegram: {error}"
        }), 502

    return jsonify({
        "status": "ok",
        "message": "Спасибо! Вопрос отправлен. Ответ придёт на указанный вами контакт."
    }), 200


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
