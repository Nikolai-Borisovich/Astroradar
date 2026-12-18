# Сторонние компоненты

## astronomy-engine

Файл `astronomy.browser.min.js` — Astronomy library for JavaScript, автор Don Cross.

Лицензия: MIT. https://github.com/cosinekitty/astronomy

Текст лицензии сохранён в начале самого файла.

## Swiss Ephemeris и pyswisseph

Локальный сервер (`portrait.py`, `match.py`) считает долготы через `pyswisseph`, оболочку Swiss Ephemeris.

Swiss Ephemeris: Dieter Koch, Alois Treindl, Astrodienst AG.
https://www.astro.com/swisseph/swephinfo_e.htm

Лицензия двойная, выбрать нужно одну:

- GNU Affero General Public License;
- коммерческая Swiss Ephemeris Professional License.

`pyswisseph` 2.10.3.2 указан как AGPL-3.0.

Страница на GitHub Pages Swiss Ephemeris не использует: там долготы считает astronomy-engine. Локальный Python-сервер использует. Пока Swiss Ephemeris входит в проект, выпускать весь репозиторий под MIT нельзя: AGPL требует, чтобы проект целиком был под AGPL или совместимой лицензией.
