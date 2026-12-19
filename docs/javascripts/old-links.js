// The site's home page was the single-page gallery, so old links point at its sections, such as
// /gestalt/#palettes. Send a link to a section the home page does not have on to the gallery,
// which still holds them (#94 maps each one to its new page instead).
(() => {
  const home = document.querySelector('link[rel="canonical"]')?.href;
  const atHome = home && new URL(home).pathname === location.pathname;
  const section = decodeURIComponent(location.hash.slice(1));
  if (atHome && section && !document.getElementById(section)) {
    location.replace("gallery/" + location.hash);
  }
})();
