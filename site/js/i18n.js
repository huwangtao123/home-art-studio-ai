(function (w) {
  "use strict";
  if (/MicroMessenger/i.test(navigator.userAgent || "")) {
    document.documentElement.classList.add("is-wechat");
  }
  try {
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var glOk = false;
    var c = document.createElement("canvas");
    glOk = !!(c.getContext("webgl") || c.getContext("experimental-webgl"));
    if (reduce || !glOk) document.documentElement.classList.add("no-webgl");
  } catch (e) {
    document.documentElement.classList.add("no-webgl");
  }


  var KEY = "has-demo-lang";
  var AI = "AI remix of a student painting / 学生作品的 AI 再创作";

  var en = {
    title: "It is a studio / 一个工作室 · Kids' art classes in Bothell, WA",
    skip: "Skip to the paintings",
    navAria: "Sections",
    navGallery: "Gallery",
    navLumi: "Lumi",
    navStyles: "Styles",
    navClip: "Clip",
    navPlay: "Play",
    navStudio: "Studio",
    langBtn: "中文",
    langBtnAria: "Switch to Chinese",
    chapterWeek1: "This week",
    chapterWeek2: "Another class",
    chapterGallery: "Gallery",
    chapterPlay: "Play",
    chapterStudio: "Studio",
    heroHeadline: "Your child's painting becomes a character that comes back every week.",
    heroStudio: "From It is a studio, a kids' art studio in Bothell, WA.",
    heroConsent: "Always labeled: every AI image and clip here says “AI remix of a student painting.” The child's painting stays the child's. The AI remix is never presented as their own work.",
    ctaWechat: "Ask about classes on WeChat",
    ctaPainting: "This week's paintings",
    heroHint: "Drag across the painting to repaint it.",
    brushLabel: "AI brush",
    brushAria: "AI brush style",
    origShort: "Original",
    origConsent: "Student painting, shared with parent consent.",
    origConsentFull: "Student painting, shared with parent consent. Lightly retouched to remove names and signatures.",
    lumiKicker: "The character",
    lumiTitle: "Meet Lumi / 灯灯.",
    lumiIntro: "An invented lantern-fish, drawn from the green striped fish in this week's painting. Not a student's name, and not a character that already exists.",
    lumiSheetCap: "Character sheet, AI generated. The label is burned into the image.",
    stylesKicker: "Pick a look",
    stylesTitle: "Same painting. Three looks.",
    styleGouache: "Gouache",
    styleRiso: "Risograph",
    styleClay: "Clay",
    styleShowing: "Showing: ",
    clipKicker: "A clip to send",
    clipTitle: "Lumi swims through the lanterns.",
    clipCap: "Animated clip, AI generated. The label is burned into the video.",
    galleryKicker: "The class wall",
    galleryTitle: "Students' paintings.",
    galleryIntro: "Shared by the studio, lightly retouched to remove names and signatures. These are the children's own work.",
    galLanterns: "Mid-Autumn lanterns. Student painting, shared with parent consent.",
    galBedroom: "Bow bedroom. Student painting, shared with parent consent.",
    galSofa: "Red sofa. Student painting, shared with parent consent.",
    galLiving: "Living room. Student painting, shared with parent consent.",
    galCafe: "Night cafe, a master study. Student painting, shared with parent consent.",
    week2Kicker: "Another class",
    week2Title: "The bow bedroom, three looks.",
    playKicker: "Play",
    playTitle: "Find the fish among the lanterns.",
    playCap: "The hidden fish is from the original painting. Lumi is an AI remix. ",
    playOpen: "Open full screen",
    valueKicker: "For the studio",
    valueTitle: "Why it helps.",
    value1Title: "Enrollment",
    value1Body: "A labeled clip families want to share.",
    value2Title: "Retention",
    value2Body: "Lumi comes back next class.",
    value3Title: "End of term",
    value3Body: "One character, one little film from the term's paintings.",
    valueNote: "A concept demo. No results claimed.",
    studioKicker: "The real studio",
    studioTitle: "It is a studio",
    studioTitleZh: "一个工作室",
    studioEyebrow: "Children's Art Classes in Bothell, WA",
    studioIntro: "A local Bothell studio for families looking for art learning with clear structure and direct communication.",
    studioAges: "Weekly art classes",
    studioAge46: "Ages 4-6",
    studioAge46Body: "Colors, shapes, storytelling, and hands-on confidence.",
    studioAge710: "Ages 7-10",
    studioAge710Body: "Drawing, painting, mixed media, and finishing a project.",
    studioAge11: "Ages 11+",
    studioAge11Body: "Deeper technique and a personal style.",
    studioSmall: "Small-group learning, with room for individual guidance.",
    studioCamp: "Past event: the 2026 summer camp for ages 4-6 covered art, music, Chinese, calligraphy, and clay.",
    wechatLabel: "Add us on WeChat",
    wechatScan: "Open WeChat, scan the code, and send your child's age plus the program you're interested in.",
    wechatCaption: "Primary contact for class questions and trial lesson requests.",
    footerPrivacy: "Privacy and labeling. Student paintings are shown with no names or signatures. Children's faces are softly blurred where shown. Every AI asset is labeled “AI remix of a student painting.”",
    footerDemo: "Home Art Studio AI is a demo and not a live product.",
    altHero: "A child's Mid-Autumn painting: colorful paper lanterns and two decorative fish hanging on teal strings against a blue field",
    altSheet: "AI character sheet of Lumi, a green striped lantern-fish with a tiny glowing paper lantern, shown in four poses",
    altLanternsAi: "AI gouache picture-book version of the Mid-Autumn lanterns painting",
    altOrigLanterns: "Original student painting of hanging lanterns and fish",
    altBedroom: "A child's painting of a bedroom with a bed, red bows on a blue wall, a pink floor of hearts, and three small animals",
    altBedroomAi: "AI gouache picture-book version of the bedroom painting",
    altOrigBedroom: "Original student painting of the bow bedroom",
    altSofa: "A child's painting of a red sofa, two cats, an orange rug, and a purple wall of petals",
    altLiving: "A child's painting of a colorful living room with a sofa, a bookshelf, and a cat on a blue rug",
    altCafe: "A student's master study of a night cafe: yellow walls, a starry blue sky, and a green tree, cropped to the building and sky",
    altQr: "WeChat QR code for It is a studio",
    compareAria1: "Drag to compare the original painting with the AI remix",
    compareAria2: "Drag to compare the original bedroom painting with the AI remix",
    styleAria1: "Style for the lanterns",
    styleAria2: "Style for the bedroom",
    gameTitle: "Find the fish among the lanterns",
    gameCredit: "The hidden fish is from the original student painting. Lumi is an invented character from an AI remix, never presented as the child's own work.",
    gameRound: "Round",
    gameOf: "of",
    gameTaps: "Taps left",
    gameScore: "Score",
    gameSound: "Sound",
    gameHint: "Tap the lanterns. A little fish is hiding among them.",
    gameHintRound: "Round {n}: find the fish among the lanterns. You have {taps} taps.",
    gameFound: "You found the fish! +{n} points.",
    gameMiss: "The fish was over here. Next round!",
    gameEndTitle: "Nice find!",
    gameEndBody: "You scored {n} points across 3 short rounds. The hidden fish is from the original painting. Lumi is an AI remix of a student painting.",
    gameAgain: "Play again",
    gameBack: "Back to the demo",
    gameBoardAria: "A field of hanging lanterns. Tap to find the fish.",
    gameFishAlt: "The green striped fish from the original student painting",
    gameLumiAlt: "Lumi, a lantern-fish from an AI remix of a student painting"
  };

  var zh = {
    title: "一个工作室 It is a studio · Bothell 儿童艺术课",
    skip: "跳到画廊",
    navAria: "页面章节",
    navGallery: "画廊",
    navLumi: "灯灯",
    navStyles: "风格",
    navClip: "短片",
    navPlay: "游戏",
    navStudio: "工作室",
    langBtn: "EN",
    langBtnAria: "切换为英文",
    chapterWeek1: "这一周",
    chapterWeek2: "另一堂课",
    chapterGallery: "画廊",
    chapterPlay: "游戏",
    chapterStudio: "工作室",
    heroHeadline: "孩子的画，变成每周都会回来的小角色。",
    heroStudio: "来自 Bothell 儿童艺术工作室「一个工作室」。",
    heroConsent: "每一张 AI 图和每一段片子都会标明「学生作品的 AI 再创作」。原画是孩子的。AI 再创作不会被当成孩子的原作。",
    ctaWechat: "微信咨询课程",
    ctaPainting: "看这周的画",
    heroHint: "在画上拖动，把它重新画一遍。",
    brushLabel: "AI 画笔",
    brushAria: "AI 画笔风格",
    origShort: "原作",
    origConsent: "学生作品，经家长同意分享。",
    origConsentFull: "学生作品，经家长同意分享。已做轻度修饰，去除姓名和签名。",
    lumiKicker: "角色",
    lumiTitle: "认识灯灯 / Lumi。",
    lumiIntro: "一个虚构的灯笼鱼角色，来自这周画里那条绿白条纹的小鱼。不是学生的名字，也不是已有的形象。",
    lumiSheetCap: "角色设定，由 AI 生成。标注已烧录在图片上。",
    stylesKicker: "选一个样子",
    stylesTitle: "同一幅画，三种样子。",
    styleGouache: "水粉",
    styleRiso: "孔版",
    styleClay: "黏土",
    styleShowing: "正在看：",
    clipKicker: "发给家人",
    clipTitle: "灯灯游过灯笼之间。",
    clipCap: "动画短片，由 AI 生成。片子里已烧录标注。",
    galleryKicker: "教室里的墙",
    galleryTitle: "学生的画。",
    galleryIntro: "经家长同意分享，已做轻度修饰，去除姓名和签名。这些是孩子们自己的作品。",
    galLanterns: "中秋灯笼。学生作品，经家长同意分享。",
    galBedroom: "蝴蝶结卧室。学生作品，经家长同意分享。",
    galSofa: "红色沙发。学生作品，经家长同意分享。",
    galLiving: "客厅。学生作品，经家长同意分享。",
    galCafe: "夜晚咖啡馆临摹。学生作品，经家长同意分享。",
    week2Kicker: "另一堂课",
    week2Title: "蝴蝶结卧室，三种样子。",
    playKicker: "玩一玩",
    playTitle: "灯笼里找小鱼。",
    playCap: "游戏里要找的小鱼来自学生原作。灯灯是 AI 再创作。",
    playOpen: "全屏玩",
    valueKicker: "对工作室的帮助",
    valueTitle: "为什么要做这个。",
    value1Title: "招生",
    value1Body: "一段家长想转发的、带标注的短片。",
    value2Title: "续课",
    value2Body: "下一次课，灯灯还会回来。",
    value3Title: "学期末",
    value3Body: "一个角色，把这学期的画收成一部小片子。",
    valueNote: "这是概念演示，不声称任何效果数据。",
    studioKicker: "真实的工作室",
    studioTitle: "一个工作室",
    studioTitleZh: "It is a studio",
    studioEyebrow: "Bothell, WA 儿童艺术课程",
    studioIntro: "面向 Bothell 家庭的本地艺术学习空间，重视清晰安排、稳定节奏和直接沟通。",
    studioAges: "常规艺术课程",
    studioAge46: "4-6 岁",
    studioAge46Body: "从色彩、形状与故事表达入手，建立动手能力与自信。",
    studioAge710: "7-10 岁",
    studioAge710Body: "加强绘画、色彩、综合材料与完整作品创作能力。",
    studioAge11: "11 岁以上",
    studioAge11Body: "适合希望提升技巧、形成个人风格的学生。",
    studioSmall: "小班教学，方便个别指导。",
    studioCamp: "往期活动：2026 年夏令营（4-6 岁）包含绘画、音乐、中文、书法和黏土。",
    wechatLabel: "添加微信咨询",
    wechatScan: "打开微信扫一扫，并发送孩子年龄与想咨询的课程类型。",
    wechatCaption: "这是课程咨询与试听课沟通的主要入口。",
    footerPrivacy: "隐私与标注。学生作品不含姓名或签名，照片中朝向镜头的孩子面部已做轻度柔化。每一项 AI 内容都标明「学生作品的 AI 再创作」。",
    footerDemo: "Home Art Studio AI 是演示，不是正式上线的产品。",
    altHero: "一幅孩子的中秋画：蓝底上挂着许多彩色灯笼和两条装饰小鱼",
    altSheet: "灯灯的 AI 角色设定：一条带着小灯笼的绿白条纹灯笼鱼，四个姿势",
    altLanternsAi: "中秋灯笼画的水粉绘本风 AI 再创作",
    altOrigLanterns: "灯笼与小鱼的学生原作",
    altBedroom: "一幅孩子的画：卧室里有床、蓝墙上的红蝴蝶结、铺满爱心的粉地板和三只小动物",
    altBedroomAi: "蝴蝶结卧室的水粉绘本风 AI 再创作",
    altOrigBedroom: "蝴蝶结卧室的学生原作",
    altSofa: "一幅孩子的画：红色沙发、两只猫、橙色地毯和铺满花瓣的紫墙",
    altLiving: "一幅孩子的画：彩色客厅里有沙发、书架和地毯上的一只猫",
    altCafe: "学生临摹的夜晚咖啡馆：黄墙、繁星蓝天和一棵绿树，已裁至建筑与天空",
    altQr: "「一个工作室」的微信二维码",
    compareAria1: "拖动对比学生原作与 AI 再创作",
    compareAria2: "拖动对比卧室原作与 AI 再创作",
    styleAria1: "灯笼画的风格",
    styleAria2: "卧室的风格",
    gameTitle: "灯笼里找小鱼",
    gameCredit: "要找的小鱼来自学生原作。灯灯是虚构角色，来自 AI 再创作，不会被当成孩子的原作。",
    gameRound: "轮次",
    gameOf: "/",
    gameTaps: "剩余次数",
    gameScore: "得分",
    gameSound: "声音",
    gameHint: "点一点灯笼。有一条小鱼藏在其中。",
    gameHintRound: "第 {n} 轮：在灯笼里找小鱼。你有 {taps} 次机会。",
    gameFound: "找到小鱼了！+{n} 分。",
    gameMiss: "小鱼在这儿。下一轮！",
    gameEndTitle: "找得真好！",
    gameEndBody: "三轮一共得到 {n} 分。要找的小鱼来自学生原作。灯灯是学生作品的 AI 再创作。",
    gameAgain: "再玩一次",
    gameBack: "返回演示",
    gameBoardAria: "挂满灯笼的游戏区，点一下找出小鱼",
    gameFishAlt: "学生原作里的绿白条纹小鱼",
    gameLumiAlt: "灯灯，来自学生作品的 AI 再创作"
  };

  var pack = { en: en, zh: zh };
  var lang = "en";

  function detect() {
    try {
      var q = new URLSearchParams(location.search).get("lang");
      if (q === "zh" || q === "en") return q;
    } catch (e) {}
    try {
      var s = localStorage.getItem(KEY);
      if (s === "zh" || s === "en") return s;
    } catch (e2) {}
    var n = (navigator.language || "").toLowerCase();
    return n.indexOf("zh") === 0 ? "zh" : "en";
  }

  function t(key) {
    var p = pack[lang] || en;
    return (p[key] != null ? p[key] : en[key]) || key;
  }

  function apply(next) {
    if (next) lang = next === "zh" ? "zh" : "en";
    document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
    document.documentElement.setAttribute("data-lang", lang);
    try { localStorage.setItem(KEY, lang); } catch (e) {}
    var title = t("title");
    if (title && !(document.body && document.body.getAttribute("data-page") === "work")) document.title = title;
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var key = el.getAttribute("data-i18n");
      if (el.hasAttribute("data-i18n-html")) el.innerHTML = t(key);
      else el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-aria]").forEach(function (el) {
      el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria")));
    });
    document.querySelectorAll("[data-i18n-alt]").forEach(function (el) {
      el.setAttribute("alt", t(el.getAttribute("data-i18n-alt")));
    });
    document.querySelectorAll(".style-name").forEach(function (el) {
      var on = el.parentElement && el.parentElement.querySelector(".style-bar .is-on");
      var label = on ? on.textContent.trim() : "";
      el.textContent = t("styleShowing") + label + ". " + AI;
    });
    document.querySelectorAll("[data-en][data-zh]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "zh" ? "data-zh" : "data-en");
    });
    document.querySelectorAll("img[data-alt-en]").forEach(function (el) {
      el.setAttribute("alt", el.getAttribute(lang === "zh" ? "data-alt-zh" : "data-alt-en") || el.alt);
    });
    document.querySelectorAll("[data-ph-en]").forEach(function (el) {
      el.setAttribute("placeholder", el.getAttribute(lang === "zh" ? "data-ph-zh" : "data-ph-en"));
    });
    document.querySelectorAll("[data-aria-en]").forEach(function (el) {
      el.setAttribute("aria-label", el.getAttribute(lang === "zh" ? "data-aria-zh" : "data-aria-en"));
    });
    try { document.dispatchEvent(new CustomEvent("demo:lang", { detail: lang })); } catch (e3) {}
    var tt = document.body && document.body.getAttribute("data-title-" + lang);
    if (tt) document.title = tt;
    if (w.LumiGame && typeof w.LumiGame.setLang === "function") w.LumiGame.setLang(lang);
  }

  function toggle() {
    apply(lang === "zh" ? "en" : "zh");
  }

  w.DemoI18n = {
    AI: AI,
    t: t,
    apply: apply,
    toggle: toggle,
    detect: detect,
    get lang() { return lang; },
    KEY: KEY
  };

  lang = detect();
  document.documentElement.lang = lang === "zh" ? "zh-Hans" : "en";
  document.documentElement.setAttribute("data-lang", lang);
})(window);
