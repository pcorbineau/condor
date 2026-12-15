/* condor HTML report: "Expand all / Collapse all" for decision cards, and
   Escape to close an expanded test case window (✕ works without JS). */
(function () {
  "use strict";

  // Expanding a test case window shows the whole test file (embedded once
  // per page), tints the test case, highlights the calls and scrolls to them.
  function fillWithFile(full) {
    if (full.dataset.loaded) return;
    var source = document.querySelector('template.tc-file[data-file="' + full.dataset.file + '"]');
    if (!source) return;
    var range = (full.dataset.case || "").split("-").map(Number);
    var hits = (full.dataset.hits || "").split(",").filter(Boolean).map(Number);
    full.replaceChildren(source.content.cloneNode(true));
    Array.prototype.forEach.call(full.children, function (line, i) {
      var ln = i + 1;
      if (hits.indexOf(ln) >= 0) line.classList.add("hit");
      else if (ln >= range[0] && ln <= range[1]) line.classList.add("case");
    });
    full.dataset.loaded = "1";
  }

  document.addEventListener("change", function (event) {
    var box = event.target;
    if (!box.matches || !box.matches(".tc-expand input") || !box.checked) return;
    var full = box.closest(".tc-pop").querySelector(".tc-full");
    fillWithFile(full);
    var target = full.querySelector(".hit") || full.querySelector(".case");
    if (target) target.scrollIntoView({ block: "center" });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".tc-expand input:checked").forEach(function (box) {
      box.checked = false;
    });
  });

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.querySelector("[data-expand-all]");
    var cards = document.querySelectorAll("details.decision");
    if (!button || !cards.length) return;

    function allOpen() {
      return Array.prototype.every.call(cards, function (d) { return d.open; });
    }
    function label() {
      button.textContent = allOpen() ? "Collapse all" : "Expand all";
    }

    button.hidden = false;
    label();
    button.addEventListener("click", function () {
      var open = !allOpen();
      cards.forEach(function (d) { d.open = open; });
      label();
    });
    cards.forEach(function (d) { d.addEventListener("toggle", label); });
  });
})();
