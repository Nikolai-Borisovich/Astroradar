"""Локальная страница: дата рождения и лучшие интервалы совпадения."""

import json
import threading
import traceback
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from synastry.chart import assert_reference, jd_from_utc, longitudes, positions_payload
from synastry.comments import assert_lines, readings_for
from synastry.places import AmbiguousTime, CITIES, TimeInputError, resolve_local
from synastry.search import SearchStopped, search
from synastry.tables import LINKS, SIGNS, assert_preferences, explain, man_and_woman, score_both

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent
INDEX = ROOT / "index.html"
STATIC = {
    "/sky.css": (SITE / "sky.css", "text/css; charset=utf-8"),
    "/sky.js": (SITE / "sky.js", "text/javascript; charset=utf-8"),
}
HOST = "127.0.0.1"
PORT = 8765

_lock = threading.Lock()
_cancel = threading.Event()
_job = {
    "running": False,
    "progress": 0.0,
    "message": "",
    "result": None,
    "error": None,
    "natal": None,
    "natal_lons": None,
    "scan_lons": None,
    "stopped": False,
    "grid": None,
    "seeker": "man",
}


def _parse_date(value, label):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise TimeInputError(f"{label}: нужна дата в формате ГГГГ-ММ-ДД.")


def _parse_time(value):
    if not value or not isinstance(value, str):
        raise TimeInputError("Укажите время рождения.")
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value.strip(), fmt).time()
        except ValueError:
            continue
    raise TimeInputError("Время нужно в виде ЧЧ:ММ.")


def _public_option(info):
    return {
        "fold": info["fold"],
        "offset": info["offset"],
        "local": info["local"],
        "utc": info["utc"],
    }


def _meta():
    return {
        "signs": SIGNS,
        "cities": [
            {"key": key, "title": city["title"]}
            for key, city in CITIES.items()
        ],
        "links": [link.to_dict() for link in LINKS],
        "coarse_minutes": 5,
    }


def _seeker(payload):
    value = payload.get("seeker") or "man"
    if value not in ("man", "woman"):
        raise TimeInputError("Укажите, кто ищет партнёра: мужчина или женщина.")
    return value


def _start_job(payload):
    birth_date = _parse_date(payload.get("date"), "Дата рождения")
    birth_time = _parse_time(payload.get("time"))
    start = _parse_date(payload.get("start"), "Начало поиска")
    end = _parse_date(payload.get("end"), "Конец поиска")
    city_key = payload.get("city") or "moscow"
    try:
        city = CITIES[city_key]
    except KeyError:
        raise TimeInputError("Выберите город из списка.")

    if end < start:
        raise TimeInputError("Конец поиска раньше начала.")
    try:
        limit = start.replace(year=start.year + 5)
    except ValueError:
        limit = start.replace(year=start.year + 5, day=28)
    if end > limit:
        raise TimeInputError("Диапазон длиннее 5 лет. Сузьте годы поиска.")

    seeker = _seeker(payload)
    fold = payload.get("fold")
    if fold is not None and fold != "":
        fold = int(fold)
    else:
        fold = None

    try:
        moment = resolve_local(birth_date, birth_time, city["tz"], fold)
    except AmbiguousTime as exc:
        return {
            "need_choice": True,
            "options": [_public_option(item) for item in exc.options],
        }

    natal_lons = longitudes(
        jd_from_utc(moment["utc_dt"]),
        city["lat"],
        city["lon"],
    )
    natal = {
        "city": city["title"],
        "local": moment["local"],
        "utc": moment["utc"],
        "offset": moment["offset"],
        "bodies": positions_payload(natal_lons),
    }
    if fold is not None:
        natal["note"] = (
            "Этот час наступил дважды из-за перевода часов. "
            f"Взят проход со смещением {moment['offset']}."
        )

    with _lock:
        if _job["running"]:
            raise TimeInputError("Расчёт уже идёт. Дождитесь окончания.")
        _job.update(
            running=True,
            progress=0.0,
            message="Считаю вашу карту",
            result=None,
            error=None,
            natal=natal,
            natal_lons=natal_lons,
            scan_lons=None,
            stopped=False,
            grid=None,
            seeker=seeker,
        )
        _cancel.clear()

    def progress(fraction, message, scan=None):
        with _lock:
            _job["progress"] = fraction
            _job["message"] = message
            if scan is not None:
                _job["scan_lons"] = scan["longitudes"]

    def worker():
        try:
            found = search(
                natal_lons,
                city["lat"],
                city["lon"],
                city["tz"],
                start,
                end,
                progress,
                _cancel.is_set,
                deep=payload.get("deep", True) is not False,
                seeker=seeker,
            )
            found["natal"] = natal
            grid = found.pop("_grid")
            grid["natal_lons"] = natal_lons
            with _lock:
                _job["result"] = found
                _job["grid"] = grid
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
        natal_lons = _job["natal_lons"]
        scan_lons = _job["scan_lons"]
        readings = (
            readings_for(natal_lons, scan_lons, _job["seeker"])
            if natal_lons is not None else None
        )
        return {
            "running": _job["running"],
            "progress": _job["progress"],
            "message": _job["message"],
            "result": _job["result"],
            "error": _job["error"],
            "natal": _job["natal"],
            "readings": readings,
            "stopped": _job["stopped"],
        }


def _rank_person(payload):
    """Место одной минуты рождения среди сетки последнего законченного поиска."""
    birth_date = _parse_date(payload.get("date"), "Дата человека")
    birth_time = _parse_time(payload.get("time"))
    city_key = payload.get("city") or "moscow"
    try:
        city = CITIES[city_key]
    except KeyError:
        raise TimeInputError("Выберите город из списка.")
    fold = payload.get("fold")
    if fold is not None and fold != "":
        fold = int(fold)
    else:
        fold = None
    try:
        moment = resolve_local(birth_date, birth_time, city["tz"], fold)
    except AmbiguousTime as exc:
        return {
            "need_choice": True,
            "options": [_public_option(item) for item in exc.options],
        }

    with _lock:
        if _job["running"]:
            raise TimeInputError("Поиск ещё идёт. Место можно смотреть после него.")
        grid = _job["grid"]
        if not grid:
            raise TimeInputError("Сначала найдите интервалы по диапазону.")
        natal_lons = grid["natal_lons"]
        seeker = grid.get("seeker") or "man"
        scores = grid["scores_with"] if payload.get("asc") else grid["scores_without"]
        start_utc = grid["start_utc"]
        end_utc = grid["end_utc"]

    their_lons = longitudes(jd_from_utc(moment["utc_dt"]), city["lat"], city["lon"])
    include_asc = bool(payload.get("asc"))
    man, woman = man_and_woman(natal_lons, their_lons, seeker)
    with_asc, without = score_both(man, woman)
    value = with_asc if include_asc else without
    shown = round(value, 1)
    better = 0
    tied = 0
    for score in scores:
        rounded = round(score, 1)
        if rounded > shown:
            better += 1
        elif rounded == shown:
            tied += 1
    their_utc = moment["utc_dt"]
    inside = start_utc <= their_utc < end_utc
    _total, parts = explain(man, woman, include_asc, seeker)
    return {
        "score": shown,
        "place": better + 1,
        "better": better,
        "total": len(scores),
        "tied": tied,
        "inside": inside,
        "asc": include_asc,
        "city": city["title"],
        "local": moment["local"],
        "offset": moment["offset"],
        "utc": moment["utc"],
        "bodies": positions_payload(their_lons),
        "seeker": seeker,
        "links": [
            {
                "title": part["title"],
                "mine_sign": part["mine_sign"],
                "mine_degree": part["mine_degree"],
                "her_sign": part["her_sign"],
                "her_degree": part["her_degree"],
                "score": part["score"],
            }
            for part in parts
        ],
    }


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
        if path in ("/", "/index.html"):
            self._send(200, INDEX.read_text(encoding="utf-8"), "text/html; charset=utf-8")
            return
        if path == "/api/meta":
            self._json(200, _meta())
            return
        if path == "/api/status":
            self._json(200, _status())
            return
        self._json(404, {"error": "Нет такой страницы."})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/stop":
            self._json(200, _request_stop())
            return
        if path == "/api/rank":
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
                self._json(200, _rank_person(payload))
            except TimeInputError as exc:
                self._json(400, {"error": str(exc)})
            except Exception as exc:
                traceback.print_exc()
                self._json(500, {"error": str(exc) or "Не удалось посчитать место."})
            return
        if path != "/api/search":
            self._json(404, {"error": "Нет такой страницы."})
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
            result = _start_job(payload)
        except TimeInputError as exc:
            self._json(400, {"error": str(exc)})
            return
        except Exception as exc:
            traceback.print_exc()
            self._json(500, {"error": str(exc) or "Не удалось начать расчёт."})
            return
        self._json(200, result)


def respond(method, path, raw=b""):
    """Ответ API для встраивания в страницу поиска даты."""
    if method == "GET" and path == "/api/meta":
        return 200, _meta()
    if method == "GET" and path == "/api/status":
        return 200, _status()
    if method == "POST" and path == "/api/stop":
        return 200, _request_stop()
    if method == "POST" and path in ("/api/search", "/api/rank"):
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError as exc:
            return 400, {"error": "Не удалось прочитать ответ."}
        try:
            if path == "/api/rank":
                return 200, _rank_person(payload)
            return 200, _start_job(payload)
        except TimeInputError as exc:
            return 400, {"error": str(exc)}
        except Exception as exc:
            traceback.print_exc()
            return 500, {"error": str(exc) or "Не удалось посчитать."}
    return 404, {"error": "Нет такой страницы."}


def main():
    assert_preferences()
    assert_lines()
    assert_reference()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Откройте в браузере: http://{HOST}:{PORT}")
    print("Шаг полного прохода: 5 минут. Лучшие окна затем уточняются по минутам.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
