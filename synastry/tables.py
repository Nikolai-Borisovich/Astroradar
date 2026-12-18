"""Совместимость знаков по аспекту, отдельно для каждой связи.

Столбец — ваш знак, строка — её знак. Для пары знаков балл симметричен:
он зависит от расстояния между знаками, а не от личной симпатии.

Птолемей, «Тетрабиблос», IV, о браке: светила в трине и секстиле
держат союз, квадрат, оппозиция и знаки, которые «не видят» друг друга
(соседние и через пять знаков), — нет. Стивен Арройо сводит то же
к стихиям: одна стихия легче всего, огонь с воздухом и земля с водой
дружат. Роберт Хэнд и Лиз Грин читают соединение как самый плотный
контакт, но у двух Солнц это ещё и спор воль, поэтому трин выше.

Веса пар, без Асцендента, в сумме 100. У Augurine вес светил одинаковый
(по 3), у Кафе Астрологии соединение Лун — +3, а соединение Солнц — только
+1, поэтому Луна с Луной — 22, Солнце с Солнцем — 20. Луна с её Венерой — 18:
у Кафе мягкие аспекты этой пары тоже +3, а Птолемей начинает брак со светил.
Марс с её Венерой — 16: химия, не срок союза (Astrotheme и AstroLuma).
Марс с её Луной — 14: мягкие аспекты у Кафе +3, но соединение уже −1.
Меркурий — 10: у Кафе мягкий контакт Меркурия с Меркурием только +2.
Асцендент — 8 и только по галочке.

Клетки сверены с листом весов Кафе Астрологии, таблицей аспектов Augurine
(трин +4.5, секстиль +3, соединение +2, полусекстиль +1, квиконс −2,
оппозиция −3, квадрат −4.5), Птолемеем и разбором Венеры у AstroLuma.
Трин остаётся чуть выше секстиля, даже если Кафе ставит им один вес:
иначе подписи лучших знаков разойдутся с таблицей. У Солнца оппозиция
(+2) выше соединения (+1), квадрат (−2) внизу. У Луны оппозиция слабый
плюс (+1), квадрат (−3) хуже всех. Квадрат Меркурия — красный флаг Кафе
(−4), ниже оппозиции (−2). У Марса с Венерой секстиль в группе +3, выше
оппозиции и квадрата, которые Кафе всё же оставляет плюсом (+2); квадрат
ниже, потому что Кафе и AstroLuma называют его самым трудным. У Марса
с Луной соединение — мелкий минус (−1), оппозиция (−2), квадрат (−3).
У Луны с Венерой квадрат и оппозиция остаются плюсом (+1), ниже секстиля.
"""

SIGNS = [
    "Овен",
    "Телец",
    "Близнецы",
    "Рак",
    "Лев",
    "Дева",
    "Весы",
    "Скорпион",
    "Стрелец",
    "Козерог",
    "Водолей",
    "Рыбы",
]


class Point:
    def __init__(self, key, title):
        self.key = key
        self.title = title


# Порядок долгот в расчёте карты.
BODIES = [
    Point("sun", "Солнце"),
    Point("moon", "Луна"),
    Point("mercury", "Меркурий"),
    Point("venus", "Венера"),
    Point("mars", "Марс"),
    Point("asc", "Асцендент"),
]


class Link:
    def __init__(self, key, title, weight, about, columns, mine_index, her_index, mine_key, her_key, in_base=True):
        self.key = key
        self.title = title
        self.weight = weight
        self.about = about
        self.mine_index = mine_index
        self.her_index = her_index
        self.mine_key = mine_key
        self.her_key = her_key
        self.in_base = in_base
        if len(columns) != 12 or any(len(col) != 12 for col in columns):
            raise ValueError(f"{title}: нужна таблица 12×12")
        # columns[ваш знак][её знак] -> matrix[её знак][ваш знак]
        self.matrix = [
            [int(columns[mine][hers]) for mine in range(12)]
            for hers in range(12)
        ]
        for row in self.matrix:
            if any(score < 0 or score > 100 for score in row):
                raise ValueError(f"{title}: балл вне 0–100")

    def to_dict(self):
        return {
            "key": self.key,
            "title": self.title,
            "woman_title": WOMAN_TITLES[self.key],
            "weight": self.weight,
            "about": self.about,
            "mine_key": self.mine_key,
            "her_key": self.her_key,
            "in_base": self.in_base,
            "matrix": self.matrix,
        }


def _pack(*columns):
    return columns


def _by_gap(scores):
    """Семь баллов: соединение, полусекстиль, секстиль, квадрат, трин, квиконс, оппозиция."""
    if len(scores) != 7:
        raise ValueError("нужны 7 баллов по расстоянию знаков")
    columns = []
    for mine in range(12):
        column = []
        for hers in range(12):
            gap = abs(mine - hers) % 12
            column.append(scores[min(gap, 12 - gap)])
        columns.append(tuple(column))
    return _pack(*columns)


# Соединение, полусекстиль, секстиль, квадрат, трин, квиконс, оппозиция.
# Солнце: трин > секстиль > оппозиция > соединение > квадрат. Кафе: +3, +3, +2, +1, −2.
SUN_COLUMNS = _by_gap((72, 40, 88, 32, 94, 26, 80))
# Луна: соединение > трин > секстиль > оппозиция. Квадрат −3, оппозиция +1.
MOON_COLUMNS = _by_gap((94, 42, 84, 26, 90, 34, 58))
# Меркурий: трин > соединение > секстиль. Квадрат −4, оппозиция −2.
MERCURY_COLUMNS = _by_gap((82, 40, 76, 22, 90, 30, 46))
# Марс–Венера: соединение > трин > секстиль > оппозиция > квадрат. Квадрат остаётся плюсом.
MARS_VENUS_COLUMNS = _by_gap((96, 36, 86, 62, 92, 30, 74))
# Марс–Луна: трин > секстиль > соединение (−1) > оппозиция (−2) > квадрат (−3).
MARS_MOON_COLUMNS = _by_gap((46, 30, 82, 22, 90, 26, 34))
# Луна–Венера: соединение > трин > секстиль. Квадрат и оппозиция — слабый плюс.
MOON_VENUS_COLUMNS = _by_gap((96, 40, 86, 58, 92, 32, 64))
# Асцендент: трин выше соединения, оппозиция рядом с секстилем, квадрат −2.
ASC_COLUMNS = _by_gap((84, 36, 80, 28, 90, 26, 76))


LINKS = [
    Link(
        "sun",
        "Солнце и её Солнце",
        20,
        "Как сходятся характеры и сюжет жизни.",
        SUN_COLUMNS, 0, 0, "sun", "sun",
    ),
    Link(
        "moon",
        "Луна и её Луна",
        22,
        "Быт и эмоциональный ритм.",
        MOON_COLUMNS, 1, 1, "moon", "moon",
    ),
    Link(
        "mercury",
        "Меркурий и её Меркурий",
        10,
        "Разговор: как вы формулируете мысль и как это слышит она.",
        MERCURY_COLUMNS, 2, 2, "mercury", "mercury",
    ),
    Link(
        "mars-venus",
        "Ваш Марс и её Венера",
        16,
        "Ваш способ хотеть и её способ принимать любовь.",
        MARS_VENUS_COLUMNS, 4, 3, "mars", "venus",
    ),
    Link(
        "mars-moon",
        "Ваш Марс и её Луна",
        14,
        "Не пугает ли ваш темперамент её чувства.",
        MARS_MOON_COLUMNS, 4, 1, "mars", "moon",
    ),
    Link(
        "moon-venus",
        "Ваша Луна и её Венера",
        18,
        "Кормит ли её нежность ваши нужды.",
        MOON_VENUS_COLUMNS, 1, 3, "moon", "venus",
    ),
    Link(
        "asc",
        "Асцендент и её Асцендент",
        8,
        "Первое впечатление и манера, не любовь. В сумму входит, только если вы его включите.",
        ASC_COLUMNS, 5, 5, "asc", "asc",
        in_base=False,
    ),
]

LINK_BY_KEY = {link.key: link for link in LINKS}

# Подписи, когда карту вводит женщина: «ваш» — она, «его» — мужчина.
# Счёт при этом тот же: Марс мужчины с Луной женщины, не наоборот.
WOMAN_TITLES = {
    "sun": "Ваше Солнце и его Солнце",
    "moon": "Ваша Луна и его Луна",
    "mercury": "Ваш Меркурий и его Меркурий",
    "mars-venus": "Его Марс и ваша Венера",
    "mars-moon": "Его Марс и ваша Луна",
    "moon-venus": "Ваша Луна и его Венера",
    "asc": "Ваш Асцендент и его Асцендент",
}


def title_for(link, seeker):
    if seeker == "woman":
        return WOMAN_TITLES[link.key]
    return link.title


def man_and_woman(seeker_lons, partner_lons, seeker):
    """Карта мужчины и карта женщины, кто бы ни вводил свою дату."""
    if seeker == "woman":
        return partner_lons, seeker_lons
    return seeker_lons, partner_lons
BASE_WEIGHT = sum(link.weight for link in LINKS if link.in_base)
ASC_WEIGHT = sum(link.weight for link in LINKS if not link.in_base)


def sign_index(lon):
    return int(float(lon) % 360.0 // 30.0) % 12


def separation(lon_a, lon_b):
    sep = abs((float(lon_a) % 360.0) - (float(lon_b) % 360.0)) % 360.0
    if sep > 180.0:
        sep = 360.0 - sep
    return sep


def pair_score(matrix, lon_mine, lon_hers):
    """Балл клетки таблицы. Точное соединение добавляет не больше 4 баллов.

    Добавка не переписывает таблицу: квадрат остаётся квадратом,
    даже если градусы далеки от точного аспекта.
    """
    mine = sign_index(lon_mine)
    hers = sign_index(lon_hers)
    base = matrix[hers][mine]
    closeness = max(0.0, 1.0 - separation(lon_mine, lon_hers) / 12.0)
    return min(100.0, base + 4.0 * closeness)


def _accumulate(natal, other):
    base_total = 0.0
    asc_total = 0.0
    rows = []
    for link in LINKS:
        value = pair_score(link.matrix, natal[link.mine_index], other[link.her_index])
        if link.in_base:
            base_total += value * link.weight
        else:
            asc_total += value * link.weight
        rows.append((link, value))
    return base_total, asc_total, rows


def score_both(natal, other):
    """Два итога: без Асцендента и с ним."""
    base_total, asc_total, _rows = _accumulate(natal, other)
    without = base_total / BASE_WEIGHT
    with_asc = (base_total + asc_total) / (BASE_WEIGHT + ASC_WEIGHT)
    return with_asc, without


def explain(natal, other, include_asc, seeker="man"):
    base_total, asc_total, rows = _accumulate(natal, other)
    weight_sum = BASE_WEIGHT + (ASC_WEIGHT if include_asc else 0)
    total = (base_total + (asc_total if include_asc else 0.0)) / weight_sum
    parts = []
    for link, value in rows:
        if not include_asc and not link.in_base:
            continue
        mine_idx, mine_sign, mine_degree = display_position(natal[link.mine_index])
        her_idx, her_sign, her_degree = display_position(other[link.her_index])
        from synastry.comments import describe_match

        parts.append(
            {
                "key": link.key,
                "title": title_for(link, seeker),
                "mine_key": link.mine_key,
                "mine_sign": mine_sign,
                "mine_degree": mine_degree,
                "mine_index": mine_idx,
                "her_sign": her_sign,
                "her_degree": her_degree,
                "her_index": her_idx,
                "score": round(value, 1),
                "weight": link.weight,
                "contribution": round(value * link.weight / weight_sum, 1),
                "comment": describe_match(
                    link,
                    sign_index(natal[link.mine_index]),
                    sign_index(other[link.her_index]),
                    seeker,
                ),
            }
        )
    return total, parts


def display_position(lon):
    """Знак и градус для показа. Округление не расходится с подписью знака."""
    lon = float(lon) % 360.0
    lon_r = round(lon + 1e-12, 2) % 360.0
    idx = int(lon_r // 30.0) % 12
    degree = round(lon_r - idx * 30.0, 2)
    if degree >= 30.0:
        idx = (idx + 1) % 12
        degree = 0.0
    return idx, SIGNS[idx], degree


def assert_preferences():
    """Шкалы симметричны и следуют аспекту знаков, а не симпатии к отдельным знакам."""
    if BASE_WEIGHT != 100:
        raise RuntimeError(f"Веса без Асцендента должны давать 100, сейчас {BASE_WEIGHT}")
    weights = {link.key: link.weight for link in LINKS}
    if not (
        weights["moon"] > weights["sun"] >= weights["moon-venus"]
        > weights["mars-venus"] > weights["mars-moon"] > weights["mercury"]
    ):
        raise RuntimeError("Веса: Луна, затем Солнце и Луна с Венерой, затем Марс с Венерой, Марс с Луной, Меркурий")
    for link in LINKS:
        matrix = link.matrix
        for mine in range(12):
            for hers in range(mine):
                if matrix[hers][mine] != matrix[mine][hers]:
                    raise RuntimeError(f"{link.title}: шкала должна быть симметричной")
    sun = LINK_BY_KEY["sun"].matrix
    virgo = [sun[her][5] for her in range(12)]
    if virgo[1] != virgo[9] or virgo[1] <= virgo[5]:
        raise RuntimeError("По Солнцу трин Девы должен быть выше соединения")
    if any(virgo[sign] >= virgo[5] for sign in (4, 8, 10)):
        raise RuntimeError("Лев, Стрелец и Водолей не должны обгонять Деву по Солнцу")
    venus = LINK_BY_KEY["mars-venus"].matrix
    cancer = [venus[her][3] for her in range(12)]
    if not (cancer[7] > cancer[9] > cancer[0] > cancer[4]):
        raise RuntimeError("У Марса в Раке трин Венеры выше оппозиции, оппозиция выше квадрата")
    if not (virgo[11] > virgo[5] > virgo[8]):
        raise RuntimeError("По Солнцу оппозиция Девы должна быть выше соединения, соединение выше квадрата")
    moon = LINK_BY_KEY["moon"].matrix
    moon_virgo = [moon[her][5] for her in range(12)]
    if not (moon_virgo[5] > moon_virgo[1] > moon_virgo[11] > moon_virgo[8]):
        raise RuntimeError("По Луне соединение выше трина, оппозиция выше квадрата")
    mercury = LINK_BY_KEY["mercury"].matrix
    mercury_row = mercury[0]
    if min(mercury_row) != mercury_row[3]:
        raise RuntimeError("Квадрат Меркурия должен быть самым низким баллом этой таблицы")
    mars_moon = LINK_BY_KEY["mars-moon"].matrix
    aries = [mars_moon[her][0] for her in range(12)]
    if not (aries[2] > aries[0] > aries[6] > aries[3]):
        raise RuntimeError("У Марса с Луной секстиль выше соединения, соединение выше оппозиции, оппозиция выше квадрата")
    moon_venus = LINK_BY_KEY["moon-venus"].matrix
    soft = moon_venus[5][3]
    if not (moon_venus[5][11] > 50 and moon_venus[5][8] > 50 and max(moon_venus[5][11], moon_venus[5][8]) < soft):
        raise RuntimeError("У Луны с Венерой квадрат и оппозиция остаются плюсом и ниже секстиля")
