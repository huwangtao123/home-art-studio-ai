(function () {
  "use strict";

  var LANTERNS = [
    "sprites/yellow-pink.webp",
    "sprites/red-grid.webp",
    "sprites/midautumn.webp",
    "sprites/purple-diamond.webp",
    "sprites/purple-circle.webp",
    "sprites/green-ball.webp",
    "sprites/blue-drop.webp",
    "sprites/orange-moon.webp",
    "sprites/stripe-ball.webp",
    "sprites/blue-square.webp",
    "sprites/red-horizontal.webp",
    "sprites/yellow-tube.webp",
    "sprites/green-flower.webp",
    "sprites/white-flower.webp",
    "sprites/yellow-diamond.webp",
    "sprites/purple-heart.webp"
  ];
  var FISH = "sprites/green-fish.webp";
  var LUMI = "lumi.webp";
  var ROUNDS = 3;
  var TAPS = [8, 7, 6];
  var COUNTS = [8, 11, 14];
  var MIN_TAP = 48;

  function init(root, opts) {
    opts = opts || {};
    var assetBase = opts.assetBase || "";
    root = root || document;

    function tt(key, vars) {
      var s = window.DemoI18n ? window.DemoI18n.t(key) : key;
      if (vars) {
        Object.keys(vars).forEach(function (k) {
          s = s.replace(new RegExp("\\{" + k + "\\}", "g"), String(vars[k]));
        });
      }
      return s;
    }

    var board = root.querySelector(".board");
    var hintEl = root.querySelector(".hint");
    var roundEl = root.querySelector("[data-round]");
    var tapsEl = root.querySelector("[data-taps]");
    var scoreEl = root.querySelector("[data-score]");
    var overlay = root.querySelector(".overlay");
    var overlayTitle = root.querySelector("[data-overlay-title]");
    var overlayBody = root.querySelector("[data-overlay-body]");
    var overlayBtn = root.querySelector("[data-overlay-btn]");
    var soundToggle = root.querySelector("[data-sound]");

    var audioCtx = null;
    var playing = false;
    var round = 1;
    var tapsLeft = TAPS[0];
    var score = 0;
    var fishEl = null;
    var found = false;
    var lastSpot = { x: 0.5, y: 0.5 };

    function rand(a, b) { return a + Math.random() * (b - a); }
    function pick(arr) { return arr[Math.floor(Math.random() * arr.length)]; }

    function ensureAudio() {
      if (!soundToggle || !soundToggle.checked) return null;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === "suspended") audioCtx.resume();
      return audioCtx;
    }
    function tone(freq, dur, type, gain) {
      var ctx = ensureAudio();
      if (!ctx) return;
      var o = ctx.createOscillator();
      var g = ctx.createGain();
      o.type = type || "sine";
      o.frequency.value = freq;
      g.gain.value = gain || 0.08;
      g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + dur);
      o.connect(g); g.connect(ctx.destination);
      o.start(); o.stop(ctx.currentTime + dur);
    }
    function playTap() { tone(420, 0.08, "triangle", 0.05); }
    function playFound() {
      tone(523, 0.12, "sine", 0.08);
      setTimeout(function () { tone(659, 0.14, "sine", 0.08); }, 90);
      setTimeout(function () { tone(784, 0.22, "sine", 0.09); }, 180);
    }
    function playMissRound() { tone(220, 0.18, "triangle", 0.05); }

    function layoutBoard() {
      var r = board.getBoundingClientRect();
      return { w: r.width, h: r.height };
    }

    function clearBoard() {
      board.innerHTML = "";
      fishEl = null;
    }

    function placeItems(size) {
      var n = COUNTS[round - 1];
      var spots = [];
      var tries = 0;
      function ok(x, y) {
        for (var i = 0; i < spots.length; i++) {
          var dx = spots[i].x - x, dy = spots[i].y - y;
          if (dx * dx + dy * dy < 0.07) return false;
        }
        return true;
      }
      while (spots.length < n && tries < 200) {
        tries++;
        var x = rand(0.12, 0.88);
        var y = rand(0.16, 0.86);
        if (ok(x, y)) spots.push({ x: x, y: y });
      }
      while (spots.length < n) spots.push({ x: rand(0.15, 0.85), y: rand(0.2, 0.85) });

      // Pick a fish spot not too close to the last one
      var fi = 0, best = 0;
      for (var i = 0; i < spots.length; i++) {
        var dx = spots[i].x - lastSpot.x, dy = spots[i].y - lastSpot.y;
        var d = dx * dx + dy * dy;
        if (d > best) { best = d; fi = i; }
      }
      lastSpot = spots[fi];

      var used = [];
      function nextLantern() {
        var left = LANTERNS.filter(function (s) { return used.indexOf(s) === -1; });
        if (!left.length) { used = []; left = LANTERNS.slice(); }
        var s = pick(left); used.push(s); return s;
      }

      var minSide = Math.min(size.w, size.h);
      var base = Math.max(MIN_TAP, Math.round(minSide * (round === 3 ? 0.16 : 0.19)));

      spots.forEach(function (s, i) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "hang" + (i === fi ? " is-fish" : "");
        btn.style.left = (s.x * 100) + "%";
        btn.style.top = (s.y * 100) + "%";
        var px = base * rand(0.9, 1.15);
        btn.style.width = px + "px";
        var img = document.createElement("img");
        img.draggable = false;
        if (i === fi) {
          img.src = assetBase + FISH;
          img.alt = tt("gameFishAlt");
          fishEl = img;
          btn.setAttribute("aria-label", tt("gameFishAlt"));
        } else {
          img.src = assetBase + nextLantern();
          img.alt = "";
          btn.setAttribute("aria-label", "Lantern " + (i + 1));
        }
        btn.appendChild(img);
        var delay = rand(0, 1.8);
        btn.style.animationDelay = (-delay) + "s";
        btn.addEventListener("pointerdown", onTap, { passive: false });
        board.appendChild(btn);
      });
    }

    function onTap(e) {
      e.preventDefault();
      e.stopPropagation();
      if (!playing || found) return;
      var el = e.currentTarget;
      if (el.classList.contains("lifted")) return;
      el.classList.add("lifted");
      el.disabled = true;
      tapsLeft -= 1;
      tapsEl.textContent = String(tapsLeft);
      playTap();

      if (el.classList.contains("is-fish")) {
        found = true;
        playing = false;
        el.classList.add("found");
        if (fishEl) {
          // swap in Lumi for the celebration
          var celeb = document.createElement("img");
          celeb.src = assetBase + LUMI;
          celeb.alt = tt("gameLumiAlt");
          celeb.className = "lumi-pop";
          el.appendChild(celeb);
        }
        var leftover = tapsLeft;
        var gained = 10 + leftover * 2 + (ROUNDS - round + 1);
        score += gained;
        scoreEl.textContent = String(score);
        playFound();
        hintEl.textContent = tt("gameFound", { n: gained });
        setTimeout(function () { nextAfterFind(); }, 950);
        return;
      }

      if (tapsLeft <= 0) {
        playing = false;
        playMissRound();
        hintEl.textContent = tt("gameMiss");
        var fishBtn = board.querySelector(".is-fish");
        if (fishBtn) fishBtn.classList.add("found", "reveal");
        setTimeout(function () { nextAfterMiss(); }, 1200);
      }
    }

    function nextAfterFind() {
      if (round >= ROUNDS) showEnd();
      else startRound(round + 1);
    }
    function nextAfterMiss() {
      if (round >= ROUNDS) showEnd();
      else startRound(round + 1);
    }

    function showEnd() {
      overlay.hidden = false;
      overlay.classList.remove("hidden");
      overlayTitle.textContent = tt("gameEndTitle");
      overlayBody.textContent = tt("gameEndBody", { n: score });
      overlayBtn.textContent = tt("gameAgain");
      overlayBtn.focus();
    }
    function hideOverlay() {
      overlay.hidden = true;
      overlay.classList.add("hidden");
    }

    function startRound(n) {
      hideOverlay();
      round = n;
      tapsLeft = TAPS[n - 1];
      found = false;
      playing = false;
      roundEl.textContent = String(round);
      tapsEl.textContent = String(tapsLeft);
      hintEl.textContent = tt("gameHintRound", { n: round, taps: tapsLeft });
      clearBoard();
      var size = layoutBoard();
      if (size.w < 80 || size.h < 80) {
        startRound._tries = (startRound._tries || 0) + 1;
        if (startRound._tries < 90) requestAnimationFrame(function () { startRound(n); });
        return;
      }
      startRound._tries = 0;
      placeItems(size);
      playing = true;
    }

    function startGame() {
      score = 0;
      scoreEl.textContent = "0";
      startRound(1);
    }

    overlayBtn.addEventListener("click", startGame);
    if (soundToggle) soundToggle.addEventListener("change", function () {
      if (soundToggle.checked) ensureAudio();
    });
    board.addEventListener("touchmove", function (e) {
      if (e.target === board || board.contains(e.target)) e.preventDefault();
    }, { passive: false });
    window.addEventListener("resize", function () {
      if (playing && !found) startRound(round);
    });

    function setLang() {
      if (hintEl && playing && !found) hintEl.textContent = tt("gameHintRound", { n: round, taps: tapsLeft });
      if (overlay && !overlay.hidden) {
        overlayTitle.textContent = tt("gameEndTitle");
        overlayBody.textContent = tt("gameEndBody", { n: score });
        overlayBtn.textContent = tt("gameAgain");
      }
      if (fishEl) fishEl.alt = tt("gameFishAlt");
    }
    init._setLang = setLang;

    if (document.fonts && document.fonts.ready) document.fonts.ready.then(startGame);
    else startGame();
  }

  window.LumiGame = {
    init: init,
    setLang: function () { if (init._setLang) init._setLang(); }
  };

  var auto = document.querySelector("[data-lumi-game]:not([data-defer])");
  if (auto) init(auto, { assetBase: auto.getAttribute("data-asset-base") || "" });
})();
