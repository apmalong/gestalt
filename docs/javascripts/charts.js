// Draws each gestalt chart on the background the site shows, and redraws it when the reader
// toggles the site between light and dark. Each chart carries its spec for both backgrounds
// (scripts/docs_hooks.py).
(() => {
  const views = new Map();

  function background() {
    return document.body.getAttribute("data-md-color-scheme") === "slate" ? "dark" : "light";
  }

  function draw() {
    const shown = background();
    for (const chart of document.querySelectorAll(".gestalt-chart")) {
      const el = chart.querySelector(".vis");
      if (el.dataset.drawn === shown) continue;
      el.dataset.drawn = shown;
      // A chart drawn on one background only keeps it, whichever the site shows.
      const script =
        chart.querySelector(`script[data-background="${shown}"]`) || chart.querySelector("script");
      const spec = JSON.parse(script.textContent);
      views.get(el)?.finalize();
      views.delete(el);
      vegaEmbed(el, spec, { actions: false, renderer: "svg", tooltip: { theme: shown } })
        .then((result) => {
          // A toggle while this chart drew asked for the other one: drop this one, keep that.
          if (el.dataset.drawn === shown) views.set(el, result);
          else result.finalize();
        })
        .catch((err) => {
          el.textContent = "Chart failed to render: " + err.message;
        });
    }
  }

  new MutationObserver(draw).observe(document.body, {
    attributes: true,
    attributeFilter: ["data-md-color-scheme"],
  });
  draw();
})();
