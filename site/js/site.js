(function () {
  "use strict";

  if (/MicroMessenger/i.test(navigator.userAgent || "")) {
    document.documentElement.classList.add("is-wechat");
  }
  // The hero is a static framed painting. If a leftover WebGL canvas is present,
  // keep the poster visible when WebGL is missing or the visitor asks for less motion.
  if (document.querySelector(".hero-canvas")) {
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var glOk = false;
    try {
      var c = document.createElement("canvas");
      glOk = !!(c.getContext("webgl") || c.getContext("experimental-webgl"));
    } catch (e) { glOk = false; }
    if (reduce || !glOk) document.documentElement.classList.add("no-webgl");
  }

  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Chapter flag + nav underline + entrance */
  var flag = document.getElementById("chapter-flag");
  var links = Array.prototype.slice.call(document.querySelectorAll(".mast nav a"));
  var sections = Array.prototype.slice.call(document.querySelectorAll("[data-chapter-key]"));
  var currentChapterKey = "chapterWeek1";

  function setChapter(key, id) {
    currentChapterKey = key || currentChapterKey;
    if (flag && window.DemoI18n) flag.textContent = window.DemoI18n.t(currentChapterKey);
    links.forEach(function (a) {
      var href = a.getAttribute("href");
      a.classList.toggle("is-here", href === "#" + id);
    });
  }

  if ("IntersectionObserver" in window) {
    var chapObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        var key = e.target.getAttribute("data-chapter-key");
        setChapter(key, e.target.id || (e.target.classList.contains("hero") ? "top" : ""));
      });
    }, { rootMargin: "-40% 0px -45% 0px", threshold: 0.01 });
    sections.forEach(function (s) { chapObs.observe(s); });

    var inObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) e.target.classList.add("is-in");
      });
    }, { rootMargin: "0px 0px -10% 0px", threshold: 0.08 });
    document.querySelectorAll(".chapter").forEach(function (s) {
      if (reduce) s.classList.add("is-in");
      else inObs.observe(s);
    });
  } else {
    document.querySelectorAll(".chapter").forEach(function (s) { s.classList.add("is-in"); });
  }

  /* Before / after sliders, wired to style tabs in the same section */
  function sizeCompare(root) {
    var img = root.querySelector(".compare-orig");
    if (img) {
      img.style.width = root.clientWidth + "px";
      img.style.height = root.clientHeight + "px";
      img.style.maxWidth = "none";
    }
  }

  function setCompare(root, pct) {
    var wrap = root.querySelector(".compare-orig-wrap");
    var handle = root.querySelector(".compare-handle");
    if (!wrap) return;
    var p = Math.max(0, Math.min(100, pct));
    wrap.style.width = p + "%";
    if (handle) handle.style.left = p + "%";
    sizeCompare(root);
  }

  document.querySelectorAll("[data-compare]").forEach(function (root) {
    var range = root.querySelector(".compare-range");
    if (!range) return;
    setCompare(root, range.value);
    range.addEventListener("input", function () { setCompare(root, range.value); });
    window.addEventListener("resize", function () { setCompare(root, range.value); });
  });

  document.querySelectorAll(".style-bar").forEach(function (bar) {
    var section = bar.closest(".chapter") || bar.parentElement;
    var img = section.querySelector(".compare-ai");
    var cap = section.querySelector(".style-name");
    bar.querySelectorAll("button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        bar.querySelectorAll("button").forEach(function (b) {
          b.classList.toggle("is-on", b === btn);
          b.setAttribute("aria-selected", b === btn ? "true" : "false");
        });
        var I = window.DemoI18n;
        var lang = I ? I.lang : "en";
        var label = btn.getAttribute(lang === "zh" ? "data-label-zh" : "data-label-en") || btn.textContent;
        if (img) {
          img.src = btn.getAttribute("data-style");
          img.alt = "AI " + label + ". " + (I ? I.AI : "AI remix of a student painting");
        }
        if (cap) cap.textContent = (I ? I.t("styleShowing") : "Showing: ") + label + ". " + (I ? I.AI : "AI remix of a student painting / 学生作品的 AI 再创作");
      });
    });
  });

  
  /* Video posters load only when the clip gets near the viewport */
  document.querySelectorAll("video[data-poster]").forEach(function (v) {
    function setPoster() { v.poster = v.getAttribute("data-poster"); }
    if (!("IntersectionObserver" in window)) { setPoster(); return; }
    var po = new IntersectionObserver(function (es) {
      if (es[0].isIntersecting) { setPoster(); po.disconnect(); }
    }, { rootMargin: "800px 0px" });
    po.observe(v);
  });

  /* Quiet clip: play muted when it enters view, unless reduced motion */
  document.querySelectorAll("video[data-autovideo]").forEach(function (v) {
    v.muted = true;
    if (reduce || !("IntersectionObserver" in window)) return;
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          var p = v.play();
          if (p && p.catch) p.catch(function () {});
        } else {
          v.pause();
        }
      });
    }, { threshold: 0.55 });
    obs.observe(v);
  });

  /* Mount the mini-game once the board has a real size */
  var gameRoot = document.querySelector("#play [data-lumi-game]");
  var gameStarted = false;
  function startInlineGame() {
    if (gameStarted || !window.LumiGame || !gameRoot) return;
    gameStarted = true;
    window.LumiGame.init(gameRoot, { assetBase: gameRoot.getAttribute("data-asset-base") || "media/game/" });
  }
  if (gameRoot && "IntersectionObserver" in window) {
    var gObs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { startInlineGame(); gObs.disconnect(); }
      });
    }, { threshold: 0.15 });
    gObs.observe(gameRoot);
  } else {
    startInlineGame();
  }

  if (window.DemoI18n) {
    window.DemoI18n.apply();
    var langBtn = document.getElementById("lang-toggle");
    if (langBtn) langBtn.addEventListener("click", function () {
      window.DemoI18n.toggle();
      if (flag) flag.textContent = window.DemoI18n.t(currentChapterKey);
    });
  }
})();
