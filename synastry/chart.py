"""Долготы планет и Асцендента.

Каждый момент считается заново. Долготы планет не интерполируются.
Эфемерида — Swiss Ephemeris, модель Мошье: на контрольной дате
она совпадает с JPL DE421 из astro_positions до тысячных градуса.
Асцендент — система Плацидуса, геоцентрически.
"""

import swisseph as swe

from synastry.tables import BODIES, display_position

# Явно Мошье, а не «файлы эфемерид, если найдутся»: так результат не прыгает,
# если позже в каталог положат другие файлы. Точность модели — около 1″.
EPH_FLAG = swe.FLG_MOSEPH

# 22 сентября 1994, 10:05 UTC. Сверено с horo-таблицей проекта (Skyfield DE421).
REFERENCE_JD_HOUR = 10.0 + 5.0 / 60.0
REFERENCE_LONGITUDES = {
    "sun": 179.1752,
    "moon": 28.1557,
    "mercury": 204.8510,
    "venus": 220.8624,
    "mars": 112.9078,
}


def longitudes(jd, lat, lon):
    """Шесть долгот в порядке BODIES: Солнце, Луна, Меркурий, Венера, Марс, ASC."""
    sun = swe.calc_ut(jd, swe.SUN, EPH_FLAG)[0][0] % 360.0
    moon = swe.calc_ut(jd, swe.MOON, EPH_FLAG)[0][0] % 360.0
    mercury = swe.calc_ut(jd, swe.MERCURY, EPH_FLAG)[0][0] % 360.0
    venus = swe.calc_ut(jd, swe.VENUS, EPH_FLAG)[0][0] % 360.0
    mars = swe.calc_ut(jd, swe.MARS, EPH_FLAG)[0][0] % 360.0
    _cusps, ascmc = swe.houses(jd, lat, lon, b"P")
    asc = ascmc[0] % 360.0
    return (sun, moon, mercury, venus, mars, asc)


def jd_from_utc(moment):
    hour = (
        moment.hour
        + moment.minute / 60.0
        + moment.second / 3600.0
        + moment.microsecond / 3_600_000_000.0
    )
    return swe.julday(moment.year, moment.month, moment.day, hour, swe.GREG_CAL)


def positions_payload(lons):
    rows = []
    for body, lon in zip(BODIES, lons):
        idx, sign, degree = display_position(lon)
        rows.append(
            {
                "key": body.key,
                "title": body.title,
                "sign_index": idx,
                "sign": sign,
                "degree": degree,
                "longitude": round(lon % 360.0, 4),
            }
        )
    return rows


def assert_reference():
    jd = swe.julday(1994, 9, 22, REFERENCE_JD_HOUR, swe.GREG_CAL)
    got = longitudes(jd, 55.7558, 37.6173)
    by_key = {body.key: lon for body, lon in zip(BODIES, got)}
    for key, expected in REFERENCE_LONGITUDES.items():
        delta = abs(by_key[key] - expected)
        if delta > 0.001:
            raise RuntimeError(
                f"Эфемерида разошлась с контрольной датой: {key} "
                f"{by_key[key]:.4f} вместо {expected:.4f}"
            )
