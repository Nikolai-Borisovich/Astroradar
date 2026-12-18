"""Поиск интервалов рождения с наибольшим совпадением.

Весь диапазон считается с шагом 5 минут: каждая точка — полный
пересчёт долгот, без интерполяции. Пик Асцендента длится десятки
минут, поэтому сетка его не перескакивает.

Затем каждый участок в пределах 5 баллов от лучшей грубой оценки
пересчитывается поминутно. В ответ попадают минуты не ниже,
чем на 3 балла от лучшей уже минутной оценки.
"""

import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from synastry.chart import jd_from_utc, longitudes
from synastry.places import local_midnight_utc
from synastry.tables import explain, man_and_woman, score_both

class SearchStopped(Exception):
    """Пользователь остановил проход, не дожидаясь конца диапазона."""


COARSE_MINUTES = 5
COARSE_MARGIN = 5.0
FINE_BAND = 3.0
SERIES_GAP_MINUTES = 36 * 60
TOD_TOLERANCE_MINUTES = 120
MAX_SERIES = 12
MAX_WINDOWS_LISTED = 8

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


def _fmt_date(dt):
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def _fmt_time(dt):
    return dt.strftime("%H:%M")


def _tod_minutes(dt):
    return dt.hour * 60 + dt.minute


def _tod_diff(a, b):
    d = abs(a - b) % 1440
    return min(d, 1440 - d)


def _span_dates(a, b):
    if a.date() == b.date():
        return _fmt_date(a)
    if a.year == b.year and a.month == b.month:
        return f"{a.day}–{b.day} {MONTHS[a.month - 1]} {a.year}"
    if a.year == b.year:
        return (
            f"{a.day} {MONTHS[a.month - 1]} – "
            f"{b.day} {MONTHS[b.month - 1]} {a.year}"
        )
    return f"{_fmt_date(a)} – {_fmt_date(b)}"


def _window_label(start, end):
    if start.date() == end.date():
        return f"{_fmt_date(start)}, {_fmt_time(start)}–{_fmt_time(end)}"
    return f"{_fmt_date(start)} {_fmt_time(start)} – {_fmt_date(end)} {_fmt_time(end)}"


def _runs(flags):
    runs = []
    start = None
    for i, flag in enumerate(flags):
        if flag:
            if start is None:
                start = i
            end = i
        elif start is not None:
            runs.append((start, end))
            start = None
    if start is not None:
        runs.append((start, end))
    return runs


def _merge_spans(spans):
    if not spans:
        return []
    spans = sorted(spans)
    merged = [list(spans[0])]
    for a, b in spans[1:]:
        if a <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged]


def _coverage(spans, n):
    return sum(b - a + 1 for a, b in spans) / n if n else 0.0


DEEP_MARGIN = 8.0


def _prepare_spans(scores, deep=False):
    margin = DEEP_MARGIN if deep else COARSE_MARGIN
    spans, _best = _high_spans(scores, margin)
    if not deep and _coverage(spans, len(scores)) > 0.2:
        spans, _best = _high_spans(scores, 2.5)
    pad = 30 // COARSE_MINUTES + 1
    last = len(scores) - 1
    expanded = [(max(0, a - pad), min(last, b + pad)) for a, b in spans]
    return _merge_spans(expanded)


def _union_spans(left, right):
    return _merge_spans(list(left) + list(right))


def _windows_for(fine, score_index, best, band):
    threshold = best - band
    raw = []
    run = None
    prev_minute = None
    for point in fine:
        minute = point[0]
        total = point[score_index]
        continuous = prev_minute is not None and minute == prev_minute + 1
        if total >= threshold and continuous and run is not None:
            run[1] = minute
            if total > run[3]:
                run[2] = minute
                run[3] = total
        else:
            if run is not None:
                raw.append(tuple(run))
                run = None
            if total >= threshold:
                run = [minute, minute, minute, total]
        prev_minute = minute
    if run is not None:
        raw.append(tuple(run))
    windows = _merge_windows(raw)
    series = _cluster(windows)
    series.sort(key=lambda item: (-item["peak_score"], item["peak_min"]))
    return series[:MAX_SERIES]


def _score_pair(seeker_lons, partner_lons, seeker):
    man, woman = man_and_woman(seeker_lons, partner_lons, seeker)
    return score_both(man, woman)


def _pack_mode(fine, score_index, best, include_asc, natal, jd0, lat, lon, to_local, seeker):
    band = 1.0 if include_asc else FINE_BAND
    series = _windows_for(fine, score_index, best, band)
    built = []
    for item in series:
        peak_local = to_local(item["peak_min"])
        jd = jd0 + item["peak_min"] / 1440.0
        partner = longitudes(jd, lat, lon)
        man, woman = man_and_woman(natal, partner, seeker)
        _total, parts = explain(man, woman, include_asc, seeker)
        windows_out = []
        for window in item["windows"][:MAX_WINDOWS_LISTED]:
            w_start = to_local(window[0])
            w_end = to_local(window[1])
            w_peak = to_local(window[2])
            windows_out.append(
                {
                    "label": _window_label(w_start, w_end),
                    "start": w_start.strftime("%Y-%m-%d %H:%M"),
                    "end": w_end.strftime("%Y-%m-%d %H:%M"),
                    "peak": w_peak.strftime("%Y-%m-%d %H:%M"),
                    "score": round(window[3], 1),
                    "minutes": window[1] - window[0] + 1,
                }
            )
        first = to_local(item["windows"][0][0])
        last = to_local(item["windows"][-1][1])
        peak_window = max(item["windows"], key=lambda w: w[3])
        hidden = max(0, len(item["windows"]) - len(windows_out))
        built.append(
            {
                "score": round(item["peak_score"], 1),
                "peak": peak_local.strftime("%Y-%m-%d %H:%M"),
                "peak_label": f"{_fmt_date(peak_local)}, {_fmt_time(peak_local)}",
                "span": _span_dates(first, last),
                "window_count": len(item["windows"]),
                "hidden_windows": hidden,
                "peak_window": _window_label(to_local(peak_window[0]), to_local(peak_window[1])),
                "windows": windows_out,
                "links": parts,
            }
        )
    return {
        "score_max": round(best, 1),
        "series": built,
    }


def _rank_weeks(scores, start_utc, zone):
    """Недели с понедельника: среднее лучших 20% точек сетки, от большей к меньшей."""
    buckets = {}
    for index, score in enumerate(scores):
        local = (start_utc + timedelta(minutes=index * COARSE_MINUTES)).astimezone(zone)
        iso = local.isocalendar()
        buckets.setdefault((iso.year, iso.week), []).append((score, local))
    weeks = []
    for (year, week), points in buckets.items():
        points.sort(key=lambda item: (-item[0], item[1]))
        keep = max(1, math.ceil(len(points) * 0.2))
        chosen = points[:keep]
        average = sum(item[0] for item in chosen) / keep
        whole = sum(item[0] for item in points) / len(points)
        peak_score, peak_local = points[0]
        monday = datetime.fromisocalendar(year, week, 1)
        sunday = datetime.fromisocalendar(year, week, 7)
        first = min(item[1].date() for item in points)
        last = max(item[1].date() for item in points)
        weeks.append(
            {
                "score": round(average, 1),
                "_avg": average,
                "mean": round(whole, 1),
                "peak_score": round(peak_score, 1),
                "peak_label": f"{_fmt_date(peak_local)}, {_fmt_time(peak_local)}",
                "label": _span_dates(monday, sunday),
                "partial": first > monday.date() or last < sunday.date(),
                "samples": len(points),
                "top_count": keep,
                "start": monday.date().isoformat(),
            }
        )
    weeks.sort(key=lambda item: (-item["_avg"], -item["peak_score"], item["start"]))
    for place, item in enumerate(weeks, start=1):
        item["place"] = place
        del item["_avg"]
    return weeks


def _high_spans(scores, margin):
    best = max(scores)
    threshold = best - margin
    flags = [score >= threshold for score in scores]
    return _runs(flags), best


def search(natal, lat, lon, tz_name, start_date, end_date, progress=None, should_stop=None, deep=False, seeker="man"):
    """end_date включительно, по местным суткам города."""
    start_utc = local_midnight_utc(start_date, tz_name)
    end_utc = local_midnight_utc(end_date + timedelta(days=1), tz_name)
    if end_utc <= start_utc:
        raise ValueError("Конец диапазона раньше начала.")

    zone = ZoneInfo(tz_name)
    total_minutes = int(round((end_utc - start_utc).total_seconds() / 60.0))
    coarse_n = total_minutes // COARSE_MINUTES
    if coarse_n < 1:
        raise ValueError("Диапазон слишком короткий.")

    jd0 = jd_from_utc(start_utc)
    natal_lons = natal
    scores_with = [0.0] * coarse_n
    scores_without = [0.0] * coarse_n
    calculations = 0

    def report(fraction, message, scan=None):
        if should_stop is not None and should_stop():
            raise SearchStopped()
        if progress is not None:
            progress(fraction, message, scan)

    report(0.0, "Считаю карту каждые пять минут")
    last_report = 0
    for i in range(coarse_n):
        if (i & 255) == 0 and should_stop is not None and should_stop():
            raise SearchStopped()
        minute = i * COARSE_MINUTES
        jd = jd0 + minute / 1440.0
        other = longitudes(jd, lat, lon)
        with_asc, without = _score_pair(natal_lons, other, seeker)
        scores_with[i] = with_asc
        scores_without[i] = without
        calculations += 1
        if i - last_report >= 4000 or i + 1 == coarse_n:
            utc = start_utc + timedelta(minutes=minute)
            local = utc.astimezone(zone)
            last_report = i
            stamp = local.strftime("%Y-%m-%d %H:%M")
            report(
                0.82 * (i + 1) / coarse_n,
                stamp,
                {"local": stamp, "longitudes": other},
            )

    spans = _union_spans(
        _prepare_spans(scores_with, deep),
        _prepare_spans(scores_without, deep),
    )

    report(0.84, "Уточняю лучшие окна по минутам")
    fine = []
    fine_with = -1.0
    fine_without = -1.0
    span_count = len(spans)
    for s_i, (a, b) in enumerate(spans):
        start_min = a * COARSE_MINUTES
        end_min = min(total_minutes - 1, b * COARSE_MINUTES + COARSE_MINUTES - 1)
        minute = start_min
        other = None
        while minute <= end_min:
            if (minute & 127) == 0 and should_stop is not None and should_stop():
                raise SearchStopped()
            jd = jd0 + minute / 1440.0
            other = longitudes(jd, lat, lon)
            with_asc, without = _score_pair(natal_lons, other, seeker)
            fine.append((minute, with_asc, without))
            if with_asc > fine_with:
                fine_with = with_asc
            if without > fine_without:
                fine_without = without
            calculations += 1
            minute += 1
        if span_count and other is not None:
            utc = start_utc + timedelta(minutes=minute - 1)
            local = utc.astimezone(zone)
            stamp = local.strftime("%Y-%m-%d %H:%M")
            report(
                0.84 + 0.14 * (s_i + 1) / span_count,
                f"Уточняю минуты · {stamp}",
                {"local": stamp, "longitudes": other},
            )

    if not fine:
        raise RuntimeError("Не удалось уточнить интервалы.")

    def to_local(minute):
        return (start_utc + timedelta(minutes=minute)).astimezone(zone)

    report(1.0, "Готово")
    with_asc = _pack_mode(fine, 1, fine_with, True, natal_lons, jd0, lat, lon, to_local, seeker)
    without_asc = _pack_mode(fine, 2, fine_without, False, natal_lons, jd0, lat, lon, to_local, seeker)
    with_asc["weeks"] = _rank_weeks(scores_with, start_utc, zone)
    without_asc["weeks"] = _rank_weeks(scores_without, start_utc, zone)
    return {
        "_grid": {
            "scores_with": scores_with,
            "scores_without": scores_without,
            "start_utc": start_utc,
            "end_utc": end_utc,
            "seeker": seeker,
        },
        "seeker": seeker,
        "coarse_minutes": COARSE_MINUTES,
        "fine_minutes": 1,
        "calculations": calculations,
        "range_start": start_date.isoformat(),
        "range_end": end_date.isoformat(),
        "zone": tz_name,
        "deep": bool(deep),
        "with_asc": with_asc,
        "without_asc": without_asc,
    }


def _merge_windows(windows, gap=5):
    if not windows:
        return []
    merged = [list(windows[0])]
    for start, end, peak, score in windows[1:]:
        prev = merged[-1]
        if start <= prev[1] + gap:
            prev[1] = max(prev[1], end)
            if score > prev[3]:
                prev[3] = score
                prev[2] = peak
        else:
            merged.append([start, end, peak, score])
    return [tuple(item) for item in merged]


def _cluster(windows):
    series = []
    current = None
    for window in windows:
        start, end, peak, score = window
        if current is None:
            current = _new_series(window)
            continue
        gap = start - current["last_end"]
        drift = _tod_diff(peak, current["last_peak"])
        if gap <= SERIES_GAP_MINUTES and drift <= TOD_TOLERANCE_MINUTES:
            current["windows"].append(window)
            current["last_end"] = end
            current["last_peak"] = peak
            if score > current["peak_score"]:
                current["peak_score"] = score
                current["peak_min"] = peak
        else:
            series.append(current)
            current = _new_series(window)
    if current is not None:
        series.append(current)
    return series


def _new_series(window):
    start, end, peak, score = window
    return {
        "windows": [window],
        "last_end": end,
        "last_peak": peak % 1440,
        "peak_score": score,
        "peak_min": peak,
    }
