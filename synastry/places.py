"""Города и перевод местного времени в UTC по базе IANA."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# Центры городов. Пояс — из IANA, чтобы сохранились местные переводы часов.
# Москва стоит первой: она выбирается в форме по умолчанию.
# Дальше миллионники и запрошенные города по поясам, с UTC+2 до UTC+12.
CITIES = {
    "moscow": {"title": "Москва, UTC+3", "lat": 55.7558, "lon": 37.6173, "tz": "Europe/Moscow"},
    "spb": {"title": "Санкт-Петербург, UTC+3", "lat": 59.9343, "lon": 30.3351, "tz": "Europe/Moscow"},
    "kazan": {"title": "Казань, UTC+3", "lat": 55.7887, "lon": 49.1221, "tz": "Europe/Moscow"},
    "nizhny": {"title": "Нижний Новгород, UTC+3", "lat": 56.3269, "lon": 44.0075, "tz": "Europe/Moscow"},
    "rostov": {"title": "Ростов-на-Дону, UTC+3", "lat": 47.2357, "lon": 39.7015, "tz": "Europe/Moscow"},
    "krasnodar": {"title": "Краснодар, UTC+3", "lat": 45.0355, "lon": 38.9753, "tz": "Europe/Moscow"},
    "voronezh": {"title": "Воронеж, UTC+3", "lat": 51.6608, "lon": 39.2003, "tz": "Europe/Moscow"},
    "volgograd": {"title": "Волгоград, UTC+3", "lat": 48.7080, "lon": 44.5133, "tz": "Europe/Volgograd"},
    "tula": {"title": "Тула, UTC+3", "lat": 54.1931, "lon": 37.6173, "tz": "Europe/Moscow"},
    "ryazan": {"title": "Рязань, UTC+3", "lat": 54.6269, "lon": 39.6916, "tz": "Europe/Moscow"},
    "kaluga": {"title": "Калуга, UTC+3", "lat": 54.5293, "lon": 36.2754, "tz": "Europe/Moscow"},
    "vladimir": {"title": "Владимир, UTC+3", "lat": 56.1291, "lon": 40.4069, "tz": "Europe/Moscow"},
    "yaroslavl": {"title": "Ярославль, UTC+3", "lat": 57.6261, "lon": 39.8845, "tz": "Europe/Moscow"},
    "tver": {"title": "Тверь, UTC+3", "lat": 56.8587, "lon": 35.9176, "tz": "Europe/Moscow"},
    "kaliningrad": {"title": "Калининград, UTC+2", "lat": 54.7104, "lon": 20.4522, "tz": "Europe/Kaliningrad"},
    "samara": {"title": "Самара, UTC+4", "lat": 53.1959, "lon": 50.1002, "tz": "Europe/Samara"},
    "ekaterinburg": {"title": "Екатеринбург, UTC+5", "lat": 56.8389, "lon": 60.6057, "tz": "Asia/Yekaterinburg"},
    "chelyabinsk": {"title": "Челябинск, UTC+5", "lat": 55.1644, "lon": 61.4368, "tz": "Asia/Yekaterinburg"},
    "ufa": {"title": "Уфа, UTC+5", "lat": 54.7388, "lon": 55.9721, "tz": "Asia/Yekaterinburg"},
    "perm": {"title": "Пермь, UTC+5", "lat": 58.0105, "lon": 56.2502, "tz": "Asia/Yekaterinburg"},
    "omsk": {"title": "Омск, UTC+6", "lat": 54.9885, "lon": 73.3242, "tz": "Asia/Omsk"},
    "novosibirsk": {"title": "Новосибирск, UTC+7", "lat": 55.0084, "lon": 82.9357, "tz": "Asia/Novosibirsk"},
    "krasnoyarsk": {"title": "Красноярск, UTC+7", "lat": 56.0153, "lon": 92.8932, "tz": "Asia/Krasnoyarsk"},
    "irkutsk": {"title": "Иркутск, UTC+8", "lat": 52.2870, "lon": 104.3050, "tz": "Asia/Irkutsk"},
    "yakutsk": {"title": "Якутск, UTC+9", "lat": 62.0355, "lon": 129.6755, "tz": "Asia/Yakutsk"},
    "vladivostok": {"title": "Владивосток, UTC+10", "lat": 43.1155, "lon": 131.8855, "tz": "Asia/Vladivostok"},
    "yuzhno-sakhalinsk": {"title": "Южно-Сахалинск, UTC+11", "lat": 46.9591, "lon": 142.7380, "tz": "Asia/Sakhalin"},
    "petropavlovsk": {"title": "Петропавловск-Камчатский, UTC+12", "lat": 53.0243, "lon": 158.6435, "tz": "Asia/Kamchatka"},
}


class TimeInputError(ValueError):
    pass


class AmbiguousTime(Exception):
    def __init__(self, options):
        self.options = options
        super().__init__("время было дважды")


def get_city(key):
    try:
        return CITIES[key]
    except KeyError:
        known = ", ".join(CITIES)
        raise TimeInputError(f"Неизвестный город: {key}. Доступны: {known}")


def offset_label(delta):
    total = int(delta.total_seconds() // 60)
    sign = "+" if total >= 0 else "-"
    hours, minutes = divmod(abs(total), 60)
    if minutes == 0:
        return f"UTC{sign}{hours}"
    return f"UTC{sign}{hours}:{minutes:02d}"


def _build(date, time, zone, fold):
    return datetime(
        date.year,
        date.month,
        date.day,
        time.hour,
        time.minute,
        time.second,
        tzinfo=zone,
        fold=fold,
    )


def describe_moment(local):
    utc = local.astimezone(timezone.utc)
    back = utc.astimezone(local.tzinfo)
    return {
        "fold": local.fold,
        "offset": offset_label(local.utcoffset()),
        "local": local.strftime("%Y-%m-%d %H:%M"),
        "utc": utc.strftime("%Y-%m-%d %H:%M"),
        "exists": back.replace(tzinfo=None) == local.replace(tzinfo=None),
        "local_dt": local,
        "utc_dt": utc,
    }


def resolve_local(date, time, tz_name, fold=None):
    """Местное гражданское время -> осознанный момент.

    Пропуск перевода часов не подменяется молча.
    Если час наступил дважды, без явного fold возвращается AmbiguousTime.
    """
    zone = ZoneInfo(tz_name)
    if fold is None:
        first = _build(date, time, zone, 0)
        second = _build(date, time, zone, 1)
        if first.utcoffset() != second.utcoffset():
            options = [describe_moment(first), describe_moment(second)]
            raise AmbiguousTime(options)
        local = first
    else:
        if fold not in (0, 1):
            raise TimeInputError("Нужно выбрать один из двух проходов этого часа.")
        local = _build(date, time, zone, fold)

    info = describe_moment(local)
    if not info["exists"]:
        back = info["utc_dt"].astimezone(zone)
        raise TimeInputError(
            "Этого показания часов не было: стрелки перевели вперёд. "
            f"Рядом существующее время — {back.strftime('%H:%M')} "
            f"({offset_label(back.utcoffset())})."
        )
    return info


def local_midnight_utc(date, tz_name):
    """Полночь местного дня как UTC. Полночь на переводе часов почти не случается."""
    zone = ZoneInfo(tz_name)
    local = datetime(date.year, date.month, date.day, tzinfo=zone)
    info = describe_moment(local)
    if not info["exists"]:
        local = local + timedelta(hours=1)
        info = describe_moment(local)
    return info["utc_dt"]
