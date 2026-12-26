"""Долготы планет и Асцендента.

Каждый момент считается заново. Долготы планет не интерполируются.
Эфемерида — astronomy-engine на C, та же модель, что в браузере.
Асцендент считается по местному звёздному времени; для одной точки
это совпадает с обычным Асцендентом Плацидуса.
"""

import ctypes
import subprocess
from datetime import timezone
from pathlib import Path

from synastry.tables import BODIES, display_position

NATIVE = Path(__file__).resolve().parent / "native"
LIB_PATH = NATIVE / "libhoro_chart.so"
SOURCES = (
    NATIVE / "astronomy.c",
    NATIVE / "astronomy.h",
    NATIVE / "chart.c",
)

# 1 января 2000, 12:00 UTC. Сверка C-версии astronomy-engine.
REFERENCE_UT_HOUR = 12
REFERENCE_LONGITUDES = {
    "sun": 280.3686,
    "moon": 223.3239,
    "mercury": 271.8889,
    "venus": 241.5652,
    "mars": 327.9639,
}

_lib = None


def _needs_build():
    if not LIB_PATH.exists():
        return True
    built = LIB_PATH.stat().st_mtime
    return any(path.stat().st_mtime > built for path in SOURCES)


def _build_library():
    command = [
        "gcc",
        "-O2",
        "-shared",
        "-fPIC",
        "-std=c99",
        str(NATIVE / "astronomy.c"),
        str(NATIVE / "chart.c"),
        "-lm",
        "-o",
        str(LIB_PATH),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Для локального расчёта нужен компилятор gcc.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "").strip()
        raise RuntimeError(f"Не удалось собрать расчёт на C. {detail}") from exc


def _library():
    global _lib
    if _lib is not None:
        return _lib
    if _needs_build():
        _build_library()
    lib = ctypes.CDLL(str(LIB_PATH))
    lib.horo_ut_from_utc.argtypes = [
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_double,
    ]
    lib.horo_ut_from_utc.restype = ctypes.c_double
    lib.horo_longitudes_ut.argtypes = [
        ctypes.c_double,
        ctypes.c_double,
        ctypes.c_double,
        ctypes.POINTER(ctypes.c_double),
    ]
    lib.horo_longitudes_ut.restype = ctypes.c_int
    _lib = lib
    return _lib


def ut_from_utc(moment):
    """Момент UTC в сутках astronomy-engine от полудня 1 января 2000."""
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc)
    second = moment.second + moment.microsecond / 1_000_000.0
    return _library().horo_ut_from_utc(
        moment.year,
        moment.month,
        moment.day,
        moment.hour,
        moment.minute,
        second,
    )


def longitudes(ut, lat, lon):
    """Шесть долгот в порядке BODIES: Солнце, Луна, Меркурий, Венера, Марс, ASC."""
    out = (ctypes.c_double * 6)()
    status = _library().horo_longitudes_ut(float(ut), float(lat), float(lon), out)
    if status != 0:
        raise RuntimeError(f"Не удалось посчитать долготы, код {status}.")
    return tuple(out)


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
    ut = _library().horo_ut_from_utc(2000, 1, 1, REFERENCE_UT_HOUR, 0, 0.0)
    got = longitudes(ut, 55.7558, 37.6173)
    by_key = {body.key: lon for body, lon in zip(BODIES, got)}
    for key, expected in REFERENCE_LONGITUDES.items():
        delta = abs(by_key[key] - expected)
        if delta > 0.001:
            raise RuntimeError(
                f"Эфемерида разошлась с контрольной датой: {key} "
                f"{by_key[key]:.4f} вместо {expected:.4f}"
            )
