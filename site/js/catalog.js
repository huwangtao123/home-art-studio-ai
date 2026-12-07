/* Portfolio filters: hide tiles that the consent-filtered catalog API does not
   return, and let visitors browse by placeholder student code or class. */
(function () {
  "use strict";
  var root = document.querySelector("[data-catalog]");
  if (!root) return;
  var tiles = Array.prototype.slice.call(root.querySelectorAll(".work-tile[data-student]"));
  var status = root.querySelector("[data-catalog-status]");
  var state = { student: "", className: "", allowed: null };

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
      var slug = tile.getAttribute("data-slug") || "";
      var ok = true;
      if (state.allowed && state.allowed.indexOf(slug) === -1) ok = false;
      if (state.student && st !== state.student) ok = false;
      if (state.className && cl !== state.className) ok = false;
      tile.hidden = !ok;
      if (ok) n += 1;
    });
    root.querySelectorAll("[data-filter]").forEach(function (btn) {
      var kind = btn.getAttribute("data-filter");
      var val = btn.getAttribute("data-value") || "";
      var on = (kind === "all" && !state.student && !state.className) ||
        (kind === "student" && state.student === val) ||
        (kind === "class" && state.className === val);
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (state.allowed && n === 0) show("No works to show for this filter.", "这个筛选下暂无作品。");
    else show("", "");
  }

  root.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("[data-filter]");
    if (!btn || !root.contains(btn)) return;
    var kind = btn.getAttribute("data-filter");
    var val = btn.getAttribute("data-value") || "";
    if (kind === "all") { state.student = ""; state.className = ""; }
    else if (kind === "student") { state.student = val; state.className = ""; }
    else if (kind === "class") { state.className = val; state.student = ""; }
    apply();
  });

  fetch("/api/catalog/works", { headers: { "accept": "application/json" } })
    .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
    .then(function (data) {
      state.allowed = (data.works || []).map(function (w) { return w.slug; });
      apply();
    })
    .catch(function () {
      // Static page already lists only consented works from the build export.
      apply();
    });
})();
