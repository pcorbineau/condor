/* condor HTML report: "Expand all / Collapse all" for decision cards. */
(function () {
  "use strict";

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
