/* Подмена /api для страницы на GitHub Pages: расчёт идёт в этом окне. */
(function () {
  const engine = window.AstroEngine;
  const partner = location.pathname.includes("/partner");
  const portraitJob = {
    running: false,
    progress: 0,
    message: "",
    result: null,
    error: null,
    stopped: false,
    weights: null,
    start: null,
    end: null,
    cancel: false,
  };
  const partnerJob = {
    running: false,
    progress: 0,
    message: "",
    result: null,
    error: null,
    natal: null,
    natalLons: null,
    stopped: false,
    grid: null,
    seeker: "man",
    cancel: false,
  };

  function json(status, payload) {
    return new Response(JSON.stringify(payload), {
      status,
      headers: {"Content-Type": "application/json; charset=utf-8"},
    });
  }

  async function bodyOf(init) {
    if (!init || init.body == null || init.body === "") return {};
    const text = typeof init.body === "string" ? init.body : await init.body.text();
    if (!text) return {};
    const payload = JSON.parse(text);
    if (!payload || typeof payload !== "object") throw new Error("Не удалось прочитать ответ.");
    return payload;
  }

  function fail(error) {
    const message = error && error.message ? error.message : "Не удалось посчитать.";
    return json(400, {error: message});
  }

  async function portraitSearch(payload) {
    if (portraitJob.running) return fail(new Error("Расчёт уже идёт. Дождитесь окончания или остановите его."));
    const weights = payload.signs ? engine.weightsFromSigns(payload.signs) : engine.weightsFromAnswers(payload.answers || {});
    portraitJob.running = true;
    portraitJob.progress = 0;
    portraitJob.message = "Собираю веса";
    portraitJob.result = null;
    portraitJob.error = null;
    portraitJob.stopped = false;
    portraitJob.weights = weights;
    portraitJob.start = payload.start;
    portraitJob.end = payload.end;
    portraitJob.cancel = false;
    engine.searchPortrait(
      weights,
      payload.start,
      payload.end,
      (fraction, message) => {
        portraitJob.progress = fraction;
        portraitJob.message = message;
      },
      () => portraitJob.cancel,
    ).then((found) => {
      portraitJob.result = found;
      portraitJob.progress = 1;
      portraitJob.message = "Готово";
    }).catch((error) => {
      if (error && error.message === "stopped") {
        portraitJob.stopped = true;
        portraitJob.result = null;
        portraitJob.message = "Расчёт остановлен";
      } else {
        portraitJob.error = (error && error.message) || "Расчёт прервался.";
      }
    }).finally(() => {
      portraitJob.running = false;
    });
    return json(200, {started: true});
  }

  function partnerStatus() {
    return {
      running: partnerJob.running,
      progress: partnerJob.progress,
      message: partnerJob.message,
      result: partnerJob.result,
      error: partnerJob.error,
      natal: partnerJob.natal,
      readings: partnerJob.natalLons ? engine.readingsFor(partnerJob.natalLons, partnerJob.seeker) : null,
      stopped: partnerJob.stopped,
    };
  }

  async function startPartner(payload) {
    const city = engine.cityByKey(payload.city);
    const start = payload.start;
    const end = payload.end;
    if (end < start) return fail(new Error("Конец поиска раньше начала."));
    const span = Math.round((Date.parse(end) - Date.parse(start)) / 86400000);
    if (span > 120 * 366) return fail(new Error("Диапазон длиннее 120 лет. Сузьте годы поиска."));
    const seeker = payload.seeker || "man";
    if (seeker !== "man" && seeker !== "woman") return fail(new Error("Укажите, кто ищет партнёра: мужчина или женщина."));
    let moment;
    try {
      moment = engine.resolveLocal(
        payload.date.split("-").map(Number),
        payload.time.trim().split(":").map(Number),
        city.tz,
        payload.fold === undefined || payload.fold === "" ? null : Number(payload.fold),
      );
    } catch (error) {
      if (error.choice) {
        return json(200, {need_choice: true, options: error.choice});
      }
      return fail(error);
    }
    if (partnerJob.running) return fail(new Error("Расчёт уже идёт. Дождитесь окончания."));
    const natalLons = engine.longitudes(new Date(moment.ms), city.lat, city.lon);
    const natal = {
      city: city.title,
      local: moment.local,
      utc: moment.utc,
      offset: moment.offset,
      bodies: engine.positionsPayload(natalLons),
    };
    if (payload.fold !== undefined && payload.fold !== "" && payload.fold !== null) {
      natal.note = `Этот час наступил дважды из-за перевода часов. Взят проход со смещением ${moment.offset}.`;
    }
    partnerJob.running = true;
    partnerJob.progress = 0;
    partnerJob.message = "Считаю вашу карту";
    partnerJob.result = null;
    partnerJob.error = null;
    partnerJob.natal = natal;
    partnerJob.natalLons = natalLons;
    partnerJob.stopped = false;
    partnerJob.grid = null;
    partnerJob.seeker = seeker;
    partnerJob.cancel = false;
    engine.searchPartner(
      natalLons,
      city,
      start,
      end,
      (fraction, message) => {
        partnerJob.progress = fraction;
        partnerJob.message = message;
      },
      () => partnerJob.cancel,
      payload.deep !== false,
      seeker,
    ).then((found) => {
      found.result.natal = natal;
      partnerJob.result = found.result;
      partnerJob.grid = found.grid;
      partnerJob.progress = 1;
      partnerJob.message = "Готово";
    }).catch((error) => {
      if (error && error.message === "stopped") {
        partnerJob.stopped = true;
        partnerJob.result = null;
        partnerJob.message = "Расчёт остановлен";
      } else {
        partnerJob.error = (error && error.message) || "Расчёт прервался.";
      }
    }).finally(() => {
      partnerJob.running = false;
    });
    return json(200, {started: true});
  }

  async function rankPartner(payload) {
    if (partnerJob.running) return fail(new Error("Поиск ещё идёт. Место можно смотреть после него."));
    if (!partnerJob.grid) return fail(new Error("Сначала найдите интервалы по диапазону."));
    const city = engine.cityByKey(payload.city);
    let moment;
    try {
      moment = engine.resolveLocal(
        payload.date.split("-").map(Number),
        payload.time.trim().split(":").map(Number),
        city.tz,
        payload.fold === undefined || payload.fold === "" ? null : Number(payload.fold),
      );
    } catch (error) {
      if (error.choice) return json(200, {need_choice: true, options: error.choice});
      return fail(error);
    }
    const grid = partnerJob.grid;
    const their = engine.longitudes(new Date(moment.ms), city.lat, city.lon);
    const includeAsc = Boolean(payload.asc);
    const pair = engine.manAndWoman(grid.natal, their, grid.seeker);
    const scored = engine.scoreBoth(pair[0], pair[1]);
    const value = includeAsc ? scored[0] : scored[1];
    const shown = engine.roundDigits(value, 1);
    const scores = includeAsc ? grid.scores_with : grid.scores_without;
    let better = 0;
    let tied = 0;
    for (const score of scores) {
      const rounded = engine.roundDigits(score, 1);
      if (rounded > shown) better += 1;
      else if (rounded === shown) tied += 1;
    }
    const [, parts] = engine.explain(pair[0], pair[1], includeAsc, grid.seeker);
    return json(200, {
      score: shown,
      place: better + 1,
      better,
      total: scores.length,
      tied,
      inside: grid.start_utc <= moment.ms && moment.ms < grid.end_utc,
      asc: includeAsc,
      city: city.title,
      local: moment.local,
      offset: moment.offset,
      utc: moment.utc,
      bodies: engine.positionsPayload(their),
      seeker: grid.seeker,
      links: parts.map((part) => ({
        title: part.title,
        mine_sign: part.mine_sign,
        mine_degree: part.mine_degree,
        her_sign: part.her_sign,
        her_degree: part.her_degree,
        score: part.score,
      })),
    });
  }

  async function route(path, init) {
    const method = ((init && init.method) || "GET").toUpperCase();
    try {
      if (!partner && method === "GET" && path === "/api/tests") {
        return json(200, {
          tests: engine.publicTests(),
          signs: engine.signs,
          elements: engine.elements,
          bodies: engine.bodies,
        });
      }
      if (!partner && method === "GET" && path === "/api/status") {
        return json(200, {
          running: portraitJob.running,
          progress: portraitJob.progress,
          message: portraitJob.message,
          result: portraitJob.result,
          error: portraitJob.error,
          stopped: portraitJob.stopped,
        });
      }
      if (!partner && method === "POST" && path === "/api/search") return portraitSearch(await bodyOf(init));
      if (!partner && method === "POST" && path === "/api/reading") {
        const payload = await bodyOf(init);
        return json(200, engine.readingFor(payload.key, payload.answers || {}));
      }
      if (!partner && method === "POST" && path === "/api/day") {
        if (portraitJob.running) return fail(new Error("Расчёт ещё идёт."));
        if (!portraitJob.weights || !portraitJob.start) return fail(new Error("Сначала запустите поиск."));
        const payload = await bodyOf(init);
        return json(200, engine.dayHours(portraitJob.weights, payload.date, portraitJob.start, portraitJob.end));
      }
      if (!partner && method === "POST" && path === "/api/stop") {
        if (portraitJob.running) {
          portraitJob.cancel = true;
          portraitJob.message = "Останавливаю";
        }
        return json(200, {stopping: portraitJob.running});
      }
      if (partner && method === "GET" && path === "/api/meta") return json(200, engine.meta());
      if (partner && method === "GET" && path === "/api/status") return json(200, partnerStatus());
      if (partner && method === "POST" && path === "/api/stop") {
        if (partnerJob.running) {
          partnerJob.cancel = true;
          partnerJob.message = "Останавливаю";
        }
        return json(200, {stopping: partnerJob.running});
      }
      if (partner && method === "POST" && path === "/api/search") return startPartner(await bodyOf(init));
      if (partner && method === "POST" && path === "/api/rank") return rankPartner(await bodyOf(init));
      return json(404, {error: "Нет такой страницы."});
    } catch (error) {
      if (error instanceof SyntaxError) return json(400, {error: "Не удалось прочитать ответ."});
      return fail(error);
    }
  }

  const nativeFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    const raw = typeof input === "string" ? input : input.url;
    const path = new URL(raw, location.href).pathname;
    const mark = path.indexOf("/api/");
    if (mark === -1) return nativeFetch(input, init);
    return route(path.slice(mark), init);
  };
})();
