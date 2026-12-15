/* condor HTML report: light/dark/auto theme toggle.
 *
 * The choice is stored in localStorage and shared with a Zensical/Material
 * documentation site: the docs keep their palette under "<site path>.__palette",
 * and the site path is derived from the report's back link (--html-back-url).
 * Docs palette order must be: automatic, light, dark.
 */
(function () {
  "use strict";

  var KEY = "condor.theme";
  var MODES = ["auto", "light", "dark"];
  var DOCS = {
    auto: { index: 0, media: "(prefers-color-scheme)" },
    light: { index: 1, media: "(prefers-color-scheme: light)", scheme: "default" },
    dark: { index: 2, media: "(prefers-color-scheme: dark)", scheme: "slate" }
  };

  function storage() {
    try { return window.localStorage; } catch (e) { return null; }
  }

  function docsKeys(store) {
    var keys = [];
    var back = document.querySelector("a.back");
    if (back && back.href) {
      keys.push(new URL(".", back.href).pathname + ".__palette");
    }
    for (var i = 0; i < store.length; i++) {
      var k = store.key(i);
      if (/\.__palette$/.test(k) && keys.indexOf(k) < 0) keys.push(k);
    }
    return keys;
  }

  function modeFromDocs(palette) {
    var color = palette && palette.color;
    if (!color) return null;
    if (color.media === DOCS.auto.media) return "auto";
    return color.scheme === "slate" ? "dark" : "light";
  }

  function read() {
    var store = storage();
    if (!store) return "auto";
    var keys = docsKeys(store);
    for (var i = 0; i < keys.length; i++) {
      try {
        var mode = modeFromDocs(JSON.parse(store.getItem(keys[i])));
        if (mode) return mode;
      } catch (e) { /* ignore malformed entries */ }
    }
    return MODES.indexOf(store.getItem(KEY)) >= 0 ? store.getItem(KEY) : "auto";
  }

  function save(mode) {
    var store = storage();
    if (!store) return;
    store.setItem(KEY, mode);
    var dark = mode === "dark" ||
      (mode === "auto" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    docsKeys(store).forEach(function (key) {
      var palette;
      try { palette = JSON.parse(store.getItem(key)) || {}; } catch (e) { palette = {}; }
      palette.index = DOCS[mode].index;
      palette.color = palette.color || {};
      palette.color.media = DOCS[mode].media;
      palette.color.scheme = dark ? "slate" : "default";
      store.setItem(key, JSON.stringify(palette));
    });
  }

  function apply(mode) {
    var root = document.documentElement;
    if (mode === "auto") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", mode);
    var button = document.querySelector("[data-theme-toggle]");
    if (button) {
      button.setAttribute("data-mode", mode);
      button.title = "Theme: " + mode + " (click to change)";
    }
  }

  // Applied before first paint; the button is wired once the DOM exists.
  apply(read());

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector("[data-theme-toggle]");
    if (!button) return;
    button.hidden = false;
    apply(read());
    button.addEventListener("click", function () {
      var next = MODES[(MODES.indexOf(read()) + 1) % MODES.length];
      save(next);
      apply(next);
    });
  });
})();
