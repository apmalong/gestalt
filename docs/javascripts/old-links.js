// The site's home page was the single-page gallery, so old links point at its sections, such as
// /gestalt/#bars. A link to a Form's section goes to its reference page; a link to any other
// section the home page does not have goes on to the gallery, which still holds it (#94 maps
// those to their new pages too).
(() => {
  const forms = {
    lines: "lines",
    highlight: "lines",
    "small-multiples": "lines",
    bars: "bars",
    dots: "dots",
    scatter: "scatter",
    slope: "slope",
    histogram: "histogram",
    bullet: "bullet",
  };
  const home = document.querySelector('link[rel="canonical"]')?.href;
  const atHome = home && new URL(home).pathname === location.pathname;
  const section = decodeURIComponent(location.hash.slice(1));
  if (!atHome || !section || document.getElementById(section)) return;
  if (section in forms) location.replace(`reference/${forms[section]}/`);
  else location.replace("gallery/" + location.hash);
})();
