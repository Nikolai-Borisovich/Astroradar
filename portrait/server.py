"""Локальная страница: тесты характера и окна даты рождения в Москве."""

import json
import threading
import traceback
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from synastry.chart import assert_reference
from synastry.places import TimeInputError
from synastry.server import respond as partner_respond
from synastry.tables import BODIES, SIGNS

from portrait.questions import assert_questions, public_tests
from portrait.scan import SearchStopped, assert_control_chart, day_hours, search
from portrait.score import (
    ELEMENTS,
    AnswerError,
    portrait_from_weights,
    reading_for,
    weights_from_answers,
    weights_from_signs,
)

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent
INDEX = ROOT / "index.html"
PARTNER_INDEX = ROOT.parent / "synastry" / "index.html"
STATIC = {
    "/sky.css": (SITE / "sky.css", "text/css; charset=utf-8"),
    "/sky.js": (SITE / "sky.js", "text/javascript; charset=utf-8"),
}
HOST = "127.0.0.1"
PORT = 8766

_lock = threading.Lock()
_cancel = threading.Event()
_job = {
    "running": False,
    "progress": 0.0,
    "message": "",
    "result": None,
    "error": None,
    "stopped": False,
    "weights": None,
    "start": None,
    "end": None,
}


def _parse_date(value, label):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise TimeInputError(f"{label}: нужна дата в формате ГГГГ-ММ-ДД.") from None


def _read_json(handler):
    length = int(handler.headers.get("Content-Length") or 0)
    raw = handler.rfile.read(length) if length else b"{}"
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise TimeInputError("Не удалось прочитать ответ.") from exc
    if not isinstance(payload, dict):
        raise TimeInputError("Не удалось прочитать ответ.")
    return payload


def _start_job(payload):
    start = _parse_date(payload.get("start"), "Начало поиска")
    end = _parse_date(payload.get("end"), "Конец поиска")
    try:
        if payload.get("signs"):
            weights = weights_from_signs(payload.get("signs"))
        else:
            weights = weights_from_answers(payload.get("answers") or {})
    except AnswerError as exc:
        raise TimeInputError(str(exc)) from exc

    with _lock:
        if _job["running"]:
            raise TimeInputError("Расчёт уже идёт. Дождитесь окончания или остановите его.")
        _job.update(
            running=True,
            progress=0.0,
            message="Собираю веса",
            result=None,
            error=None,
            stopped=False,
            weights=weights,
            start=start,
            end=end,
        )
        _cancel.clear()

    def progress(fraction, message):
        with _lock:
            _job["progress"] = fraction
            _job["message"] = message

    def worker():
        try:
            found = search(weights, start, end, progress, _cancel.is_set)
            found["portrait"] = portrait_from_weights(weights)
            with _lock:
                _job["result"] = found
                _job["progress"] = 1.0
                _job["message"] = "Готово"
        except SearchStopped:
            with _lock:
                _job["stopped"] = True
                _job["result"] = None
                _job["error"] = None
                _job["message"] = "Расчёт остановлен"
        except Exception as exc:
            traceback.print_exc()
            with _lock:
                _job["error"] = str(exc) or "Расчёт прервался."
        finally:
            with _lock:
                _job["running"] = False

    threading.Thread(target=worker, daemon=True).start()
    return {"started": True}


def _status():
    with _lock:
        return {
            "running": _job["running"],
            "progress": _job["progress"],
            "message": _job["message"],
            "result": _job["result"],
            "error": _job["error"],
            "stopped": _job["stopped"],
        }


def _reading(payload):
    try:
        return reading_for(payload.get("key"), payload.get("answers") or {})
    except AnswerError as exc:
        raise TimeInputError(str(exc)) from exc


def _one_day(payload):
    day = _parse_date(payload.get("date"), "День")
    with _lock:
        if _job["running"]:
            raise TimeInputError("Расчёт ещё идёт.")
        weights = _job["weights"]
        start = _job["start"]
        end = _job["end"]
    if not weights or start is None:
        raise TimeInputError("Сначала запустите поиск.")
    if day < start or day > end:
        raise TimeInputError("Этот день вне выбранных лет.")
    return day_hours(weights, day)


def _request_stop():
    with _lock:
        running = _job["running"]
        if running:
            _job["message"] = "Останавливаю"
    if running:
        _cancel.set()
    return {"stopping": running}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}")

    def _send(self, code, body, content_type):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, payload):
        self._send(code, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlparse(self.path).path
        if path in STATIC:
            file_path, content_type = STATIC[path]
            self._send(200, file_path.read_bytes(), content_type)
            return
        if path in ("/partner", "/partner/"):
            self._send(200, PARTNER_INDEX.read_text(encoding="utf-8"), "text/html; charset=utf-8")
            return
        if path.startswith("/partner/api/"):
            code, payload = partner_respond("GET", path[len("/partner"):])
            self._json(code, payload)
            return
        if path in ("/", "/index.html"):
            self._send(200, INDEX.read_text(encoding="utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/tests":
            self._json(200, {
                "tests": public_tests(),
                "signs": list(SIGNS),
                "elements": [{"key": item["key"], "title": item["title"]} for item in ELEMENTS],
                "bodies": [{"key": body.key, "title": body.title} for body in BODIES],
            })
            return
        if path == "/api/status":
            self._json(200, _status())
            return
        self._json(404, {"error": "Нет такой страницы."})

    def do_POST(self):
        path = urlparse(self.path).path
        if path.startswith("/partner/api/"):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            code, payload = partner_respond("POST", path[len("/partner"):], raw)
            self._json(code, payload)
            return
        routes = {
            "/api/search": _start_job,
            "/api/reading": _reading,
            "/api/day": _one_day,
            "/api/stop": lambda _payload: _request_stop(),
        }
        if path not in routes:
            self._json(404, {"error": "Нет такой страницы."})
            return
        try:
            payload = _read_json(self)
            self._json(200, routes[path](payload))
        except TimeInputError as exc:
            self._json(400, {"error": str(exc)})
        except Exception as exc:
            traceback.print_exc()
            self._json(500, {"error": str(exc) or "Не удалось посчитать."})


def main():
    assert_questions()
    assert_reference()
    print("Проверяю контрольный момент 1 января 2000, Москва…", flush=True)
    assert_control_chart()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Откройте в браузере: http://{HOST}:{PORT}", flush=True)
    print("Город: Москва. Шаг прохода: 20 минут.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
