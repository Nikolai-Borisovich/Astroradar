(function () {
  if (window.self !== window.top) {
    document.documentElement.classList.add("framed");
  }

  const button = document.querySelector("#sky-pause");
  if (!button) return;

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

  function apply(paused) {
    document.documentElement.classList.toggle("sky-paused", paused);
    button.setAttribute("aria-pressed", paused ? "true" : "false");
    button.textContent = paused ? "Вернуть мерцание неба" : "Остановить мерцание неба";
  }

  if (reduce.matches) apply(true);

  button.addEventListener("click", function () {
    apply(!document.documentElement.classList.contains("sky-paused"));
  });
})();
