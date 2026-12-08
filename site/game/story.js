(function () {
  "use strict";
  var id = function (name) { return document.getElementById(name); };
  var stage = id("story-stage"), caption = id("story-caption"), options = id("story-options");
  var actions = id("story-actions"), prompt = id("story-prompt"), progress = id("story-progress");
  var langBtn = id("story-lang"), root = document.documentElement;
  if (!stage) return;
  var lang = root.getAttribute("data-lang") === "zh" ? "zh" : "en";
  var picks = [null, null, null], step = 0, frame = 0, timer = null, playing = false;
  var finished = false, seen = {}, reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");
  var keys = [["🟠","Calico","三花猫"],["🌑","Midnight cat","午夜猫"],["☁️","Cloud cat","云朵猫"]];
  var worlds = [["🌙","Moon garden","月亮花园"],["🌊","Paper ocean","纸片大海"],["🏙️","Rooftops","屋顶小镇"]];
  var twists = [["✨","A lost star","迷路的星星"],["🎈","A runaway balloon","逃跑的气球"],["🔑","A tiny door","一扇小门"]];
  var names = [["Cast","角色"],["Place","场景"],["Surprise","惊喜"]];
  var questions = [["Who is the star?","谁来当主角？"],["Where are we going?","我们要去哪儿？"],["What does the cat find?","猫咪发现了什么？"]];
  var skies = ["#cdb9ec","#9bdde2","#f6a88f"];
  var land = ["#7e679e","#408faa","#b56583"];
  var catColors = [
    ["#f9e9c7","#c97848","#553956"],
    ["#594273","#725488","#a178bd"],
    ["#e6edf6","#bed2f0","#7891c6"]
  ];
  function l(en, zh) { return lang === "zh" ? zh : en; }
  function item(row) { return row[lang === "zh" ? 2 : 1]; }
  function word(row) { return l(row[0], row[1]); }
  function at(index) { return picks[index] === null ? 0 : picks[index]; }
  function stop() { window.clearTimeout(timer); timer = null; playing = false; }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); }
  function btn(label, action, primary) {
    var b = document.createElement("button");
    b.type = "button"; b.className = primary ? "story-btn story-primary" : "story-btn";
    b.textContent = label;
    b.addEventListener("click", action);
    return b;
  }
  function worldArt(w) {
    if (w === 0) return '<circle cx="512" cy="47" r="29" fill="#fff1b4"/><path d="M0 158Q100 109 219 158T440 153T640 155V320H0Z" fill="#9884b3"/><g fill="#ffdcac"><circle cx="69" cy="94" r="4"/><circle cx="177" cy="59" r="3"/><circle cx="406" cy="93" r="5"/><circle cx="577" cy="87" r="3"/><circle cx="311" cy="48" r="4"/></g><path d="M70 251v-36m0 19-18-13m18 19 19-16m458 26v-43m0 25 24-19m-24 20-17-18" stroke="#fbd6c6" stroke-width="8" stroke-linecap="round"/>';
    if (w === 1) return '<circle cx="520" cy="52" r="28" fill="#fff1b4"/><path d="M0 152q55-29 110 0t110 0 110 0 110 0 110 0 110 0v160H0Z" fill="#58bcc5"/><path d="M28 219q44-18 88 0m369 4q40-18 80 0M154 259q120-21 240 0" stroke="#b3eef1" stroke-width="7" fill="none" stroke-linecap="round"/><g fill="#d2f3f3"><circle cx="90" cy="102" r="7"/><circle cx="111" cy="78" r="4"/><circle cx="557" cy="135" r="6"/></g>';
    return '<circle cx="499" cy="54" r="34" fill="#ffe3ad"/><path d="M0 145l62-58 62 58v68H0m420-71 64-63 66 63v65H420m104-53 58-42 58 42v74H524" fill="#a85375"/><path d="M43 144h25v32H43m417-31h24v28h-24m99 9h21v24h-21" fill="#ffe3ad"/><path d="M0 260h640m-640 25h640" stroke="#eab1a4" opacity=".6" stroke-width="6"/>';
  }
  function catArt(c, x, y) {
    var p = catColors[c];
    return '<g transform="translate('+x+' '+y+')"><g class="story-mover"><path d="M20 20q52 4 48-39" fill="none" stroke="'+p[2]+'" stroke-width="12" stroke-linecap="round"/><ellipse cy="30" rx="49" ry="38" fill="'+p[1]+'"/><path d="M-42-27l5-53 32 26 35-26 6 54q12 44-36 50-51-1-42-51Z" fill="'+p[0]+'" stroke="'+p[2]+'" stroke-width="3"/><path d="M-38-24l4-46 27 22-5 22-23 17m45-43 17-17 5 26-9 11" fill="'+p[1]+'"/><circle cx="-20" cy="-15" r="4" fill="#2d203a"/><circle cx="13" cy="-15" r="4" fill="#2d203a"/><path d="M-6-3h5l-2 4Z" fill="#2d203a"/><path d="M-39-2l-16 0m17 8-15 6m84-14h17m-16 8 15 6" stroke="'+p[2]+'" stroke-width="2" stroke-linecap="round"/></g></g>';
  }
  function twistArt(t, third) {
    var y = third && t !== 2 ? 104 : 171;
    var art = [
      '<path d="M0-35L9-12 34-11 15 5 21 30 0 17-21 30-15 5-34-11-9-12Z" fill="#ffd76c" stroke="#74465d" stroke-width="4"/><circle cx="-6" cy="1" r="2.4" fill="#453052"/><circle cx="6" cy="1" r="2.4" fill="#453052"/>',
      '<path d="M0 18q23 24 6 58" fill="none" stroke="#59324f" stroke-width="3"/><ellipse cy="-10" rx="29" ry="37" fill="#e56d84" stroke="#74465d" stroke-width="4"/><path d="M-12-24q-10 15-4 23" fill="none" stroke="#ffd9da" stroke-width="5" stroke-linecap="round"/>',
      third ? '<path d="M-25 44v-35q0-30 30-30 28 2 29 29v36Z" fill="#fff0ac" stroke="#67435e" stroke-width="5"/><path d="M-26 44l-16-16V-4Q-40-24-21-22L-18 44Z" fill="#cc745c"/><path d="M3 4l4 9 10 1-8 6 3 9-9-5-8 5 2-9-8-6 10-1Z" fill="#bf655a"/>' : '<path d="M-27 41V1q0-30 28-30 27 0 29 30v40Z" fill="#e68c64" stroke="#67435e" stroke-width="5"/><circle cx="17" cy="17" r="4" fill="#fff2b5"/>'
    ][t];
    return '<g transform="translate(445 '+y+')"><g class="story-float">'+art+'</g></g>';
  }
  function finale(w,t) {
    if (t === 0) return '<g class="story-float" fill="#ffe88e"><ellipse cx="410" cy="160" rx="85" ry="58" opacity=".29"/><path d="M406 125l-7-19m32 25 15-15m19 28 23-7m-104 21-27-5m35 21-21 18" stroke="#ffe88e" fill="none" stroke-width="8" stroke-linecap="round"/>'+(w===2 ? '<rect x="45" y="146" width="21" height="27"/><rect x="463" y="147" width="19" height="25"/><rect x="571" y="171" width="17" height="21"/>' : '')+'</g>';
    if (t === 1) return w===1 ? '<path class="story-float" d="M307 212h164l-38 47h-90Z" fill="#ffc17b" stroke="#765049" stroke-width="5"/>' : '<g fill="#ffcba6" class="story-float"><circle cx="309" cy="199" r="7"/><circle cx="259" cy="220" r="5"/><circle cx="218" cy="233" r="3"/></g>';
    return ['<g class="story-float" fill="#ffebb1"><ellipse cx="510" cy="204" rx="19" ry="9" transform="rotate(-18 510 204)"/><ellipse cx="537" cy="223" rx="18" ry="8" transform="rotate(12 537 223)"/></g>','<path class="story-float" d="M494 183q25-42 56-8l28-20-5 43-25-13q-30 24-54-2Z" fill="#f8dc83"/><circle cx="517" cy="177" r="3" fill="#392931"/>','<path class="story-float" d="M489 189l40-48 45 47H489Z" fill="#ffd69b" stroke="#7f4659" stroke-width="4"/>'][w];
  }
  function paint() {
    var w = at(1), part = finished || playing ? frame : step < 2 ? 0 : 1;
    var x = part === 0 ? 164 : part === 1 ? 282 : 366;
    var y = part === 2 && at(2) === 1 ? (w === 1 ? 175 : 128) : 188;
    var depth = '<defs><filter id="clay-shadow" x="-35%" y="-35%" width="175%" height="180%"><feDropShadow dx="1" dy="5" stdDeviation="4" flood-color="#2b1f2a" flood-opacity=".35"/></filter><radialGradient id="clay-light" cx="35%" cy="29%" r="70%"><stop offset="0" stop-color="#fff5dc" stop-opacity=".24"/><stop offset=".55" stop-color="#fff5dc" stop-opacity=".05"/><stop offset="1" stop-color="#4d2b46" stop-opacity=".21"/></radialGradient><pattern id="clay-grain" width="28" height="24" patternUnits="userSpaceOnUse"><circle cx="4" cy="3" r=".8" fill="#fff8e7"/><circle cx="16" cy="12" r=".9" fill="#673c4b"/><circle cx="25" cy="20" r=".75" fill="#fff4e1"/></pattern></defs>';
    stage.innerHTML = '<svg viewBox="0 0 640 320" aria-hidden="true" focusable="false" xmlns="http://www.w3.org/2000/svg">'+depth+'<rect width="640" height="320" fill="'+skies[w]+'"/><path d="M0 197Q250 165 640 211V320H0Z" fill="'+land[w]+'"/>'+worldArt(w)+(part===2 ? finale(w,at(2)) : '')+'<g filter="url(#clay-shadow)">'+(picks[2] !== null && part > 0 ? twistArt(at(2),part === 2) : '')+catArt(at(0),x,y)+'</g><rect width="640" height="320" fill="url(#clay-light)"/><rect width="640" height="320" fill="url(#clay-grain)" class="clay-detail"/><rect x="14" y="14" width="612" height="292" rx="18" fill="none" stroke="#fff" opacity=".58" stroke-width="2"/></svg>';
  }
  function describe() {
    if (!playing && !finished) return [
      l("Casting call! Pick a cat to begin.","选角开始！挑一只猫。"),
      l("Your cat is ready. Pick a place to explore.","小猫准备好了。挑个地方去探险！"),
      l("The stage is set. Pick what the cat discovers.","舞台搭好了。选一个猫咪会遇见的惊喜。")
    ][step];
    var who = item(keys[at(0)]), where = item(worlds[at(1)]);
    if (frame === 0) return l(who+" tiptoes into the "+where.toLowerCase()+".", who+"蹑手蹑脚地走进"+where+"。");
    if (frame === 1) return l("Wait! The cat finds "+item(twists[at(2)]).toLowerCase()+".", "咦！小猫发现了"+item(twists[at(2)])+"。");
    var endings = [
      [l("The star lands in a flower and lights up the whole garden.","星星落在花里，照亮了整座花园。"),l("The star dives in and paints the sea gold.","星星跳进海里，把大海染成金色。"),l("The star lands on a chimney. All the windows wink back.","星星落在烟囱上，窗户全都眨起了眼。")],
      [l("The balloon lifts the cat right over the flowers.","气球带着小猫飞过了花丛。"),l("The cat ties the balloon to a paper boat. Off they go!","小猫把气球系在纸船上，出发啦！"),l("The balloon carries a little cat parade across the roofs.","气球带着小猫在屋顶上游行。")],
      [l("The tiny door opens to a room full of sleeping seeds.","小门后面，种子们正在睡觉。"),l("Behind the tiny door, a paper fish conducts the waves.","小门后面，一条纸片鱼正在指挥海浪。"),l("The tiny door opens onto a roof no one has ever seen.","小门打开了，后面是一个从没见过的屋顶。")]
    ];
    return endings[at(2)][at(1)];
  }
  function frameControls(focus) {
    clear(actions);
    if (playing) {
      actions.appendChild(btn(l("Next scene","下一幕"), advance, true));
      actions.appendChild(btn(l("Stop and edit","停止并编辑"), edit));
    } else if (finished) {
      actions.appendChild(btn(l("Play again","再看一遍"), start, true));
      actions.appendChild(btn(l("Change the twist","换个惊喜"), edit));
      actions.appendChild(btn(l("Make a new movie","拍一部新的"), reset));
    } else if (step > 0) {
      actions.appendChild(btn(l("Back one step","退回一步"), function () { step -= 1; render(true); }));
    }
    if (focus) prompt.focus();
  }
  function runClock() {
    window.clearTimeout(timer);
    if (playing && !(reduced && reduced.matches)) timer = window.setTimeout(function () { advance(false); }, 2400);
  }
  function advance(focus) {
    if (!playing) return;
    if (frame >= 2) {
      stop(); finished = true;
      seen[picks.join(",")] = true;
      render(focus !== false);
      return;
    }
    frame += 1;
    if (focus !== false) render(true);
    else {
      prompt.textContent = l("Scene "+(frame+1)+" of 3","第 "+(frame+1)+" 幕 / 共 3 幕");
      caption.textContent = describe();
      paint();
    }
    runClock();
  }
  function start() {
    if (picks.some(function (v) { return v === null; })) return;
    stop(); frame = 0; playing = true; finished = false; render(true); runClock();
  }
  function edit() { stop(); finished = false; step = 2; render(true); }
  function reset() { stop(); finished = false; step = 0; picks = [null,null,null]; render(true); }
  function render(focus) {
    clear(progress); clear(options);
    names.forEach(function (n,i) {
      var li = document.createElement("li");
      li.textContent = (i+1)+". "+word(n)+(picks[i] !== null ? " ✓" : "");
      if (!finished && !playing && step===i) li.setAttribute("aria-current","step");
      progress.appendChild(li);
    });
    if (playing) prompt.textContent = l("Scene "+(frame+1)+" of 3","第 "+(frame+1)+" 幕 / 共 3 幕");
    else if (finished) prompt.textContent = l("The end! Movies made: "+Object.keys(seen).length,"剧终！已拍小电影："+Object.keys(seen).length+" 部");
    else {
      prompt.textContent = word(questions[step]);
      [keys,worlds,twists][step].forEach(function (row,i) {
        var b=btn("",function () {
          picks[step]=i;
          if (step===2) start(); else { step+=1; render(true); }
        });
        b.classList.add("story-pick");
        b.setAttribute("aria-pressed",picks[step]===i ? "true":"false");
        var icon=document.createElement("span");
        icon.className="story-icon"; icon.setAttribute("aria-hidden","true"); icon.textContent=row[0];
        b.appendChild(icon); b.appendChild(document.createTextNode(item(row))); options.appendChild(b);
      });
    }
    caption.textContent = describe();
    stage.classList.toggle("is-playing",playing);
    paint(); frameControls(focus);
  }
  function applyLang() {
    root.setAttribute("data-lang",lang); root.lang=l("en","zh-Hans");
    var translated=document.querySelectorAll(".story-shell [data-en]");
    for (var i=0;i<translated.length;i++) translated[i].textContent=translated[i].getAttribute("data-"+lang);
    langBtn.textContent=l("中文","English"); langBtn.setAttribute("aria-label",l("Switch to Chinese","切换到英语"));
    id("story-controls").setAttribute("aria-label",l("Make a mini-film","拍一部小电影"));
    document.title=l("The Cat’s Next Scene","三花猫的下一幕")+" · It is a studio";
    render(false);
  }
  langBtn.addEventListener("click",function () {
    lang=l("zh","en");
    try { localStorage.setItem("has-demo-lang",lang); } catch (_) {}
    applyLang();
  });
  applyLang();
})();
