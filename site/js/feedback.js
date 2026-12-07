/* Anonymous bilingual feedback: one tap on a reaction, optional comment (max 500),
   which section it is about, the page path and the language. No names or emails.
   The form stays hidden until GET /api/feedback/status says the API is enabled
   (a D1 binding is present). Posts JSON to /api/feedback; "hp_note" is a hidden honeypot. */
(function () {
  "use strict";
  var form = document.querySelector("[data-feedback]");
  if (!form) return;
  var box = form.closest(".fb") || form;
  box.hidden = true;
  var reaction = null, sending = false;
  var status = form.querySelector(".fb-status");
  var text = form.querySelector(".fb-text");
  var count = form.querySelector(".fb-count");
  var send = form.querySelector(".fb-send");
  var lastSay = null;
  function lang() { return document.documentElement.getAttribute("data-lang") === "zh" ? "zh" : "en"; }
  function say(en, zh, kind) {
    lastSay = { en: en, zh: zh, kind: kind };
    status.textContent = lang() === "zh" ? zh : en;
    status.className = "fb-status" + (kind ? " is-" + kind : "");
  }
  document.addEventListener("demo:lang", function () {
    if (lastSay) say(lastSay.en, lastSay.zh, lastSay.kind);
  });
  form.querySelectorAll(".fb-react").forEach(function (b) {
    b.addEventListener("click", function () {
      reaction = b.getAttribute("data-reaction");
      form.querySelectorAll(".fb-react").forEach(function (o) {
        o.classList.toggle("is-on", o === b); o.setAttribute("aria-pressed", o === b ? "true" : "false");
      });
      form.classList.add("has-reaction");
      say("Thanks! Add a comment if you like, then send.", "谢谢！想说点什么可以留言，然后发送。");
    });
  });
  if (text) text.addEventListener("input", function () { count.textContent = text.value.length + "/500"; });
  var sel = form.querySelector(".fb-select");
  var map = { ai: "ai-lab", portfolio: "portfolio", classes: "studio", contact: "studio" };
  if (sel && location.hash && map[location.hash.slice(1)]) sel.value = map[location.hash.slice(1)];
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (sending) return;
    if (!reaction) { say("Pick ❤️, 🙂 or 🤔 first.", "请先选 ❤️、🙂 或 🤔。", "warn"); return; }
    var comment = (text && text.value || "").trim();
    if (comment.length > 500) { say("Please keep it under 500 characters.", "请控制在 500 字以内。", "warn"); return; }
    var body = {
      reaction: reaction,
      section: sel ? sel.value : "other",
      comment: comment,
      page: location.pathname,
      lang: lang(),
      hp_note: (form.querySelector("[name=hp_note]") || {}).value || ""
    };
    sending = true; send.disabled = true;
    say("Sending…", "发送中…");
    fetch(form.getAttribute("data-endpoint") || "/api/feedback", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), credentials: "omit"
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; });
    }).then(function (res) {
      if (res.ok) {
        form.classList.add("is-done");
        say("Thank you! Your feedback was sent.", "谢谢！反馈已发送。", "ok");
        if (text) { text.value = ""; count.textContent = "0/500"; }
      } else if (res.status === 429 && res.j && res.j.error === "over_capacity") {
        say("The feedback box is full for today. Please try again tomorrow.", "今天的反馈已经满了，请明天再试。", "warn");
      } else if (res.status === 429) {
        say("Thanks, we got a few already from you. Please try again in a few minutes.", "已经收到你好几条了，请过几分钟再试。", "warn");
      } else if (res.status === 503) {
        say("Feedback isn't switched on for this version of the site yet.", "这个版本的网站暂时还没开通反馈。", "warn");
      } else {
        say("Sorry, that didn't go through. Please try again.", "抱歉，没有发送成功，请再试一次。", "warn");
      }
    }).catch(function () {
      say("Sorry, that didn't go through. Please try again.", "抱歉，没有发送成功，请再试一次。", "warn");
    }).then(function () { sending = false; send.disabled = false; });
  });

  var statusUrl = (form.getAttribute("data-endpoint") || "/api/feedback") + "/status";
  fetch(statusUrl, { credentials: "omit" }).then(function (r) { return r.json().catch(function () { return {}; }); }).then(function (j) {
    if (j && j.enabled) box.hidden = false;
  }).catch(function () {});
})();
