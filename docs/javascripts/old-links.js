// The site's home page was the single-page gallery, so old links point at its sections, such as
// /gestalt/#palettes; the gallery's own address, gallery/, sends its links here too. Each section
// that moved goes to its new page.
(() => {
  const moved = {
    "one-line": "explanation/principles/",
    "color-blind": "explanation/color/",
    lines: "reference/lines/",
    highlight: "reference/lines/",
    "small-multiples": "reference/lines/",
    bars: "reference/bars/",
    dots: "reference/dots/",
    scatter: "reference/scatter/",
    slope: "reference/slope/",
    histogram: "reference/histogram/",
    bullet: "reference/bullet/",
    palettes: "explanation/color/",
    kinds: "explanation/color/",
    labels: "explanation/layout-check/",
    legend: "explanation/layout-check/",
    panels: "explanation/layout-check/",
  };
  const home = document.querySelector('link[rel="canonical"]')?.href;
  const atHome = home && new URL(home).pathname === location.pathname;
  const section = decodeURIComponent(location.hash.slice(1));
  if (atHome && section in moved && !document.getElementById(section)) {
    location.replace(moved[section]);
  }
})();
