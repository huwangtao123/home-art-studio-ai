/* Portfolio filters by student, class, or editor-approved story categories.
   Consent is enforced at build time: this page only contains granted works.
   The catalog API is not used to hide works. */
(function () {
  "use strict";
  var grid = document.querySelector("#portfolio [data-catalog]");
  var controls = document.querySelector("#portfolio [data-catalog-bar]");
  if (!grid || !controls) return;
  var tiles = Array.prototype.slice.call(grid.querySelectorAll(".work-tile[data-student]"));
  var status = controls.querySelector("[data-catalog-status]");
  var storyRow = controls.querySelector("[data-story-filters]");
  var state = { student: "", className: "", story: "" };

  function show(msgEn, msgZh) {
    if (!status) return;
    var zh = document.documentElement.getAttribute("data-lang") === "zh";
    status.textContent = zh ? (msgZh || msgEn) : msgEn;
  }

  function apply() {
    var n = 0;
    tiles.forEach(function (tile) {
      var st = tile.getAttribute("data-student") || "";
      var cl = tile.getAttribute("data-class") || "";
      var ok = true;
      if (state.student && st !== state.student) ok = false;
      if (state.className && cl !== state.className) ok = false;
      var tags = (tile.getAttribute("data-story-categories") || "").split(/\s+/);
      if (state.story && tags.indexOf(state.story) === -1) ok = false;
      tile.hidden = !ok;
      if (ok) n += 1;
    });
    controls.querySelectorAll("[data-filter]").forEach(function (btn) {
      var kind = btn.getAttribute("data-filter");
      var val = btn.getAttribute("data-value") || "";
      var on = (kind === "all" && !state.student && !state.className && !state.story) ||
        (kind === "student" && state.student === val) ||
        (kind === "class" && state.className === val) ||
        (kind === "story-all" && !state.story) ||
        (kind === "story" && state.story === val);
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (n === 0) show("No works to show for this filter.", "这个筛选下暂无作品。");
    else show("", "");
  }

  controls.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("[data-filter]");
    if (!btn || !controls.contains(btn)) return;
    var kind = btn.getAttribute("data-filter");
    var val = btn.getAttribute("data-value") || "";
    if (kind === "all") { state.student = ""; state.className = ""; state.story = ""; }
    else if (kind === "student") { state.student = val; state.className = ""; }
    else if (kind === "class") { state.className = val; state.student = ""; }
    else if (kind === "story") { state.story = val; }
    else if (kind === "story-all") { state.story = ""; }
    apply();
  });

  document.addEventListener("demo:lang", apply);
  apply();
  if (storyRow) storyRow.hidden = false;
})();
