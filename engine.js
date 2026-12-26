/* Расчёт в браузере: знаки, окна даты и поиск партнёра.
   Долготы считает astronomy-engine, та же модель, что на локальном сервере. */
(function () {
  const DATA = window.ASTRO_DATA;
  const SIGNS = DATA.signs;
  const MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
  const BODY_WEIGHT = {sun: 24, moon: 24, asc: 18, mars: 14, venus: 12, mercury: 24};
  const BODIES = [
    ["sun", "Солнце"],
    ["moon", "Луна"],
    ["mercury", "Меркурий"],
    ["venus", "Венера"],
    ["mars", "Марс"],
    ["asc", "Асцендент"],
  ];
  const ELEMENTS = [
    {key: "fire", title: "Огонь", signs: [0, 4, 8]},
    {key: "earth", title: "Земля", signs: [1, 5, 9]},
    {key: "air", title: "Воздух", signs: [2, 6, 10]},
    {key: "water", title: "Вода", signs: [3, 7, 11]},
  ];
  const MOSCOW = {lat: 55.7558, lon: 37.6173, tz: "Europe/Moscow"};
  const PORTRAIT_STEP = 20 * 60 * 1000;
  const PLURAL = new Set([2, 6, 11]);
  const LABEL = {
    sun: "по Солнцу",
    moon: "по Луне",
    mercury: "по Меркурию",
    "mars-venus": "по Марсу с её Венерой",
    "mars-moon": "по Марсу с её Луной",
    "moon-venus": "по Луне с её Венерой",
    asc: "по Асценденту",
  };
  const WOMAN_ENDS = {
    sun: ["вашего Солнца", "его Солнца"],
    moon: ["вашей Луны", "его Луны"],
    mercury: ["вашего Меркурия", "его Меркурия"],
    "mars-venus": ["вашей Венеры", "его Марса"],
    "mars-moon": ["вашей Луны", "его Марса"],
    "moon-venus": ["вашей Венеры", "его Луны"],
    asc: ["вашего Асцендента", "его Асцендента"],
  };

  function byGap(scores) {
    const matrix = [];
    for (let hers = 0; hers < 12; hers += 1) {
      const row = [];
      for (let mine = 0; mine < 12; mine += 1) {
        const gap = Math.abs(mine - hers) % 12;
        row.push(scores[Math.min(gap, 12 - gap)]);
      }
      matrix.push(row);
    }
    return matrix;
  }

  const LINKS = [
    {key: "sun", title: "Солнце и её Солнце", woman: "Ваше Солнце и его Солнце", weight: 20, about: "Как сходятся характеры и сюжет жизни.", mine: 0, hers: 0, mineKey: "sun", herKey: "sun", base: true, scores: [72, 40, 88, 32, 94, 26, 80]},
    {key: "moon", title: "Луна и её Луна", woman: "Ваша Луна и его Луна", weight: 22, about: "Быт и эмоциональный ритм.", mine: 1, hers: 1, mineKey: "moon", herKey: "moon", base: true, scores: [94, 42, 84, 26, 90, 34, 58]},
    {key: "mercury", title: "Меркурий и её Меркурий", woman: "Ваш Меркурий и его Меркурий", weight: 10, about: "Разговор: как вы формулируете мысль и как это слышит она.", mine: 2, hers: 2, mineKey: "mercury", herKey: "mercury", base: true, scores: [82, 40, 76, 22, 90, 30, 46]},
    {key: "mars-venus", title: "Ваш Марс и её Венера", woman: "Его Марс и ваша Венера", weight: 16, about: "Ваш способ хотеть и её способ принимать любовь.", mine: 4, hers: 3, mineKey: "mars", herKey: "venus", base: true, scores: [96, 36, 86, 62, 92, 30, 74]},
    {key: "mars-moon", title: "Ваш Марс и её Луна", woman: "Его Марс и ваша Луна", weight: 14, about: "Не пугает ли ваш темперамент её чувства.", mine: 4, hers: 1, mineKey: "mars", herKey: "moon", base: true, scores: [46, 30, 82, 22, 90, 26, 34]},
    {key: "moon-venus", title: "Ваша Луна и её Венера", woman: "Ваша Луна и его Венера", weight: 18, about: "Кормит ли её нежность ваши нужды.", mine: 1, hers: 3, mineKey: "moon", herKey: "venus", base: true, scores: [96, 40, 86, 58, 92, 32, 64]},
    {key: "asc", title: "Асцендент и её Асцендент", woman: "Ваш Асцендент и его Асцендент", weight: 8, about: "Первое впечатление и манера, не любовь. В сумму входит, только если вы его включите.", mine: 5, hers: 5, mineKey: "asc", herKey: "asc", base: false, scores: [84, 36, 80, 28, 90, 26, 76]},
  ];
  for (const link of LINKS) link.matrix = byGap(link.scores);
  const BASE_WEIGHT = LINKS.filter((link) => link.base).reduce((sum, link) => sum + link.weight, 0);
  const ASC_WEIGHT = LINKS.filter((link) => !link.base).reduce((sum, link) => sum + link.weight, 0);

  const TESTS = DATA.tests;
  const BY_ID = {};
  for (const test of TESTS) {
    for (const question of test.questions) BY_ID[question.id] = [test, question];
  }

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function roundDigits(value, digits) {
    const factor = 10 ** digits;
    return Math.round((value + 1e-12) * factor) / factor;
  }

  function norm(lon) {
    return ((lon % 360) + 360) % 360;
  }

  function signIndex(lon) {
    return Math.floor(norm(lon) / 30) % 12;
  }

  const zoneFormats = {};

  function partsInZone(ms, timeZone) {
    let format = zoneFormats[timeZone];
    if (!format) {
      format = new Intl.DateTimeFormat("en-US", {
        timeZone,
        hourCycle: "h23",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      zoneFormats[timeZone] = format;
    }
    const bag = {};
    for (const part of format.formatToParts(new Date(ms))) {
      if (part.type !== "literal") bag[part.type] = part.value;
    }
    if (bag.hour === "24") bag.hour = "00";
    return bag;
  }

  let lastBreath = 0;

  async function breathe(cancelled) {
    const now = performance.now();
    if (now - lastBreath < 40) return;
    lastBreath = now;
    if (cancelled && cancelled()) throw new Error("stopped");
    await new Promise((resolve) => setTimeout(resolve, 0));
  }

  function offsetMinutes(ms, timeZone) {
    const bag = partsInZone(ms, timeZone);
    const asUtc = Date.UTC(+bag.year, +bag.month - 1, +bag.day, +bag.hour, +bag.minute, +bag.second);
    return Math.round((asUtc - ms) / 60000);
  }

  function offsetLabel(minutes) {
    const sign = minutes >= 0 ? "+" : "-";
    const abs = Math.abs(minutes);
    const hours = Math.floor(abs / 60);
    const mins = abs % 60;
    if (mins === 0) return `UTC${sign}${hours}`;
    return `UTC${sign}${hours}:${pad(mins)}`;
  }

  function wallToUtc(y, m, d, h, mi, timeZone) {
    const guess = Date.UTC(y, m - 1, d, h, mi);
    const utc = guess - offsetMinutes(guess - offsetMinutes(guess, timeZone) * 60000, timeZone) * 60000;
    const found = [];
    for (const delta of [0, -60, 60, -120, 120]) {
      const candidate = utc + delta * 60000;
      const bag = partsInZone(candidate, timeZone);
      if (+bag.year === y && +bag.month === m && +bag.day === d && +bag.hour === h && +bag.minute === mi) {
        if (!found.includes(candidate)) found.push(candidate);
      }
    }
    found.sort((a, b) => a - b);
    return found;
  }

  function addDays(y, m, d, count) {
    const next = new Date(Date.UTC(y, m - 1, d + count));
    return [next.getUTCFullYear(), next.getUTCMonth() + 1, next.getUTCDate()];
  }

  function dateKey(y, m, d) {
    return `${y}-${pad(m)}-${pad(d)}`;
  }

  function rangeTooLong(startText, endText) {
    const [sy, sm, sd] = startText.split("-").map(Number);
    const [ey, em, ed] = endText.split("-").map(Number);
    let day = sd;
    if (new Date(Date.UTC(sy + 5, sm - 1, day)).getUTCDate() !== day) day = 28;
    return Date.UTC(ey, em - 1, ed) > Date.UTC(sy + 5, sm - 1, day);
  }

  function parseDate(value, label) {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new Error(`${label}: нужна дата в формате ГГГГ-ММ-ДД.`);
    }
    const [y, m, d] = value.split("-").map(Number);
    const check = dateKey(...addDays(y, m, d, 0));
    if (check !== value) throw new Error(`${label}: нужна дата в формате ГГГГ-ММ-ДД.`);
    return [y, m, d];
  }

  function parseTime(value) {
    if (!value || typeof value !== "string" || !/^\d{2}:\d{2}/.test(value.trim())) {
      throw new Error("Время нужно в виде ЧЧ:ММ.");
    }
    const [h, mi] = value.trim().split(":").map(Number);
    if (h > 23 || mi > 59) throw new Error("Время нужно в виде ЧЧ:ММ.");
    return [h, mi];
  }

  function localMidnightUtc(y, m, d, timeZone) {
    let hits = wallToUtc(y, m, d, 0, 0, timeZone);
    if (!hits.length) hits = wallToUtc(y, m, d, 1, 0, timeZone);
    return hits[0];
  }

  function describe(ms, timeZone, fold) {
    const bag = partsInZone(ms, timeZone);
    const utc = new Date(ms);
    return {
      fold,
      offset: offsetLabel(offsetMinutes(ms, timeZone)),
      local: `${bag.year}-${bag.month}-${bag.day} ${bag.hour}:${bag.minute}`,
      utc: `${utc.getUTCFullYear()}-${pad(utc.getUTCMonth() + 1)}-${pad(utc.getUTCDate())} ${pad(utc.getUTCHours())}:${pad(utc.getUTCMinutes())}`,
      ms,
    };
  }

  function resolveLocal(dateValue, timeValue, timeZone, fold) {
    const [y, m, d] = dateValue;
    const [h, mi] = timeValue;
    const hits = wallToUtc(y, m, d, h, mi, timeZone);
    if (!hits.length) {
      const probe = Date.UTC(y, m - 1, d, h, mi);
      const bag = partsInZone(probe, timeZone);
      throw new Error(`Этого показания часов не было: стрелки перевели вперёд. Рядом существующее время: ${bag.hour}:${bag.minute} (${offsetLabel(offsetMinutes(probe, timeZone))}).`);
    }
    if (hits.length > 1 && (fold === null || fold === undefined || fold === "")) {
      const error = new Error("время было дважды");
      error.choice = hits.map((ms, index) => describe(ms, timeZone, index));
      throw error;
    }
    const index = hits.length > 1 ? Number(fold) : 0;
    if (hits.length > 1 && index !== 0 && index !== 1) {
      throw new Error("Нужно выбрать один из двух проходов этого часа.");
    }
    return describe(hits[index] || hits[0], timeZone, index);
  }

  function ascendant(date, lat, lon) {
    const gast = Astronomy.SiderealTime(date);
    const lst = ((gast + lon / 15) % 24 + 24) % 24;
    const ramc = lst * 15 * Astronomy.DEG2RAD;
    const eps = Astronomy.e_tilt(date).tobl * Astronomy.DEG2RAD;
    const phi = lat * Astronomy.DEG2RAD;
    const asc = Math.atan2(
      Math.cos(ramc),
      -(Math.sin(ramc) * Math.cos(eps) + Math.tan(phi) * Math.sin(eps)),
    );
    return norm(asc * Astronomy.RAD2DEG);
  }

  function longitudes(date, lat, lon) {
    const sun = Astronomy.SunPosition(date).elon;
    const moon = Astronomy.EclipticGeoMoon(date).lon;
    function planet(body) {
      return Astronomy.Ecliptic(Astronomy.GeoVector(body, date, true)).elon;
    }
    return [
      norm(sun),
      norm(moon),
      norm(planet(Astronomy.Body.Mercury)),
      norm(planet(Astronomy.Body.Venus)),
      norm(planet(Astronomy.Body.Mars)),
      ascendant(date, lat, lon),
    ];
  }

  function signsOf(date, lat, lon) {
    return longitudes(date, lat, lon).map(signIndex);
  }

  function choiceRow(choice) {
    const row = Array(12).fill(0);
    if (choice && typeof choice === "object") {
      if (choice.element !== undefined && choice.sign === undefined) {
        const item = ELEMENTS.find((element) => element.key === choice.element);
        if (!item) throw new Error("Нет такой стихии.");
        const share = 1 / item.signs.length;
        for (const sign of item.signs) row[sign] = share;
        return row;
      }
      if (choice.sign === undefined) throw new Error("Выберите знак или стихию для каждой планеты.");
      choice = choice.sign;
    }
    const sign = Number(choice);
    if (!Number.isInteger(sign) || sign < 0 || sign > 11) {
      throw new Error("Выберите знак или стихию для каждой планеты.");
    }
    row[sign] = 1;
    return row;
  }

  function weightsFromSigns(signs) {
    if (!signs || typeof signs !== "object") throw new Error("Знаки пришли в неверном виде.");
    const missing = BODIES.filter(([key]) => !(key in signs)).map(([, title]) => title);
    if (missing.length) throw new Error("Выберите знак или стихию для каждой планеты.");
    if (Object.keys(signs).some((key) => !(key in BODY_WEIGHT))) throw new Error("В наборе есть лишняя планета.");
    const weights = {};
    for (const [key] of BODIES) weights[key] = choiceRow(signs[key]);
    return weights;
  }

  function rawRows(answers, onlyKey) {
    const raw = {};
    for (const [key] of BODIES) raw[key] = Array(12).fill(0);
    const expected = [];
    for (const test of TESTS) {
      if (onlyKey && test.key !== onlyKey) continue;
      for (const question of test.questions) expected.push(question.id);
    }
    if (expected.some((id) => !(id in answers))) throw new Error("Ответьте на все вопросы этого шага.");
    if (Object.keys(answers).some((id) => !(id in BY_ID))) throw new Error("В ответах есть неизвестный вопрос.");
    for (const id of expected) {
      const [test, question] = BY_ID[id];
      const option = question.options.find((item) => item.id === answers[id]);
      if (!option) throw new Error("Выберите один из четырёх ответов.");
      const share = 1 / option.signs.length;
      for (const sign of option.signs) raw[test.key][sign] += share;
    }
    return raw;
  }

  function normalize(raw) {
    const weights = {};
    for (const [key, row] of Object.entries(raw)) {
      const total = row.reduce((sum, value) => sum + value, 0);
      weights[key] = total <= 0 ? Array(12).fill(0) : row.map((value) => value / total);
    }
    return weights;
  }

  function weightsFromAnswers(answers) {
    if (!answers || typeof answers !== "object") throw new Error("Ответы пришли в неверном виде.");
    return normalize(rawRows(answers));
  }

  function elementTitle(row) {
    const hot = row.map((value, index) => (value > 1e-9 ? index : -1)).filter((index) => index >= 0);
    for (const item of ELEMENTS) {
      if (hot.length === item.signs.length && hot.every((sign, index) => sign === item.signs[index])) return item.title;
    }
    return null;
  }

  function peakSigns(row) {
    const best = Math.max(...row);
    if (best <= 0) return [];
    return row.map((value, index) => (value >= best - 1e-9 ? index : -1)).filter((index) => index >= 0);
  }

  function rankedSigns(row) {
    return [...row.keys()].sort((a, b) => row[b] - row[a] || a - b);
  }

  function topSigns(row) {
    const ranked = rankedSigns(row);
    const best = row[ranked[0]];
    const picked = [];
    for (const sign of ranked) {
      if (picked.length >= 3) break;
      if (row[sign] <= 0 && picked.length) break;
      picked.push(sign);
      if (row[sign] < best && picked.length >= 3) break;
    }
    return picked;
  }

  function signPayload(testKey, row, sign) {
    return {
      index: sign,
      sign: SIGNS[sign],
      share: roundDigits(row[sign] * 100, 1),
      blurb: DATA.blurbs[testKey][sign],
    };
  }

  function portraitFromWeights(weights) {
    const byKey = Object.fromEntries(TESTS.map((test) => [test.key, test]));
    return BODIES.map(([key]) => {
      const test = byKey[key];
      const row = weights[key];
      return {
        key,
        title: test.title,
        planet: test.planet,
        element: elementTitle(row),
        signs: topSigns(row).map((sign) => signPayload(key, row, sign)),
      };
    });
  }

  function readingFor(testKey, answers) {
    if (!answers || typeof answers !== "object") throw new Error("Ответы пришли в неверном виде.");
    if (!TESTS.some((test) => test.key === testKey)) throw new Error("Нет такого теста.");
    const weights = normalize(rawRows(answers, testKey));
    const test = TESTS.find((item) => item.key === testKey);
    return {
      key: testKey,
      title: test.title,
      planet: test.planet,
      signs: topSigns(weights[testKey]).map((sign) => signPayload(testKey, weights[testKey], sign)),
    };
  }

  function momentScore(weights, signs) {
    let total = 0;
    BODIES.forEach(([key], index) => {
      total += BODY_WEIGHT[key] * weights[key][signs[index]];
    });
    return total;
  }

  function fmtDate(y, m, d) {
    return `${d} ${MONTHS[m - 1]} ${y}`;
  }

  function fmtClock(h, mi) {
    return `${pad(h)}:${pad(mi)}`;
  }

  function localParts(ms, timeZone) {
    const bag = partsInZone(ms, timeZone);
    return {y: +bag.year, m: +bag.month, d: +bag.day, h: +bag.hour, mi: +bag.minute, offset: offsetLabel(offsetMinutes(ms, timeZone))};
  }

  function stamp(ms, timeZone) {
    const part = localParts(ms, timeZone);
    return `${dateKey(part.y, part.m, part.d)}T${fmtClock(part.h, part.mi)}`;
  }

  function portraitLabel(startMs, endMs) {
    const last = localParts(endMs - PORTRAIT_STEP, MOSCOW.tz);
    const start = localParts(startMs, MOSCOW.tz);
    const end = localParts(endMs, MOSCOW.tz);
    if (start.y === last.y && start.m === last.m && start.d === last.d) {
      return `${fmtDate(start.y, start.m, start.d)}, ${fmtClock(start.h, start.mi)}–${fmtClock(end.h, end.mi)}`;
    }
    if (start.y === last.y) {
      return `${start.d} ${MONTHS[start.m - 1]} ${fmtClock(start.h, start.mi)} – ${last.d} ${MONTHS[last.m - 1]} ${last.y} ${fmtClock(end.h, end.mi)}`;
    }
    return `${fmtDate(start.y, start.m, start.d)} ${fmtClock(start.h, start.mi)} – ${fmtDate(last.y, last.m, last.d)} ${fmtClock(end.h, end.mi)}`;
  }

  function gap(a, b) {
    const distance = Math.abs(a - b) % 12;
    return Math.min(distance, 12 - distance);
  }

  function portraitNotes(weights, signs) {
    const sun = signs[0];
    const notes = [];
    function off(key, sign) {
      return !peakSigns(weights[key]).includes(sign);
    }
    function nearest(key) {
      return Math.min(...peakSigns(weights[key]).map((sign) => gap(sun, sign)));
    }
    if (off("mercury", signs[2])) {
      notes.push(nearest("mercury") > 1
        ? "Меркурий не отходит от Солнца дальше соседнего знака, поэтому речь в эти даты слабее выбранного."
        : "По речи небо в эти даты слабее выбранного.");
    }
    if (off("venus", signs[3])) {
      notes.push(nearest("venus") > 2
        ? "Венера не отходит от Солнца дальше двух знаков, поэтому вкус в эти даты слабее выбранного."
        : "По привязанности небо в эти даты слабее выбранного.");
    }
    return notes;
  }

  function portraitBodies(weights, signs) {
    return BODIES.map(([key, title], index) => {
      const row = weights[key];
      const sign = signs[index];
      return {
        key,
        title,
        sign: SIGNS[sign],
        wanted: elementTitle(row) || SIGNS[rankedSigns(row)[0]],
        points: roundDigits(BODY_WEIGHT[key] * row[sign], 1),
        weight: BODY_WEIGHT[key],
        matched: peakSigns(row).includes(sign),
        blurb: DATA.blurbs[key][sign],
      };
    });
  }

  function packPortrait(run, weights) {
    let peak = run[0];
    for (const item of run) {
      if (item[1] > peak[1] || (item[1] === peak[1] && item[0] < peak[0])) peak = item;
    }
    const start = run[0][0];
    const end = run[run.length - 1][0] + PORTRAIT_STEP;
    const signs = signsOf(new Date(peak[0]), MOSCOW.lat, MOSCOW.lon);
    return {
      start: stamp(start, MOSCOW.tz),
      end: stamp(end, MOSCOW.tz),
      peak: stamp(peak[0], MOSCOW.tz),
      label: portraitLabel(start, end),
      score: roundDigits(peak[1], 1),
      bodies: portraitBodies(weights, signs),
      notes: portraitNotes(weights, signs),
    };
  }

  function mergePortrait(samples, floor) {
    const runs = [];
    let run = [];
    for (const sample of samples) {
      if (sample[1] < floor) {
        if (run.length) runs.push(run);
        run = [];
        continue;
      }
      if (run.length && sample[0] - run[run.length - 1][0] > PORTRAIT_STEP + 30000) {
        runs.push(run);
        run = [];
      }
      run.push(sample);
    }
    if (run.length) runs.push(run);
    return runs;
  }

  function floorOf(scores, best) {
    let margin = 4;
    const total = scores.length;
    while (margin > 0.25) {
      const kept = scores.reduce((count, score) => count + (score >= best - margin ? 1 : 0), 0);
      if (total === 0 || kept / total <= 0.08) break;
      margin -= 0.5;
    }
    return best - margin;
  }

  async function searchPortrait(weights, startText, endText, progress, cancelled) {
    const start = parseDate(startText, "Начало поиска");
    const end = parseDate(endText, "Конец поиска");
    if (dateKey(...end) < dateKey(...start)) throw new Error("Конец поиска раньше начала.");
    if (rangeTooLong(startText, endText)) throw new Error("Диапазон длиннее 5 лет. Сузьте годы поиска.");
    const samples = [];
    const daily = [];
    let best = -1;
    let cursor = start;
    let done = 0;
    const total = Math.round(
      (Date.UTC(end[0], end[1] - 1, end[2]) - Date.UTC(start[0], start[1] - 1, start[2])) / 86400000,
    ) + 1;
    while (dateKey(...cursor) <= dateKey(...end)) {
      if (cancelled()) throw new Error("stopped");
      const next = addDays(...cursor, 1);
      const from = localMidnightUtc(...cursor, MOSCOW.tz);
      const to = localMidnightUtc(...next, MOSCOW.tz);
      let dayBest = -1;
      for (let moment = from; moment < to; moment += PORTRAIT_STEP) {
        const score = momentScore(weights, signsOf(new Date(moment), MOSCOW.lat, MOSCOW.lon));
        samples.push([moment, score]);
        if (score > dayBest) dayBest = score;
        await breathe(cancelled);
      }
      daily.push({date: dateKey(...cursor), score: roundDigits(dayBest, 1)});
      if (dayBest > best) best = dayBest;
      done += 1;
      if (done === 1 || done === total || done % 3 === 0) {
        progress(done / total, `Смотрю ${cursor[0]}`);
      }
      cursor = next;
    }
    if (!samples.length) throw new Error("В этих годах нечего считать.");
    const floor = floorOf(samples.map((sample) => sample[1]), best);
    const windows = mergePortrait(samples, floor).map((run) => packPortrait(run, weights));
    windows.sort((a, b) => b.score - a.score || (a.start < b.start ? -1 : 1));
    return {
      score_max: roundDigits(best, 1),
      score_total: Object.values(BODY_WEIGHT).reduce((sum, value) => sum + value, 0),
      windows: windows.slice(0, 12),
      window_count: windows.length,
      days: daily,
      step_minutes: 20,
      city: "Москва",
      range_start: dateKey(...start),
      range_end: dateKey(...end),
      portrait: portraitFromWeights(weights),
    };
  }

  function dayHours(weights, dayText, startText, endText) {
    const day = parseDate(dayText, "День");
    const start = parseDate(startText, "Начало поиска");
    const end = parseDate(endText, "Конец поиска");
    const key = dateKey(...day);
    if (key < dateKey(...start) || key > dateKey(...end)) throw new Error("Этот день вне выбранных лет.");
    const next = addDays(...day, 1);
    const from = localMidnightUtc(...day, MOSCOW.tz);
    const to = localMidnightUtc(...next, MOSCOW.tz);
    const hours = [];
    for (let moment = from; moment < to; moment += PORTRAIT_STEP) {
      const signs = signsOf(new Date(moment), MOSCOW.lat, MOSCOW.lon);
      const part = localParts(moment, MOSCOW.tz);
      hours.push({
        time: fmtClock(part.h, part.mi),
        offset: part.offset,
        score: roundDigits(momentScore(weights, signs), 1),
        bodies: BODIES.map(([, title], index) => ({title, sign: SIGNS[signs[index]]})),
      });
    }
    const counts = {};
    for (const row of hours) counts[row.time] = (counts[row.time] || 0) + 1;
    for (const row of hours) row.repeat = counts[row.time] > 1;
    return {date: key, label: fmtDate(...day), hours};
  }

  function separation(a, b) {
    let sep = Math.abs(norm(a) - norm(b)) % 360;
    if (sep > 180) sep = 360 - sep;
    return sep;
  }

  function pairScore(matrix, lonMine, lonHers) {
    const base = matrix[signIndex(lonHers)][signIndex(lonMine)];
    const closeness = Math.max(0, 1 - separation(lonMine, lonHers) / 12);
    return Math.min(100, base + 4 * closeness);
  }

  function titleFor(link, seeker) {
    return seeker === "woman" ? link.woman : link.title;
  }

  function manAndWoman(seekerLons, partnerLons, seeker) {
    if (seeker === "woman") return [partnerLons, seekerLons];
    return [seekerLons, partnerLons];
  }

  function scoreBoth(man, woman) {
    let base = 0;
    let asc = 0;
    for (const link of LINKS) {
      const value = pairScore(link.matrix, man[link.mine], woman[link.hers]);
      if (link.base) base += value * link.weight;
      else asc += value * link.weight;
    }
    return [ (base + asc) / (BASE_WEIGHT + ASC_WEIGHT), base / BASE_WEIGHT ];
  }

  function columnOf(link, index) {
    const column = link.matrix.map((row) => row[index]);
    const ranked = column.map((score, sign) => sign).sort((a, b) => column[b] - column[a] || a - b);
    return [column, ranked];
  }

  function ownAdvice(link, mineIndex) {
    const [, ranked] = columnOf(link, mineIndex);
    const [best, second, third] = ranked;
    const [main, becauseSecond, becauseThird] = DATA.lines[link.key][mineIndex];
    const verb = PLURAL.has(best) ? "являются" : "является";
    const title = PLURAL.has(best) ? "Лучшими" : "Лучшим";
    return `${title} ${LABEL[link.key]} для ${DATA.genitive[mineIndex]} ${verb} ${SIGNS[best]}: ${main}. Также хороши ${SIGNS[second]} из-за ${becauseSecond} и ${SIGNS[third]} из-за ${becauseThird}.`;
  }

  function bestLine(link, fixedIndex, fixedName, otherName) {
    const [column, ranked] = columnOf(link, fixedIndex);
    const [best, second, third] = ranked;
    return `Для ${fixedName} ${DATA.signIn[fixedIndex]} лучшие знаки ${otherName}: ${SIGNS[best]} (${column[best]}), ${SIGNS[second]} (${column[second]}), ${SIGNS[third]} (${column[third]}).`;
  }

  function describeMatch(link, mineIndex, herIndex, seeker) {
    if (seeker === "woman") {
      const [column, ranked] = columnOf(link, herIndex);
      const place = ranked.indexOf(mineIndex) + 1;
      const [fixedName, otherName] = WOMAN_ENDS[link.key];
      return `${bestLine(link, herIndex, fixedName, otherName)} Сейчас у него ${DATA.signIn[mineIndex]}: ${column[mineIndex]} баллов, ${place}-е место из 12.`;
    }
    const [column, ranked] = columnOf(link, mineIndex);
    const place = ranked.indexOf(herIndex) + 1;
    return `${ownAdvice(link, mineIndex)} Сейчас у неё ${DATA.signIn[herIndex]}: ${column[herIndex]} баллов, ${place}-е место из 12.`;
  }

  function explain(man, woman, includeAsc, seeker) {
    let base = 0;
    let asc = 0;
    const rows = [];
    for (const link of LINKS) {
      const value = pairScore(link.matrix, man[link.mine], woman[link.hers]);
      if (link.base) base += value * link.weight;
      else asc += value * link.weight;
      rows.push([link, value]);
    }
    const weightSum = BASE_WEIGHT + (includeAsc ? ASC_WEIGHT : 0);
    const total = (base + (includeAsc ? asc : 0)) / weightSum;
    const parts = [];
    for (const [link, value] of rows) {
      if (!includeAsc && !link.base) continue;
      const mine = displayPosition(man[link.mine]);
      const hers = displayPosition(woman[link.hers]);
      parts.push({
        key: link.key,
        title: titleFor(link, seeker),
        mine_key: link.mineKey,
        mine_sign: mine.sign,
        mine_degree: mine.degree,
        mine_index: mine.index,
        her_sign: hers.sign,
        her_degree: hers.degree,
        her_index: hers.index,
        score: roundDigits(value, 1),
        weight: link.weight,
        contribution: roundDigits(value * link.weight / weightSum, 1),
        comment: describeMatch(link, signIndex(man[link.mine]), signIndex(woman[link.hers]), seeker),
      });
    }
    return [total, parts];
  }

  function displayPosition(lon) {
    let lonR = roundDigits(norm(lon), 2);
    let index = Math.floor(lonR / 30) % 12;
    let degree = roundDigits(lonR - index * 30, 2);
    if (degree >= 30) {
      index = (index + 1) % 12;
      degree = 0;
    }
    return {index, sign: SIGNS[index], degree};
  }

  function positionsPayload(lons) {
    return BODIES.map(([key, title], index) => {
      const shown = displayPosition(lons[index]);
      return {
        key,
        title,
        sign_index: shown.index,
        sign: shown.sign,
        degree: shown.degree,
        longitude: roundDigits(norm(lons[index]), 4),
      };
    });
  }

  function readingsFor(lons, seeker) {
    return LINKS.map((link) => {
      if (seeker === "woman") {
        const sign = signIndex(lons[link.hers]);
        const [fixedName, otherName] = WOMAN_ENDS[link.key];
        return {
          key: link.key,
          mine_key: link.mineKey,
          mine_index: sign,
          axis: "row",
          title: titleFor(link, seeker),
          advice: bestLine(link, sign, fixedName, otherName),
        };
      }
      const sign = signIndex(lons[link.mine]);
      return {
        key: link.key,
        mine_key: link.mineKey,
        mine_index: sign,
        axis: "column",
        title: titleFor(link, seeker),
        advice: ownAdvice(link, sign),
      };
    });
  }

  function cityByKey(key) {
    const city = DATA.cities.find((item) => item.key === (key || "moscow"));
    if (!city) throw new Error("Выберите город из списка.");
    return city;
  }

  function runsOf(flags) {
    const runs = [];
    let start = null;
    let end = null;
    flags.forEach((flag, index) => {
      if (flag) {
        if (start === null) start = index;
        end = index;
      } else if (start !== null) {
        runs.push([start, end]);
        start = null;
      }
    });
    if (start !== null) runs.push([start, end]);
    return runs;
  }

  function mergeSpans(spans) {
    if (!spans.length) return [];
    const ordered = spans.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const merged = [[ordered[0][0], ordered[0][1]]];
    for (let i = 1; i < ordered.length; i += 1) {
      const a = ordered[i][0];
      const b = ordered[i][1];
      const last = merged[merged.length - 1];
      if (a <= last[1] + 1) last[1] = Math.max(last[1], b);
      else merged.push([a, b]);
    }
    return merged;
  }

  function highSpans(scores, margin) {
    let best = scores[0];
    for (let i = 1; i < scores.length; i += 1) {
      if (scores[i] > best) best = scores[i];
    }
    return [runsOf(scores.map((score) => score >= best - margin)), best];
  }

  function prepareSpans(scores, deep) {
    let margin = deep ? 8 : 5;
    let [spans] = highSpans(scores, margin);
    const coverage = spans.reduce((sum, [a, b]) => sum + (b - a + 1), 0) / (scores.length || 1);
    if (!deep && coverage > 0.2) [spans] = highSpans(scores, 2.5);
    const pad = Math.floor(30 / 5) + 1;
    const last = scores.length - 1;
    return mergeSpans(spans.map(([a, b]) => [Math.max(0, a - pad), Math.min(last, b + pad)]));
  }

  function isoWeek(y, m, d) {
    const date = new Date(Date.UTC(y, m - 1, d));
    const day = date.getUTCDay() || 7;
    date.setUTCDate(date.getUTCDate() + 4 - day);
    const yearStart = Date.UTC(date.getUTCFullYear(), 0, 1);
    const week = Math.ceil(((date.getTime() - yearStart) / 86400000 + 1) / 7);
    return {year: date.getUTCFullYear(), week};
  }

  function isoMonday(year, week) {
    const jan4 = new Date(Date.UTC(year, 0, 4));
    const jan4Day = jan4.getUTCDay() || 7;
    const monday = new Date(jan4);
    monday.setUTCDate(jan4.getUTCDate() - (jan4Day - 1) + (week - 1) * 7);
    return [monday.getUTCFullYear(), monday.getUTCMonth() + 1, monday.getUTCDate()];
  }

  function spanDates(a, b) {
    if (a.y === b.y && a.m === b.m && a.d === b.d) return fmtDate(a.y, a.m, a.d);
    if (a.y === b.y && a.m === b.m) return `${a.d}–${b.d} ${MONTHS[a.m - 1]} ${a.y}`;
    if (a.y === b.y) return `${a.d} ${MONTHS[a.m - 1]} – ${b.d} ${MONTHS[b.m - 1]} ${a.y}`;
    return `${fmtDate(a.y, a.m, a.d)} – ${fmtDate(b.y, b.m, b.d)}`;
  }

  function windowLabel(start, end) {
    if (start.y === end.y && start.m === end.m && start.d === end.d) {
      return `${fmtDate(start.y, start.m, start.d)}, ${fmtClock(start.h, start.mi)}–${fmtClock(end.h, end.mi)}`;
    }
    return `${fmtDate(start.y, start.m, start.d)} ${fmtClock(start.h, start.mi)} – ${fmtDate(end.y, end.m, end.d)} ${fmtClock(end.h, end.mi)}`;
  }

  function spaceStamp(ms, timeZone) {
    const part = localParts(ms, timeZone);
    return `${dateKey(part.y, part.m, part.d)} ${fmtClock(part.h, part.mi)}`;
  }

  function mergeWindows(windows) {
    if (!windows.length) return [];
    const merged = [windows[0].slice()];
    for (const [start, end, peak, score] of windows.slice(1)) {
      const prev = merged[merged.length - 1];
      if (start <= prev[1] + 5) {
        prev[1] = Math.max(prev[1], end);
        if (score > prev[3]) {
          prev[3] = score;
          prev[2] = peak;
        }
      } else merged.push([start, end, peak, score]);
    }
    return merged;
  }

  function todDiff(a, b) {
    const d = Math.abs(a - b) % 1440;
    return Math.min(d, 1440 - d);
  }

  function cluster(windows) {
    const series = [];
    let current = null;
    for (const window of windows) {
      const [start, end, peak, score] = window;
      if (!current) {
        current = {windows: [window], lastEnd: end, lastPeak: peak % 1440, peakScore: score, peakMin: peak};
        continue;
      }
      if (start - current.lastEnd <= 36 * 60 && todDiff(peak, current.lastPeak) <= 120) {
        current.windows.push(window);
        current.lastEnd = end;
        current.lastPeak = peak;
        if (score > current.peakScore) {
          current.peakScore = score;
          current.peakMin = peak;
        }
      } else {
        series.push(current);
        current = {windows: [window], lastEnd: end, lastPeak: peak % 1440, peakScore: score, peakMin: peak};
      }
    }
    if (current) series.push(current);
    return series;
  }

  async function windowsFor(fine, scoreIndex, best, band) {
    const threshold = best - band;
    const raw = [];
    let run = null;
    let prev = null;
    for (let index = 0; index < fine.length; index += 1) {
      if ((index & 8191) === 0) await breathe();
      const point = fine[index];
      const minute = point[0];
      const total = point[scoreIndex];
      const continuous = prev !== null && minute === prev + 1;
      if (total >= threshold && continuous && run) {
        run[1] = minute;
        if (total > run[3]) {
          run[2] = minute;
          run[3] = total;
        }
      } else {
        if (run) raw.push(run);
        run = total >= threshold ? [minute, minute, minute, total] : null;
      }
      prev = minute;
    }
    if (run) raw.push(run);
    const series = cluster(mergeWindows(raw));
    series.sort((a, b) => b.peakScore - a.peakScore || a.peakMin - b.peakMin);
    return series.slice(0, 12);
  }

  async function rankWeeks(scores, startMs, timeZone) {
    const buckets = new Map();
    for (let index = 0; index < scores.length; index += 1) {
      if ((index & 8191) === 0) await breathe();
      const score = scores[index];
      const part = localParts(startMs + index * 5 * 60000, timeZone);
      const iso = isoWeek(part.y, part.m, part.d);
      const key = `${iso.year}-${iso.week}`;
      if (!buckets.has(key)) buckets.set(key, []);
      buckets.get(key).push([score, part]);
    }
    const weeks = [];
    for (const [key, points] of buckets) {
      const [year, week] = key.split("-").map(Number);
      points.sort((a, b) => b[0] - a[0] || dateKey(a[1].y, a[1].m, a[1].d).localeCompare(dateKey(b[1].y, b[1].m, b[1].d)) || a[1].h - b[1].h || a[1].mi - b[1].mi);
      const keep = Math.max(1, Math.ceil(points.length * 0.2));
      const chosen = points.slice(0, keep);
      const average = chosen.reduce((sum, item) => sum + item[0], 0) / keep;
      const whole = points.reduce((sum, item) => sum + item[0], 0) / points.length;
      const monday = isoMonday(year, week);
      const sunday = addDays(...monday, 6);
      const dates = points.map((item) => dateKey(item[1].y, item[1].m, item[1].d));
      const first = dates.reduce((min, value) => (value < min ? value : min));
      const last = dates.reduce((max, value) => (value > max ? value : max));
      const peak = points[0][1];
      weeks.push({
        score: roundDigits(average, 1),
        _avg: average,
        mean: roundDigits(whole, 1),
        peak_score: roundDigits(points[0][0], 1),
        peak_label: `${fmtDate(peak.y, peak.m, peak.d)}, ${fmtClock(peak.h, peak.mi)}`,
        label: spanDates(
          {y: monday[0], m: monday[1], d: monday[2]},
          {y: sunday[0], m: sunday[1], d: sunday[2]},
        ),
        partial: first > dateKey(...monday) || last < dateKey(...sunday),
        samples: points.length,
        top_count: keep,
        start: dateKey(...monday),
      });
    }
    weeks.sort((a, b) => b._avg - a._avg || b.peak_score - a.peak_score || (a.start < b.start ? -1 : 1));
    weeks.forEach((item, index) => {
      item.place = index + 1;
      delete item._avg;
    });
    return weeks;
  }

  async function searchPartner(natal, city, startText, endText, progress, cancelled, deep, seeker) {
    const start = parseDate(startText, "Начало поиска");
    const end = parseDate(endText, "Конец поиска");
    const startMs = localMidnightUtc(...start, city.tz);
    const endMs = localMidnightUtc(...addDays(...end, 1), city.tz);
    if (endMs <= startMs) throw new Error("Конец диапазона раньше начала.");
    if (rangeTooLong(startText, endText)) throw new Error("Диапазон длиннее 5 лет. Сузьте годы поиска.");
    const totalMinutes = Math.round((endMs - startMs) / 60000);
    const coarseN = Math.floor(totalMinutes / 5);
    if (coarseN < 1) throw new Error("Диапазон слишком короткий.");
    const scoresWith = new Array(coarseN);
    const scoresWithout = new Array(coarseN);
    let calculations = 0;
    progress(0, "Считаю карту каждые пять минут");
    let lastReport = 0;
    for (let i = 0; i < coarseN; i += 1) {
      const minute = i * 5;
      const other = longitudes(new Date(startMs + minute * 60000), city.lat, city.lon);
      const [withAsc, without] = scoreBoth(...manAndWoman(natal, other, seeker));
      scoresWith[i] = withAsc;
      scoresWithout[i] = without;
      calculations += 1;
      if (performance.now() - lastBreath >= 40 || i + 1 === coarseN) {
        if (cancelled()) throw new Error("stopped");
        if (i - lastReport >= 400 || i + 1 === coarseN) {
          lastReport = i;
          progress(0.82 * (i + 1) / coarseN, spaceStamp(startMs + minute * 60000, city.tz));
        }
        await breathe(cancelled);
      }
    }
    const spans = mergeSpans(prepareSpans(scoresWith, deep).concat(prepareSpans(scoresWithout, deep)));
    progress(0.84, "Уточняю лучшие окна по минутам");
    const fine = [];
    let fineWith = -1;
    let fineWithout = -1;
    let fineTotal = 0;
    const spanLimits = spans.map(([a, b]) => {
      const startMin = a * 5;
      const endMin = Math.min(totalMinutes - 1, b * 5 + 4);
      fineTotal += Math.max(0, endMin - startMin + 1);
      return [startMin, endMin];
    });
    let fineDone = 0;
    for (const [startMin, endMin] of spanLimits) {
      for (let minute = startMin; minute <= endMin; minute += 1) {
        const other = longitudes(new Date(startMs + minute * 60000), city.lat, city.lon);
        const [withAsc, without] = scoreBoth(...manAndWoman(natal, other, seeker));
        fine.push([minute, withAsc, without]);
        if (withAsc > fineWith) fineWith = withAsc;
        if (without > fineWithout) fineWithout = without;
        calculations += 1;
        fineDone += 1;
        if (performance.now() - lastBreath >= 40) {
          if (cancelled()) throw new Error("stopped");
          const fraction = fineTotal ? fineDone / fineTotal : 1;
          progress(0.84 + 0.14 * fraction, `Уточняю минуты · ${spaceStamp(startMs + minute * 60000, city.tz)}`);
          await breathe(cancelled);
        }
      }
    }
    if (!fine.length) throw new Error("Не удалось уточнить интервалы.");
    progress(0.98, "Собираю окна");
    await new Promise((resolve) => setTimeout(resolve, 0));

    async function packMode(scoreIndex, best, includeAsc) {
      const band = includeAsc ? 1 : 3;
      const series = (await windowsFor(fine, scoreIndex, best, band)).map((item) => {
        const peakMs = startMs + item.peakMin * 60000;
        const partner = longitudes(new Date(peakMs), city.lat, city.lon);
        const [, parts] = explain(...manAndWoman(natal, partner, seeker), includeAsc, seeker);
        const listed = item.windows.slice(0, 8).map((window) => {
          const wStart = localParts(startMs + window[0] * 60000, city.tz);
          const wEnd = localParts(startMs + window[1] * 60000, city.tz);
          const wPeak = localParts(startMs + window[2] * 60000, city.tz);
          return {
            label: windowLabel(wStart, wEnd),
            start: spaceStamp(startMs + window[0] * 60000, city.tz),
            end: spaceStamp(startMs + window[1] * 60000, city.tz),
            peak: spaceStamp(startMs + window[2] * 60000, city.tz),
            score: roundDigits(window[3], 1),
            minutes: window[1] - window[0] + 1,
          };
        });
        const first = localParts(startMs + item.windows[0][0] * 60000, city.tz);
        const last = localParts(startMs + item.windows[item.windows.length - 1][1] * 60000, city.tz);
        const peakWindow = item.windows.reduce((bestWindow, window) => (window[3] > bestWindow[3] ? window : bestWindow));
        const peakLocal = localParts(peakMs, city.tz);
        return {
          score: roundDigits(item.peakScore, 1),
          peak: spaceStamp(peakMs, city.tz),
          peak_label: `${fmtDate(peakLocal.y, peakLocal.m, peakLocal.d)}, ${fmtClock(peakLocal.h, peakLocal.mi)}`,
          span: spanDates(first, last),
          window_count: item.windows.length,
          hidden_windows: Math.max(0, item.windows.length - listed.length),
          peak_window: windowLabel(
            localParts(startMs + peakWindow[0] * 60000, city.tz),
            localParts(startMs + peakWindow[1] * 60000, city.tz),
          ),
          windows: listed,
          links: parts,
        };
      });
      return {score_max: roundDigits(best, 1), series};
    }

    const withAsc = await packMode(1, fineWith, true);
    const withoutAsc = await packMode(2, fineWithout, false);
    withAsc.weeks = await rankWeeks(scoresWith, startMs, city.tz);
    withoutAsc.weeks = await rankWeeks(scoresWithout, startMs, city.tz);
    progress(1, "Готово");
    return {
      grid: {scores_with: scoresWith, scores_without: scoresWithout, start_utc: startMs, end_utc: endMs, seeker, natal},
      result: {
        seeker,
        coarse_minutes: 5,
        fine_minutes: 1,
        calculations,
        range_start: dateKey(...start),
        range_end: dateKey(...end),
        zone: city.tz,
        deep: Boolean(deep),
        with_asc: withAsc,
        without_asc: withoutAsc,
      },
    };
  }

  function publicTests() {
    return TESTS.map((test) => ({
      key: test.key,
      title: test.title,
      planet: test.planet,
      about: test.about,
      questions: test.questions.map((question) => ({
        id: question.id,
        text: question.text,
        options: question.options.map((option) => ({id: option.id, text: option.text})),
      })),
    }));
  }

  function meta() {
    return {
      signs: SIGNS,
      cities: DATA.cities.map((city) => ({key: city.key, title: city.title})),
      links: LINKS.map((link) => ({
        key: link.key,
        title: link.title,
        woman_title: link.woman,
        weight: link.weight,
        about: link.about,
        mine_key: link.mineKey,
        her_key: link.herKey,
        in_base: link.base,
        matrix: link.matrix,
      })),
      coarse_minutes: 5,
    };
  }

  window.AstroEngine = {
    publicTests,
    bodies: BODIES.map(([key, title]) => ({key, title})),
    signs: SIGNS,
    elements: ELEMENTS.map((item) => ({key: item.key, title: item.title})),
    weightsFromAnswers,
    weightsFromSigns,
    readingFor,
    searchPortrait,
    dayHours,
    meta,
    cityByKey,
    resolveLocal,
    longitudes,
    positionsPayload,
    readingsFor,
    searchPartner,
    scoreBoth,
    manAndWoman,
    explain,
    roundDigits,
    rangeTooLong,
  };
})();
