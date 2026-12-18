"""Дни и часы в Москве, где небо ближе всего к весам теста.

Шаг 20 минут. У широты Москвы часть знаков всходит примерно за 40 минут,
часовой шаг такое окно перескакивает. Солнце с нулевым весом не выкидывается
заранее: день без любимого знака всё ещё может набрать больше за счёт
Луны, Меркурия, Венеры, Марса и Асцендента.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from synastry.chart import jd_from_utc, longitudes
from synastry.places import TimeInputError, local_midnight_utc, offset_label
from synastry.tables import BODIES, SIGNS, sign_index

from portrait.questions import BLURBS
from portrait.score import (
    BODY_WEIGHT,
    element_title,
    moment_score,
    one_hot,
    peak_signs,
    ranked_signs,
)

LAT = 55.7558
LON = 37.6173
TZ_NAME = "Europe/Moscow"
ZONE = ZoneInfo(TZ_NAME)
STEP = timedelta(minutes=20)
MAX_WINDOWS = 12
KEEP_FRACTION = 0.08

MONTHS = [
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
]


class SearchStopped(Exception):
    """Человек остановил проход, не дожидаясь конца лет."""


def _fmt_date(dt):
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def _fmt_time(dt):
    return dt.strftime("%H:%M")


def _label(start, end):
    """start и end — местные показания, end не входит в окно."""
    last = end - STEP
    if start.date() == last.date():
        return f"{_fmt_date(start)}, {_fmt_time(start)}–{_fmt_time(end)}"
    if start.year == last.year:
        return (
            f"{start.day} {MONTHS[start.month - 1]} {_fmt_time(start)} – "
            f"{last.day} {MONTHS[last.month - 1]} {last.year} {_fmt_time(end)}"
        )
    return f"{_fmt_date(start)} {_fmt_time(start)} – {_fmt_date(last)} {_fmt_time(end)}"


def _gap(a, b):
    distance = abs(a - b) % 12
    return min(distance, 12 - distance)


def _sign_tuple(utc):
    lons = longitudes(jd_from_utc(utc), LAT, LON)
    return tuple(sign_index(lon) for lon in lons)


def _iter_day(day):
    start = local_midnight_utc(day, TZ_NAME)
    end = local_midnight_utc(day + timedelta(days=1), TZ_NAME)
    moment = start
    while moment < end:
        yield moment
        moment += STEP


def _floor(scores, best):
    margin = 4.0
    total = len(scores)
    while margin > 0.25:
        kept = sum(1 for score in scores if score >= best - margin)
        if total == 0 or kept / total <= KEEP_FRACTION:
            break
        margin -= 0.5
    return best - margin


def _off(weights, key, sign):
    return sign not in peak_signs(weights[key])


def _nearest_gap(sun, weights, key):
    return min(_gap(sun, sign) for sign in peak_signs(weights[key]))


def _notes(weights, signs):
    sun, _moon, mercury, venus, _mars, _asc = signs
    notes = []
    if _off(weights, "mercury", mercury):
        if _nearest_gap(sun, weights, "mercury") > 1:
            notes.append(
                "Меркурий не отходит от Солнца дальше соседнего знака, "
                "поэтому речь в эти даты слабее выбранного."
            )
        else:
            notes.append("По речи небо в эти даты слабее выбранного.")
    if _off(weights, "venus", venus):
        if _nearest_gap(sun, weights, "venus") > 2:
            notes.append(
                "Венера не отходит от Солнца дальше двух знаков, "
                "поэтому вкус в эти даты слабее выбранного."
            )
        else:
            notes.append("По привязанности небо в эти даты слабее выбранного.")
    return notes


def _bodies(weights, signs):
    rows = []
    for body, sign in zip(BODIES, signs):
        row = weights[body.key]
        wanted = element_title(row) or SIGNS[ranked_signs(row)[0]]
        rows.append(
            {
                "key": body.key,
                "title": body.title,
                "sign": SIGNS[sign],
                "wanted": wanted,
                "points": round(BODY_WEIGHT[body.key] * row[sign], 1),
                "weight": BODY_WEIGHT[body.key],
                "matched": sign in peak_signs(row),
                "blurb": BLURBS[body.key][sign],
            }
        )
    return rows


def _pack(run, weights):
    peak_utc, peak_score = max(run, key=lambda item: (item[1], -item[0].timestamp()))
    start_utc = run[0][0]
    end_utc = run[-1][0] + STEP
    signs = _sign_tuple(peak_utc)
    local_start = start_utc.astimezone(ZONE)
    local_end = end_utc.astimezone(ZONE)
    local_peak = peak_utc.astimezone(ZONE)
    return {
        "start": local_start.strftime("%Y-%m-%dT%H:%M"),
        "end": local_end.strftime("%Y-%m-%dT%H:%M"),
        "peak": local_peak.strftime("%Y-%m-%dT%H:%M"),
        "label": _label(local_start, local_end),
        "score": round(peak_score, 1),
        "bodies": _bodies(weights, signs),
        "notes": _notes(weights, signs),
    }


def _merge(samples, floor):
    runs = []
    run = []
    for utc, score in samples:
        if score < floor:
            if run:
                runs.append(run)
                run = []
            continue
        if run and utc - run[-1][0] > STEP + timedelta(seconds=30):
            runs.append(run)
            run = []
        run.append((utc, score))
    if run:
        runs.append(run)
    return runs


def _later_than_five_years(start, end):
    try:
        limit = start.replace(year=start.year + 5)
    except ValueError:
        limit = start.replace(year=start.year + 5, day=28)
    return end > limit


def _check_range(start, end):
    if end < start:
        raise TimeInputError("Конец поиска раньше начала.")
    if _later_than_five_years(start, end):
        raise TimeInputError("Диапазон длиннее 5 лет. Сузьте годы поиска.")


def search(weights, start, end, progress, cancelled):
    _check_range(start, end)
    total_days = (end - start).days + 1
    samples = []
    daily = {}
    best = -1.0
    day = start
    done = 0
    while day <= end:
        if cancelled():
            raise SearchStopped
        day_best = -1.0
        for moment in _iter_day(day):
            score = moment_score(weights, _sign_tuple(moment))
            samples.append((moment, score))
            if score > day_best:
                day_best = score
        daily[day] = day_best
        if day_best > best:
            best = day_best
        done += 1
        if done == 1 or done == total_days or done % 3 == 0:
            progress(done / total_days, f"Смотрю {day.year}")
        day += timedelta(days=1)
    if not samples:
        raise TimeInputError("В этих годах нечего считать.")
    floor = _floor([score for _, score in samples], best)
    windows = [_pack(run, weights) for run in _merge(samples, floor)]
    windows.sort(key=lambda item: (-item["score"], item["start"]))
    days = [
        {"date": key.isoformat(), "score": round(value, 1)}
        for key, value in sorted(daily.items())
    ]
    return {
        "score_max": round(best, 1),
        "score_total": sum(BODY_WEIGHT.values()),
        "windows": windows[:MAX_WINDOWS],
        "window_count": len(windows),
        "days": days,
        "step_minutes": int(STEP.total_seconds() // 60),
        "city": "Москва",
        "range_start": start.isoformat(),
        "range_end": end.isoformat(),
    }


def day_hours(weights, day):
    hours = []
    for moment in _iter_day(day):
        signs = _sign_tuple(moment)
        score = moment_score(weights, signs)
        local = moment.astimezone(ZONE)
        clock = local.strftime("%H:%M")
        hours.append(
            {
                "time": clock,
                "offset": offset_label(local.utcoffset()),
                "score": round(score, 1),
                "bodies": [
                    {"title": body.title, "sign": SIGNS[sign]}
                    for body, sign in zip(BODIES, signs)
                ],
            }
        )
    counts = {}
    for row in hours:
        counts[row["time"]] = counts.get(row["time"], 0) + 1
    for row in hours:
        row["repeat"] = counts[row["time"]] > 1
    return {
        "date": day.isoformat(),
        "label": _fmt_date(datetime(day.year, day.month, day.day)),
        "hours": hours,
    }


def _covers(window, local_naive):
    start = datetime.fromisoformat(window["start"])
    end = datetime.fromisoformat(window["end"])
    return start <= local_naive < end


def _drop(by_key, actual, body_key):
    shifted = dict(by_key)
    shifted[body_key] = (by_key[body_key] + 1) % 12
    return moment_score(one_hot(by_key), actual) - moment_score(one_hot(shifted), actual)


def assert_control_chart():
    """22 сентября 1994, 10:05, Москва.

    Единицы на фактических знаках ставят это утро в верх.
    Соседний знак Солнца и соседний знак Меркурия снимают с этого утра
    одинаковый вес: Меркурий весит столько же, сколько Солнце.
    """
    from synastry.places import resolve_local

    moment = resolve_local(date(1994, 9, 22), datetime.strptime("10:05", "%H:%M").time(), TZ_NAME)
    by_key = {
        body.key: sign
        for body, sign in zip(BODIES, _sign_tuple(moment["utc_dt"]))
    }
    start = date(1994, 7, 1)
    end = date(1994, 10, 31)
    local = moment["local_dt"].replace(tzinfo=None)
    actual = [by_key[body.key] for body in BODIES]

    found = search(one_hot(by_key), start, end, lambda *_args: None, lambda: False)
    hits = [window for window in found["windows"] if _covers(window, local)]
    if not hits:
        raise RuntimeError("Контрольное утро 22 сентября 1994 не попало в верх окон.")
    if hits[0]["score"] + 0.05 < found["score_max"]:
        raise RuntimeError("Контрольное утро есть в списке, но балл ниже максимума.")

    sun_drop = _drop(by_key, actual, "sun")
    mercury_drop = _drop(by_key, actual, "mercury")
    if abs(sun_drop - BODY_WEIGHT["sun"]) > 0.05:
        raise RuntimeError(f"Смежное Солнце сняло {sun_drop:.1f}, а не вес Солнца.")
    if abs(mercury_drop - BODY_WEIGHT["mercury"]) > 0.05:
        raise RuntimeError(f"Смежный Меркурий снял {mercury_drop:.1f}, а не вес Меркурия.")
    if abs(sun_drop - mercury_drop) > 0.05:
        raise RuntimeError("Меркурий и Солнце снимают разный балл с контрольного утра.")
