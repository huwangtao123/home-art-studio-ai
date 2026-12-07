/* AI remix lab on the home page: pick a painting, pick a style, drag to compare,
   then share/save that remix (each has its own /remix/<name>/ page and OG card).
   Pre-generated remixes only: nothing is uploaded. Images and the clip load only
   when the block gets near the viewport, so the first load on a phone stays small. */
(function () {
  "use strict";
  var root = document.querySelector("[data-ailab]");
  if (!root) return;
  var data;
  try { data = JSON.parse(root.querySelector(".lab-data").textContent); } catch (e) { return; }
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var cmp = root.querySelector(".lab-compare");
  var aiImg = cmp.querySelector(".compare-ai");
  var origImg = cmp.querySelector(".compare-orig");
  var range = cmp.querySelector(".compare-range");
  var stylesBox = root.querySelector(".lab-styles");
  var now = root.querySelector(".lab-now");
  var share = root.querySelector(".lab-share .share");
  var save = share && share.querySelector("[data-save]");
  var state = { w: 0, s: 0 }, loaded = false;

  function lang() { return document.documentElement.getAttribute("data-lang") === "zh" ? "zh" : "en"; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function load(img, src, srcset) {
    if (!loaded) { img.setAttribute("data-src", src); if (srcset) img.setAttribute("data-srcset", srcset); return; }
    if (srcset) img.srcset = srcset; else img.removeAttribute("srcset");
    img.src = src;
  }

  function setPct(p) {
    p = Math.max(0, Math.min(100, p));
    range.value = p;
    range.dispatchEvent(new Event("input"));
  }

  function renderStyles() {
    var w = data.works[state.w];
    stylesBox.innerHTML = w.remixes.map(function (r, j) {
      var on = j === state.s;
      return '<button type="button" class="lab-style' + (on ? " is-on" : "") + '" data-idx="' + j + '" aria-pressed="' + on + '">' +
        '<span data-en="' + esc(r.en) + '" data-zh="' + esc(r.zh) + '">' + esc(lang() === "zh" ? r.zh : r.en) + "</span></button>";
    }).join("");
  }

  function show() {
    var w = data.works[state.w], r = w.remixes[state.s], L = lang();
    cmp.style.setProperty("--ar", r.w + "/" + r.h);
    aiImg.width = r.w; aiImg.height = r.h;
    origImg.width = w.w; origImg.height = w.h;
    load(aiImg, "assets/ai/" + r.name + "-640.jpg", "assets/ai/" + r.name + "-640.jpg 640w, assets/ai/" + r.name + ".jpg " + r.w + "w"); // check-links:ignore (built from content/ai-lab.json; checked there)
    load(origImg, "assets/ai/orig-" + w.slug + "-640.jpg", "assets/ai/orig-" + w.slug + "-640.jpg 640w, assets/ai/orig-" + w.slug + "-1024.jpg 1024w"); // check-links:ignore (built from content/ai-lab.json; checked there)
    aiImg.alt = L === "zh" ? r.altZh : r.altEn;
    origImg.alt = L === "zh" ? w.altZh : w.altEn;
    now.setAttribute("data-en", r.en); now.setAttribute("data-zh", r.zh);
    now.textContent = L === "zh" ? r.zh : r.en;
    if (share) {
      share.setAttribute("data-share-path", "/remix/" + r.name + "/");
      share.setAttribute("data-share-title", r.en + " · AI remix of a student painting · It is a studio");
      share.setAttribute("data-share-title-zh", r.zh + " · 学生作品的 AI 再创作 · 一个工作室");
      share.setAttribute("data-share-img", "assets/ai/" + r.name + ".jpg"); // check-links:ignore (built from content/ai-lab.json; checked there)
      share.setAttribute("data-share-file", r.name + "-ai-remix.jpg"); // check-links:ignore (built from content/ai-lab.json; checked there)
    }
    if (save) { save.href = "assets/ai/" + r.name + ".jpg"; save.setAttribute("download", r.name + "-ai-remix.jpg"); } // check-links:ignore (built from content/ai-lab.json; checked there)
    root.querySelectorAll(".lab-pick").forEach(function (b, i) {
      b.classList.toggle("is-on", i === state.w); b.setAttribute("aria-pressed", i === state.w ? "true" : "false");
    });
    root.querySelectorAll(".lab-style").forEach(function (b, j) {
      b.classList.toggle("is-on", j === state.s); b.setAttribute("aria-pressed", j === state.s ? "true" : "false");
    });
    if (loaded) { // warm the next style so tapping feels instant
      var nx = w.remixes[(state.s + 1) % w.remixes.length];
      var pre = new Image(); pre.src = "assets/ai/" + nx.name + "-640.jpg"; // check-links:ignore (built from content/ai-lab.json; checked there)
    }
    setPct(range.value);
  }

  root.addEventListener("click", function (e) {
    var p = e.target.closest(".lab-pick"), s = e.target.closest(".lab-style");
    if (p) {
      var i = +p.getAttribute("data-work");
      if (i !== state.w) { state.w = i; state.s = 0; renderStyles(); show(); setPct(50); }
    } else if (s) {
      state.s = +s.getAttribute("data-idx"); show();
    }
  });

  function sweep() { // a one-time hint that the slider moves
    if (reduce) return;
    var t0 = null, dur = 1600;
    function step(t) {
      if (t0 === null) t0 = t;
      var k = Math.min(1, (t - t0) / dur);
      setPct(50 + 30 * Math.sin(k * Math.PI * 2));
      if (k < 1) requestAnimationFrame(step); else setPct(50);
    }
    requestAnimationFrame(step);
  }

  function wake() {
    if (loaded) return;
    loaded = true;
    root.querySelectorAll("img[data-src]").forEach(function (img) {
      if (img.getAttribute("data-srcset")) img.srcset = img.getAttribute("data-srcset");
      img.src = img.getAttribute("data-src");
      img.removeAttribute("data-src"); img.removeAttribute("data-srcset");
    });
    var v = root.querySelector(".lab-video");
    if (v) {
      v.poster = v.getAttribute("data-lab-poster");
      var src = v.querySelector("source[data-src]");
      if (src) { src.src = src.getAttribute("data-src"); src.removeAttribute("data-src"); v.load(); }
      if (!reduce && "IntersectionObserver" in window) {
        new IntersectionObserver(function (es) {
          es.forEach(function (en) {
            if (en.isIntersecting) { var pr = v.play(); if (pr && pr.catch) pr.catch(function () {}); } else v.pause();
          });
        }, { threshold: 0.6 }).observe(v);
      }
    }
    show();
    var once = new IntersectionObserver(function (es) {
      if (es[0].isIntersecting) { once.disconnect(); aiImg.complete ? sweep() : aiImg.addEventListener("load", sweep, { once: true }); }
    }, { threshold: 0.6 });
    once.observe(cmp);
  }

  document.addEventListener("demo:lang", function () { show(); });
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) {
      if (es[0].isIntersecting) { io.disconnect(); wake(); }
    }, { rootMargin: "0px 0px 250px 0px" });
    io.observe(root);
  } else { wake(); }
})();
