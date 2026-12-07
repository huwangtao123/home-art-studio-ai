/* Per-work sharing: Web Share on phones (URL, plus the image file where the
   browser supports it), copy-link fallback elsewhere, and a plain download link
   for "Save image". Also wires the language toggle on work pages. */
(function () {
  "use strict";
  var coarse = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  function lang() { return document.documentElement.getAttribute("data-lang") === "zh" ? "zh" : "en"; }
  function say(box, en, zh, ms) {
    var t = box.querySelector(".share-toast");
    if (!t) return;
    t.textContent = lang() === "zh" ? zh : en;
    t.classList.add("is-on");
    clearTimeout(t._h);
    t._h = setTimeout(function () { t.classList.remove("is-on"); }, ms || 2200);
  }
  // The share/copy URL is built at runtime from the current origin, so a preview shares its own URL
  // and production shares production. (The absolute og:image/og:url tags still come from SITE_URL.)
  function urlOf(box) {
    var path = box.getAttribute("data-share-path");
    if (!path) return box.getAttribute("data-share-url") || location.href;
    try { return new URL(path, location.origin !== "null" ? location.origin : location.href).href; } catch (e) { return location.href; }
  }
  function copy(box) {
    var url = urlOf(box);
    function ok() { say(box, "Link copied", "链接已复制"); }
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = url; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      var done = false;
      try { done = document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(ta);
      if (done) ok(); else say(box, "Copy this link: " + url, "复制这个链接：" + url, 6000);
    }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(url).then(ok, fallback);
    else fallback();
  }
  function share(box) {
    var url = urlOf(box);
    var title = box.getAttribute(lang() === "zh" ? "data-share-title-zh" : "data-share-title") || document.title;
    var text = box.getAttribute(lang() === "zh" ? "data-share-text-zh" : "data-share-text") ||
      (lang() === "zh" ? "一个工作室（Bothell）的学生作品" : "Student work from It is a studio, Bothell");
    if (!(coarse && navigator.share)) { copy(box); return; }
    var base = { title: title, text: text + " " + url, url: url };
    var img = box.getAttribute("data-share-img");
    var done = function () {};
    var fail = function (e) { if (!e || e.name !== "AbortError") copy(box); };
    if (img && window.File && navigator.canShare) {
      fetch(img).then(function (r) { return r.blob(); }).then(function (b) {
        var f = new File([b], box.getAttribute("data-share-file") || "artwork.jpg", { type: b.type || "image/jpeg" }); // check-links:ignore (download name, not a URL)
        var withFile = { title: title, text: text + " " + url, files: [f] };
        if (navigator.canShare(withFile)) return navigator.share(withFile);
        return navigator.share(base);
      }).then(done, fail);
    } else {
      navigator.share(base).then(done, fail);
    }
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-share],[data-copy]");
    if (!b) return;
    var box = b.closest(".share");
    if (!box) return;
    e.preventDefault();
    if (b.hasAttribute("data-share")) share(box); else copy(box);
  });

  // work pages: language toggle (the homepage wires it in site.js)
  if (document.body.getAttribute("data-page") === "work" && window.DemoI18n) {
    window.DemoI18n.apply();
    var btn = document.getElementById("lang-toggle");
    if (btn) btn.addEventListener("click", function () { window.DemoI18n.toggle(); });
  }
})();
