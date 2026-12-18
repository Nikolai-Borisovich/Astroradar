"""Ответы теста -> веса знаков и балл момента неба."""

from synastry.tables import BODIES, SIGNS

from portrait.questions import BLURBS, TESTS, iter_questions, option_signs

# Сумма 116. Солнце и Меркурий весят одинаково и держат сезон,
# Луна — день, Асцендент — час, Марс и Венера отличают одно окно от другого.
BODY_WEIGHT = {
    "sun": 24.0,
    "moon": 24.0,
    "asc": 18.0,
    "mars": 14.0,
    "venus": 12.0,
    "mercury": 24.0,
}


class AnswerError(ValueError):
    pass


def _check_weights():
    if BODY_WEIGHT["mercury"] != BODY_WEIGHT["sun"]:
        raise RuntimeError("Меркурий должен весить столько же, сколько Солнце.")
    if abs(sum(BODY_WEIGHT.values()) - 116.0) > 1e-6:
        raise RuntimeError("Веса планет должны давать 116.")
    if set(BODY_WEIGHT) != {body.key for body in BODIES}:
        raise RuntimeError("Веса планет разошлись с порядком карты.")


_check_weights()


def _questions_by_id():
    found = {}
    for test, question in iter_questions():
        found[question["id"]] = (test, question)
    return found


_BY_ID = _questions_by_id()


def _raw_rows(answers, only_key=None):
    raw = {body.key: [0.0] * 12 for body in BODIES}
    expected = []
    for test in TESTS:
        if only_key is not None and test["key"] != only_key:
            continue
        for question in test["questions"]:
            expected.append(question["id"])
    missing = [qid for qid in expected if qid not in answers]
    if missing:
        raise AnswerError("Ответьте на все вопросы этого шага.")
    unknown = [qid for qid in answers if qid not in _BY_ID]
    if unknown:
        raise AnswerError("В ответах есть неизвестный вопрос.")
    for qid in expected:
        test, question = _BY_ID[qid]
        try:
            signs = option_signs(question, answers[qid])
        except KeyError:
            raise AnswerError("Выберите один из четырёх ответов.") from None
        share = 1.0 / len(signs)
        for sign in signs:
            raw[test["key"]][sign] += share
    return raw


def _normalize(raw):
    weights = {}
    for key, row in raw.items():
        total = sum(row)
        if total <= 0:
            weights[key] = [0.0] * 12
        else:
            weights[key] = [value / total for value in row]
    return weights


def weights_from_answers(answers):
    """Шесть рядов по 12 чисел. В каждом ряду сумма равна 1."""
    if not isinstance(answers, dict):
        raise AnswerError("Ответы пришли в неверном виде.")
    return _normalize(_raw_rows(answers))


def one_hot(signs_by_key):
    """Единица на одном знаке каждой точки. Нужна сверке с известной картой."""
    weights = {}
    for body in BODIES:
        row = [0.0] * 12
        sign = signs_by_key[body.key]
        if not 0 <= int(sign) <= 11:
            raise AnswerError("Знак вне зодиака.")
        row[int(sign)] = 1.0
        weights[body.key] = row
    return weights


# Три знака стихии идут в порядке зодиака: огонь с Овна, земля с Тельца.
ELEMENTS = (
    {"key": "fire", "title": "Огонь", "signs": (0, 4, 8)},
    {"key": "earth", "title": "Земля", "signs": (1, 5, 9)},
    {"key": "air", "title": "Воздух", "signs": (2, 6, 10)},
    {"key": "water", "title": "Вода", "signs": (3, 7, 11)},
)
_ELEMENT_BY_KEY = {item["key"]: item for item in ELEMENTS}


def _choice_row(choice):
    row = [0.0] * 12
    if isinstance(choice, dict):
        if "element" in choice and "sign" not in choice:
            item = _ELEMENT_BY_KEY.get(choice["element"])
            if item is None:
                raise AnswerError("Нет такой стихии.")
            share = 1.0 / len(item["signs"])
            for sign in item["signs"]:
                row[sign] = share
            return row
        if "sign" not in choice:
            raise AnswerError("Выберите знак или стихию для каждой планеты.")
        choice = choice["sign"]
    try:
        sign = int(choice)
    except (TypeError, ValueError):
        raise AnswerError("Выберите знак или стихию для каждой планеты.") from None
    if not 0 <= sign <= 11:
        raise AnswerError("Знак вне зодиака.")
    row[sign] = 1.0
    return row


def weights_from_signs(signs_by_key):
    """Прямой набор: у каждой точки либо один знак, либо стихия на три знака."""
    if not isinstance(signs_by_key, dict):
        raise AnswerError("Знаки пришли в неверном виде.")
    missing = [body.title for body in BODIES if body.key not in signs_by_key]
    if missing:
        raise AnswerError("Выберите знак или стихию для каждой планеты.")
    if any(key not in BODY_WEIGHT for key in signs_by_key):
        raise AnswerError("В наборе есть лишняя планета.")
    return {body.key: _choice_row(signs_by_key[body.key]) for body in BODIES}


def element_title(row):
    """Название стихии, если вес лежит ровно на трёх её знаках."""
    hot = tuple(index for index, value in enumerate(row) if value > 1e-9)
    for item in ELEMENTS:
        if hot == item["signs"]:
            return item["title"]
    return None


def peak_signs(row):
    best = max(row)
    if best <= 0:
        return []
    return [index for index, value in enumerate(row) if value >= best - 1e-9]


def moment_score(weights, sign_indexes):
    """Балл неба: вес точки умножен на долю ответа, севшую на фактический знак."""
    total = 0.0
    for body, sign in zip(BODIES, sign_indexes):
        total += BODY_WEIGHT[body.key] * weights[body.key][sign]
    return total


def ranked_signs(row):
    order = sorted(range(12), key=lambda sign: (-row[sign], sign))
    return order


def top_signs(row, limit=3):
    ranked = ranked_signs(row)
    best = row[ranked[0]]
    picked = []
    for sign in ranked:
        if len(picked) >= limit:
            break
        if row[sign] <= 0 and picked:
            break
        picked.append(sign)
        if row[sign] < best and len(picked) >= limit:
            break
    return picked


def _sign_payload(test_key, row, sign):
    return {
        "index": sign,
        "sign": SIGNS[sign],
        "share": round(row[sign] * 100.0, 1),
        "blurb": BLURBS[test_key][sign],
    }


def portrait_from_weights(weights):
    """Тройка знаков каждого теста, ещё без неба."""
    rows = []
    by_key = {test["key"]: test for test in TESTS}
    for body in BODIES:
        test = by_key[body.key]
        row = weights[body.key]
        signs = [_sign_payload(body.key, row, sign) for sign in top_signs(row)]
        rows.append(
            {
                "key": body.key,
                "title": test["title"],
                "planet": test["planet"],
                "element": element_title(row),
                "signs": signs,
            }
        )
    return rows


def reading_for(test_key, answers):
    if not isinstance(answers, dict):
        raise AnswerError("Ответы пришли в неверном виде.")
    known = {test["key"] for test in TESTS}
    if test_key not in known:
        raise AnswerError("Нет такого теста.")
    raw = _raw_rows(answers, only_key=test_key)
    weights = _normalize(raw)
    test = next(test for test in TESTS if test["key"] == test_key)
    signs = [_sign_payload(test_key, weights[test_key], sign) for sign in top_signs(weights[test_key])]
    return {
        "key": test_key,
        "title": test["title"],
        "planet": test["planet"],
        "signs": signs,
    }
