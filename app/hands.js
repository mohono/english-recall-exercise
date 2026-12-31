"use strict";
// The hands-free view of every exercise in data/. An exercise runs in the frame on the one shared engine
// (drill.html?d=<collection>/<id>), and this shell adds the sidebar of all exercises, big text, themes, keys,
// auto mode, touch and a remembered place. Both views use the same lesson elements and audio player.

/* ---------- settings ---------- */
const SIZES = [14, 16, 18, 20, 22, 24, 26, 28, 30, 33, 36, 40, 44];   // root font size of the lesson, px
const THEMES = ["light", "dark", "contrast"];
// auto mode: what each setting can be (⋯, O); the values themselves are stored, not their place here
const THINKS = [1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60];   // s to think before the answer opens
const PER_WORD = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1];                // extra s to think per word of the English
const AFTERS = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30];            // s to wait once the answer has been read
const TIMES = [1, 2, 3];                                                // times the answer is read aloud
const REPS = [0, 1, 2, 3, 4, 5];                                        // extra full rounds of a sentence: Persian, then English
const RATES = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1, 1.1, 1.2];   // reading speed (1 = the voice's own)
// Keep the original "rate" key for English. Persian clips used to play at their recorded speed.
const DEFAULTS = {
  think: 10, perWord: 0, after: 3, speak: true, readPersian: true, readEnglish: true,
  persianRate: 1, rate: 0.75, times: 1, reps: 0, typing: false, practice: 2,
};
const REPEAT_GAP = 900;              // ms between two readings of the same answer

// key -> command (Space is next, Shift+Space previous: see onKey). ↑ ↓ PageUp PageDown keep scrolling.
const KEYS = {
  Enter: "step", ArrowRight: "step", n: "step", ArrowLeft: "prev", b: "prev",
  r: "again", 1: "replayPersian", 2: "replayEnglish", "۱": "replayPersian", "۲": "replayEnglish", m: "switchView",
  p: "auto", "=": "faster", "-": "slower",
  c: "bookmark", x: "star", "*": "star", "+": "anki", ".": "bigger", ",": "smaller",
  v: "speakAnswers", l: "side", t: "theme", f: "fullscreen", o: "settings", e: "side", ";": "shorterWait", "'": "longerWait", "?": "help",
};
const MOVES = new Set(["step", "prev"]);   // these restart the auto countdown

/* ---------- stored state (per browser; everything still works without it) ---------- */
function load(key, dflt) {
  try { const v = localStorage.getItem("lhf." + key); return v === null ? dflt : JSON.parse(v); }
  catch { return dflt; }
}
function save(key, val) { try { localStorage.setItem("lhf." + key, JSON.stringify(val)); } catch { /* private window */ } }

// what this device cannot do is not offered at all (a phone that opened the laptop's address over the Wi-Fi):
// + Anki (AnkiConnect listens on the laptop's own 127.0.0.1)
const CAN_ANKI = ["127.0.0.1", "localhost", "[::1]"].includes(location.hostname);
const coarse = matchMedia("(pointer: coarse)");     // a touch screen is the main way in
const phone = matchMedia("(max-width: 700px)");   // bottom bar, sidebar as a drawer, dialogs full screen
let sideOpen = false;                // temporary drawer in Focus and on phones

const S = {
  size: load("size", phone.matches ? 18 : 24), theme: load("theme", "light"),
  ...Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, load(k, v)])),   // auto mode, read aloud
  focus: load("focus", true),
  side: load("side", true),          // the exercises sidebar (pages with more than one exercise)
  sideSmall: load("sideSmall", false),   // shrunk to a narrow strip of lesson numbers
  closed: load("closed", {}),        // sidebar groups: { collection: false } = open (closed until you open one)
  last: load("last", ""),            // path of the last lesson
};

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const frame = $("#lesson");
const STARRED = "starred/all";      // the exercise of every starred sentence (stars.js), first in the sidebar
let GROUPS = [];                     // data/index.json: [{ id, title, items: [{ id, title, units }] }]
let LESSONS = [];                    // every exercise in sidebar order: [{ path, title, units, group }]
let F = null;                        // the exercise in the frame: { win, doc, path, title, group, spans }
let lastActive = -1, lastShown = false;
let quietReveal = false;             // the next answer to open is not read aloud (going back, or it reads something else)

/* ---------- the engine, seen from outside ---------- */
const active = () => F ? F.spans.findIndex((s) => s.classList.contains("active")) : -1;
const panel = () => active() < 0 ? null : F.doc.querySelector(".drawer .slot");
const shown = () => { const p = panel(); return !!p && !p.querySelector(".answer").hidden; };
const place = () => load("at." + F.path, { i: 0, shown: false });
const ttsBusy = () => performance.now() < readingUntil || !!gapTimer || !!F?.win.speechSynthesis?.speaking;
// also an utterance asked for but not started yet (bounded: play() gives up on it after a few seconds)
const reading = () => !!pendingFa || ttsBusy() || F?.win.isFaPlaying?.() || (!!current && !readingUntil);

/* The Persian voice clip, played by the lesson page on the sentence it opened. */
let pendingFa = null, prompted = false;
function stopFa() {
  pendingFa = null;
  F?.win.stopFa?.();
}
async function maybeFa(a) {
  if (!S.speak || !S.readPersian || !F || a < 0 || shown() || paused) return;
  if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return;
  // A new lesson or starred prompt may still be loading its original recording.
  const request = F.win.faReady;
  pendingFa = request;
  await request;
  if (request !== pendingFa) return;
  pendingFa = null;
  if (!F || paused || active() !== a || shown() || !F.win.hasFa?.(a)) return;
  prompted = true;
  F.win.playFa(a);
}
function replayPersian() {
  const a = active();
  if (!F.win.hasFa?.(a)) return toast("No Persian recording for this prompt");
  const playing = F.win.isFaPlaying();
  hush();
  cutRead = false;
  prompted = true;
  if (!playing) F.win.playFa(a);
}
function replayEnglish() {
  if (!shown()) return toast("Reveal the answer first");
  const btn = panel().querySelector(".en-box .say");
  cutRead = false;
  if (speaking === btn) hush(); else play(btn);
}
function again() {
  const a = active();
  if (a >= 0) repeatSame(a);
}

function open(i, show = false) {     // show: with its answer, not read aloud
  if (!F.spans.length) { toast(F.path === STARRED ? "No starred sentences yet: ☆ a sentence in any exercise" : "This exercise is empty", 4000); return; }
  i = Math.max(0, Math.min(F.spans.length - 1, i));
  if (active() !== i) F.spans[i].click();           // the engine opens the drawer and brings it to the top
  if (show) reveal(true);
}
function openPlace() {               // auto mode starts a finished lesson again from the top
  const p = place();
  if (auto && p.i >= F.spans.length - 1 && p.shown) open(0);
  else open(p.i, p.shown);
}

function reveal(silent = false) {    // read aloud (if on) by changed(), however the answer was opened
  const p = panel();
  if (!p || !p.querySelector(".answer").hidden) return;
  quietReveal = silent;
  p.querySelector(".reveal").click();
}

/* ---------- reading aloud ----------
   Done here, not by the lesson page: Chrome lets a page speak only after a click or key in it, and the
   lesson page starts afresh with every lesson, while this view stays open. Voice and rate as in the engine. */
const TTS = window.speechSynthesis;
let voice = null, local = null;      // the engine's choice (often a network voice), and an offline one
let speaking = null;                 // the lesson's 🔊 button whose text is being read
let current = null, readingUntil = 0;   // the utterance, and when its reading is over at the latest
let gapTimer = 0;                    // the pause before the same answer is read once more
function pickVoice() {
  const vs = TTS.getVoices().filter((v) => /^en[-_]US$/i.test(v.lang));
  voice = vs.find((v) => /natural|online|neural|google|aria|jenny|ava|samantha/i.test(v.name))
    || vs.find((v) => v.localService) || vs[0] || null;
  local = vs.find((v) => v.localService) || null;   // none: the browser's default voice
}
function hush() {
  stopFa();
  stopEnglish();
}
function stopEnglish() {
  clearTimeout(gapTimer); gapTimer = 0;
  speaking?.classList.remove("on");
  speaking = current = null; readingUntil = 0;
  TTS?.cancel();
}
function play(btn, retry = true, times = 1) {   // read a 🔊 button's text from the start, `times` times over
  if (!btn) return;
  if (!TTS) { toast("This browser has no speech voice"); return; }
  // before the first click or key Chrome refuses to speak, and the utterance after a refused one can hang
  if (navigator.userActivation && !navigator.userActivation.hasBeenActive) {
    toast("Click once (or press a key) so the page may read aloud", 5000);
    return;
  }
  F?.win.speechSynthesis?.cancel();   // the lesson page's own reading, if any
  hush();
  const text = btn.dataset.say, u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US"; u.rate = S.rate;
  const v = retry && navigator.onLine ? voice : local;   // a network voice does not work offline
  if (v) u.voice = v;
  // Chrome may say "speaking" for a reading that never starts
  u.onstart = () => { if (current === u) readingUntil = performance.now() + 2000 + 90 * text.length * 0.9 / u.rate; };
  u.onend = u.onerror = (e) => {
    if (current === u) {
      btn.classList.remove("on"); speaking = current = null; readingUntil = 0;
      if (auto && times === 1 && !e.error && btn === panel()?.querySelector(".en-box .say")) {
        practiceLeft = S.practice * 1000;
      }
      if (times > 1 && !e.error) gapTimer = setTimeout(() => { gapTimer = 0; play(btn, true, times - 1); }, REPEAT_GAP);
    }
    if (e.error === "not-allowed") toast("Click once (or press a key) so the page may read aloud", 5000);
  };
  btn.classList.add("on"); speaking = btn; current = u;
  TTS.speak(u);
  setTimeout(() => {                 // not started (a network voice offline, or Chrome hanging): try once more, locally
    if (current !== u || readingUntil) return;
    stopEnglish();
    if (retry) {
      gapTimer = setTimeout(() => { gapTimer = 0; play(btn, false, times); }, 300);
    } else toast("Reading aloud did not start");
  }, retry ? 1500 : 4000);
}

function step() {
  const a = active();
  if (a < 0) openPlace();
  else if (!shown()) reveal();
  else if (a + 1 < F.spans.length) open(a + 1);
  else toast("End of the exercise", 4000);
}
function prev() {
  const a = active();
  if (a < 0) openPlace();
  else if (a > 0) open(a - 1, true);
}
function quiet() {
  F?.win.speechSynthesis?.cancel();
  hush();
  if (auto) { setAuto(false); toast("Auto off"); }
}
function readAnswer() {              // the open answer, as many times as set
  if (!S.speak || !S.readEnglish) return;
  const btn = panel()?.querySelector(".en-box .say");
  if (btn) play(btn, true, S.times);
}
function bookmark() {
  const p = panel();
  if (!p) { toast("Open a sentence first"); return; }
  const btn = p.querySelector(".cp-btn");
  btn.click();
  toast(btn.classList.contains("on") ? "Bookmark set 🔖" : "Bookmark removed");
}
function star() {
  const p = panel();
  if (!p) { toast("Open a sentence first"); return; }
  const btn = p.querySelector(".star-btn");
  if (!btn) return;
  btn.click();
  toast(btn.classList.contains("on") ? "Starred ⭐" : "Star removed");
}
function starCount() {               // the starred exercise grew or shrank (here, in the lesson or on another device)
  const l = LESSONS.find((x) => x.path === STARRED), g = GROUPS.find((x) => x.id === "starred");
  if (!l) return;
  l.units = g.items[0].units = Stars.list().length;
  const it = sideItem(STARRED);
  if (it) { it.querySelector(".prog").innerHTML = prog(l); it.parentElement.querySelector(".gc").textContent = l.units; }
}
function anki() {
  if (!CAN_ANKI) { toast("Anki is only reachable on the laptop itself"); return; }
  const p = panel();
  if (!p) { toast("Open a sentence first"); return; }
  const msg = p.querySelector(".anki-msg");
  const obs = new F.win.MutationObserver(() => { if (msg.textContent) toast(msg.textContent, 7000); });
  obs.observe(msg, { childList: true, characterData: true, subtree: true });
  setTimeout(() => obs.disconnect(), 60000);
  toast("Adding to Anki…", 4000);
  p.querySelector(".anki-btn").click();
}

/* ---------- auto mode ----------
   A sentence opens → think time (+ per word) → the answer opens and is read aloud (if on, × times) → the wait
   after it → the same sentence again if it is set to repeat (Persian first, then English) → the next sentence.
   The countdown only runs while nothing is being read aloud, no panel is open and you are not typing, so the
   time is always quiet time to think (or to read the answer). Any move, by key, the bar or a click in
   the lesson, starts the countdown of the new step afresh; a pause keeps it. */
let auto = false, paused = false, cutRead = false;   // cutRead: a pause stopped the answer being read
let practiceLeft = 0;                // quiet time to pronounce a completed English answer
let repLeft = 0;                     // extra rounds of this sentence left before the next one
let left = 0, total = 0, lastTick = 0, ticker = 0;   // ms of the countdown, and its full length
const overlayOpen = () => $("#help").open
  || document.body.classList.contains("more") || sideOpen;
function enWords() {
  const p = panel();
  return p ? (p.querySelector(".en-box .say")?.dataset.say || "").split(/\s+/).filter(Boolean).length : 0;
}
const stepTime = () => shown() ? S.after : S.think + S.perWord * enWords();
const resetReps = (a) => { repLeft = a >= 0 ? S.reps : 0; };
function restart() {                 // the countdown of the step the lesson is on now
  total = left = F && active() >= 0 ? stepTime() * 1000 : 0;
  showClock();
}
function holding() {                 // why the countdown is not running now ("" = it runs)
  if (!F) return "wait";
  if (reading()) return "read";
  if (overlayOpen() || $("#lessonSearch") === document.activeElement) return "hold";
  if (shown() && panel().querySelector("details.reviewing[open], .ipa-btn[aria-expanded=true]")) return "notes";
  const el = F.doc.activeElement;
  if (el?.matches?.("textarea")) return "typing";
  return "";
}
function tick() {
  const now = performance.now(), dt = now - lastTick;
  lastTick = now;
  if (!auto || paused) return showClock();
  const why = holding();
  if (!why && practiceLeft > 0) practiceLeft = Math.max(0, practiceLeft - dt);
  else if (!why && (left -= dt) <= 0) autoMove();
  showClock(why);
}
function autoMove() {
  const a = active();
  if (a < 0) openPlace();
  else if (!shown()) reveal();
  else if (repLeft > 0) { repLeft--; repeatSame(a); return; }   // Persian → think → English, again
  else if (a + 1 >= F.spans.length) return endOfLesson();   // auto mode never walks into the next exercise
  else open(a + 1);
  restart();                         // changed() restarts it as well, once the engine has moved
}
function repeatSame(a) {             // the same sentence again: the answer hidden, the Persian played, the think time
  hush();
  cutRead = false;
  if (!F.win.reopenAt?.(a)) { F.spans[a].click(); F.spans[a].click(); }   // no API: close, then open it again
  quietReveal = false;
  prompted = false;
  practiceLeft = 0;
  maybeFa(a);                        // before restart(), so the think time waits for the voice
  restart();
}
function endOfLesson() {
  setAuto(false);
  toast(`End of ${F.title} — auto off`, 6000);
}
function setAuto(on) {
  auto = on; paused = false; cutRead = false; practiceLeft = 0;
  clearInterval(ticker); ticker = 0;
  if (on) {
    const a = F ? active() : -1;
    if (F && a < 0) openPlace();
    else if (F && shown() && a === F.spans.length - 1) {
      if (a === 0) repeatSame(a); else open(0);
    }
    else if (!prompted && !reading()) maybeFa(a);
    resetReps(F ? active() : -1);
    restart();
    lastTick = performance.now();
    ticker = setInterval(tick, 100);
  }
  showClock();
}
function pause() {                   // P, the bar button, "pause" / "wait" / "hold": keep the step and its time
  if (!auto) { quiet(); return; }    // nothing to pause: just stop reading aloud
  if (paused) return;
  const ans = panel()?.querySelector(".en-box .say");
  cutRead = !!ans && (speaking === ans || !!gapTimer);   // reading the answer, or between two readings of it
  F?.win.speechSynthesis?.cancel();
  F?.win.pauseFa?.();
  stopEnglish();
  paused = true;
  showClock();
  toast("⏸ Paused");
}
function play_() {                   // start auto mode, or go on after a pause
  if (!auto) { setAuto(true); toast(`▶ Auto · ${S.think}s to think`); return; }
  if (!paused) { toast("Auto is already playing"); return; }
  paused = false;
  lastTick = performance.now();
  F?.win.resumeFa?.();
  if (!prompted && !reading()) maybeFa(active());
  if (cutRead && shown()) readAnswer();   // the answer was cut off: read it again
  cutRead = false;
  showClock();
  toast("▶ Playing");
}
function setThink(d) {
  S.think = stepIn(THINKS, S.think, d); save("think", S.think);
  if (auto && F && !shown()) restart();
  toast(`${S.think}s to think`);
}
function stepIn(list, value, d) {    // the value d places further on in list (from the nearest one)
  let i = list.indexOf(value);
  if (i < 0) i = list.reduce((b, v, j) => Math.abs(v - value) < Math.abs(list[b] - value) ? j : b, 0);
  return list[Math.max(0, Math.min(list.length - 1, i + d))];
}
function setAfter(d) {
  S.after = stepIn(AFTERS, S.after, d); save("after", S.after);
  if (auto && F && shown()) restart();
  toast(`${S.after}s wait after the answer`);
}
function showClock(why = auto && !paused ? holding() : "") {
  const btn = $("#auto");
  const caption = !auto ? "▶ Auto" : paused ? "▶ Resume" : "⏸ Pause";
  if (btn.firstElementChild.textContent !== caption) btn.firstElementChild.textContent = caption;
  btn.classList.toggle("on", auto && !paused);
  btn.classList.toggle("paused", paused);
  const c = $("#clock");
  c.hidden = !auto;
  document.body.classList.toggle("auto", auto);
  F?.doc.documentElement.classList.toggle("hf-auto", auto);
  if (!auto) return;
  const practicing = practiceLeft > 0;
  const sec = Math.max(0, Math.ceil((practicing ? practiceLeft : left) / 1000));
  const ans = shown();
  const status = paused ? "Paused" : why === "read" ? "Reading aloud" :
    why === "notes" ? "Close notes to continue" : why === "typing" ? "Typing" :
    why === "hold" ? "On hold" : why === "wait" ? "Waiting" :
    (practicing ? "Say it aloud" : ans ? "Next" : "Think") + " · " + sec + "s";
  const phase = c.querySelector(".phase");
  if (phase.textContent !== status) phase.textContent = status;
  c.classList.toggle("answer", ans);
  const remaining = practicing ? practiceLeft : left, duration = practicing ? S.practice * 1000 : total;
  c.style.setProperty("--done", duration ? (1 - remaining / duration).toFixed(3) : 0);
}

/* ---------- look ---------- */
function applyLook() {
  document.documentElement.dataset.theme = S.theme;
  $("#speak").classList.toggle("on", S.speak);
  $("#speak").setAttribute("aria-pressed", S.speak);
  if (!F) return;
  const root = F.doc.documentElement;
  root.style.setProperty("--hf-size", S.size + "px");
  root.dataset.hfTheme = S.theme;
  root.classList.toggle("hf-no-anki", !CAN_ANKI);
  root.classList.toggle("hf-auto", auto);            // touch: a sentence is "next" too, and is not selected by a long press
}
function setView(focus) {
  S.focus = focus;
  save("focus", focus);
  sideOpen = false;
  showSide();
  if (!F) return;
  if (focus && active() < 0) openPlace();
  F.win.setFocusView?.(focus);
}
function applyTyping() {             // show / hide the translation box in the lesson
  if (!F) return;
  try { F.win.setTyping?.(S.typing); } catch { /* the lesson page is not a drill */ }
}
function applyReadingRates() {
  F?.win.setReadingRates?.(S.rate, S.persianRate);
}
function keepPlace(change) {         // change the look without losing the line you are on
  const a = active();
  const el = a >= 0 ? F.spans[a] : F.spans.find((s) => s.getBoundingClientRect().bottom > 0);
  const top = el?.getBoundingClientRect().top;
  change();
  if (el) F.win.scrollBy(0, el.getBoundingClientRect().top - top);
}
function stepSize(d) {
  const i = SIZES.findIndex((s) => s >= S.size);
  S.size = SIZES[Math.max(0, Math.min(SIZES.length - 1, (i < 0 ? SIZES.length - 1 : i) + d))];
  save("size", S.size);
  F ? keepPlace(applyLook) : applyLook();
  toast(`Text ${S.size}px`);
}
function setTheme(t) { S.theme = t; save("theme", t); applyLook(); }
function setReadAloud(persian, english) {
  if (!persian && S.speak && S.readPersian) stopFa();
  if (!english && S.speak && S.readEnglish) {
    cutRead = false;
    practiceLeft = 0;
    stopEnglish();
  }
  S.speak = persian || english;
  save("speak", S.speak);
  // Keep the last audible combination for the toolbar's unmute action.
  if (S.speak) {
    S.readPersian = persian; save("readPersian", persian);
    S.readEnglish = english; save("readEnglish", english);
  }
  applyLook();
}

/* ---------- exercises: the sidebar lists every one, grouped by collection ---------- */
function goLesson(path) {
  const l = LESSONS.find((x) => x.path === path) || LESSONS.find((x) => x.path !== STARRED);   // not the stars: first lesson
  if (!l) { bootDone(); return; }
  hush();
  cutRead = false;
  practiceLeft = 0;
  boot(l.title);
  S.last = l.path; save("last", l.path);
  history.replaceState(null, "", "#" + l.path);
  F = null;
  frame.src = "drill.html?d=" + l.path;
  markSide(l.path);
}
function prog(l) {                   // ✓ once its last answer has been seen, else your place in it
  if (!l.units) return "";
  if (load("reached." + l.path, 0) >= l.units) return `<span class="done">✓</span>`;
  const p = load("at." + l.path, null);
  return p ? `${p.i + 1} / ${l.units}` : "";
}
const FA_NUM = (n) => String(n).replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹"[d]);
function buildSide() {
  // shrunk, an exercise is only a number: the ones in its title ("درس ۲ — Siblings" → ۲), or its place in the group
  const num = (l, k) => (l.title.match(/[۰-۹0-9]+/g) || [FA_NUM(k + 1)]).slice(0, 2).join("·");
  const title = it => {
    const ted = it.id.match(/^teded\/(\d+)-/);
    if (!ted) return esc(it.title);
    return `<span class="videoNo">${FA_NUM(+ted[1])}</span> <bdi dir="ltr">${esc(it.title.replace(/^.*?—\s*/, ""))}</bdi>`;
  };
  const q = (t) => esc(t).replace(/"/g, "&quot;");
  $("#exercises").innerHTML = `<div class="head"><input type="search" dir="auto" id="lessonSearch" placeholder="Search title or number" aria-label="Search lesson title or number" autocomplete="off"><button type="button" id="sideSize"></button></div>` +
    GROUPS.map((g) => `<section class="grp${S.closed[g.id] === false ? "" : " closed"}" data-c="${q(g.id)}">` +
      `<button class="gh" type="button" title="${q(g.title)}"><span class="caret">▾</span><span class="gt">${esc(g.title)}</span><span class="gc">${g.items.length}</span></button>` +
      g.items.map((it, k) => `<button type="button" class="item" data-path="${q(it.id)}" title="${q(it.title)}"><span class="num">${esc(num(it, k))}</span>` +
        `<span class="title">${title(it)}</span><span class="prog"></span></button>`).join("") + `</section>`).join("");
  $("#exercises").insertAdjacentHTML("beforeend", '<p id="noLessons" dir="ltr" hidden>No matching lessons</p>');
  $("#lessonSearch").addEventListener("input", filterLessons);
  $("#lessonSearch").addEventListener("keydown", e => {
    if (e.key === "Enter" && e.target.value.trim() && !e.isComposing) {
      $("#exercises .item:not([hidden])")?.click();
    }
  });
  for (const l of LESSONS) sideItem(l.path).querySelector(".prog").innerHTML = prog(l);
  showSide();
}
const sideItem = (path) => $(`#exercises .item[data-path="${CSS.escape(path)}"]`);
function filterLessons() {
  const normalize = s => s.toLowerCase().replace(/[۰-۹]/g, c => "۰۱۲۳۴۵۶۷۸۹".indexOf(c))
    .replace(/[٠-٩]/g, c => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).replace(/[-_]/g, " ");
  const query = normalize($("#lessonSearch").value.trim());
  const terms = query.split(/\s+/);
  const nav = $("#exercises");
  nav.classList.toggle("searching", !!query);
  let count = 0;
  for (const group of nav.querySelectorAll(".grp")) {
    let matches = 0;
    group.querySelector(".gh").disabled = !!query;
    const collection = group.querySelector(".gt").textContent;
    for (const it of group.querySelectorAll(".item")) {
      const title = normalize(it.title + " " + it.dataset.path + " " + collection);
      it.hidden = !terms.every(term => title.includes(term));
      if (!it.hidden) matches++;
    }
    group.hidden = !matches;
    count += matches;
  }
  $("#noLessons").hidden = !!count;
  nav.scrollTop = 0;
}
function showSide() {
  const drawer = S.focus || phone.matches;
  const on = LESSONS.length > 0 && (drawer ? sideOpen : S.side);
  document.body.classList.toggle("focus", S.focus);
  for (const b of document.querySelectorAll(".views button")) b.setAttribute("aria-pressed", (b.dataset.cmd === "focus") === S.focus);
  $("#exercises").hidden = !on;
  document.body.classList.toggle("side", on && !drawer);
  document.body.classList.toggle("side-small", on && !drawer && S.sideSmall);
  $("#sideBtn").classList.toggle("on", on);
  $("#sideBtn").setAttribute("aria-expanded", on);
  updateBackdrop();
  const b = $("#sideSize");
  if (b) {
    b.textContent = drawer ? "×" : S.sideSmall ? "«" : "»";
    b.title = drawer ? "Close lessons" : S.sideSmall ? "Expand the sidebar (E)" : "Shrink the sidebar (E)";
  }
  if (on) $("#exercises .cur")?.scrollIntoView({ block: "nearest" });
}
function sizeSide(small) {           // shrink to the strip of numbers, or expand
  S.sideSmall = small; save("sideSmall", small);
  F ? keepPlace(showSide) : showSide();
}
function setGroup(sec, open) {
  sec.classList.toggle("closed", !open);
  S.closed[sec.dataset.c] = !open; save("closed", S.closed);
}
function markSide(path) {            // the exercise you are in (its group opens), and how far you are in it
  const it = sideItem(path), l = LESSONS.find((x) => x.path === path);
  if (!it || !l) return;
  it.querySelector(".prog").innerHTML = prog(l);
  if (it.classList.contains("cur")) return;
  $("#exercises .cur")?.classList.remove("cur");
  it.classList.add("cur");
  if (it.parentElement.classList.contains("closed")) setGroup(it.parentElement, true);
  it.scrollIntoView({ block: "nearest" });
}
$("#exercises").onclick = (e) => {
  const b = e.target.closest("#sideSize");
  if (b) { b.blur(); if (sideOpen) closeDrawers(); else sizeSide(!S.sideSmall); return; }
  const gh = e.target.closest(".gh");
  if (gh) { setGroup(gh.parentElement, gh.parentElement.classList.contains("closed")); return; }
  const it = e.target.closest("[data-path]");
  if (!it) return;
  $("#help").close();
  $("#lessonSearch").blur();
  if ($("#lessonSearch").value) { $("#lessonSearch").value = ""; filterLessons(); }
  if (it.dataset.path !== F?.path) goLesson(it.dataset.path);
  if (sideOpen) { sideOpen = false; showSide(); }
};

/* ---------- the ⋯ sheet (every extra control and the auto-play settings) and the backdrop behind it ---------- */
function setMore(on) {
  document.body.classList.toggle("more", on);
  if (on) buildSettings();
  else if (document.activeElement?.closest?.("#more")) document.activeElement.blur();   // no hidden button keeps the next Space
  $("#moreBtn").classList.toggle("on", on);
  $("#moreBtn").setAttribute("aria-expanded", on);
  updateBackdrop();
}
function updateBackdrop() {          // catches a tap outside: the lesson is a frame, its taps do not reach this page
  $("#backdrop").hidden = !(document.body.classList.contains("more") || sideOpen);
}
function closeDrawers() {
  setMore(false);
  if (sideOpen) { sideOpen = false; showSide(); }
}
$("#backdrop").onclick = closeDrawers;
phone.addEventListener("change", () => {
  sideOpen = false;
  setMore(false);
  S.size = load("size", phone.matches ? 18 : 24);
  applyLook();
  F ? keepPlace(showSide) : showSide();
});

/* swipe the lesson sideways: right = next, left = previous (the way pages of a Persian text turn) */
function watchSwipes(win) {
  let x = 0, y = 0, t = 0;
  win.addEventListener("touchstart", (e) => {
    const p = e.touches[0];
    t = e.touches.length === 1 && !e.target.closest?.(".panel:has(.answer:not([hidden])), textarea, button, .say") ? performance.now() : 0;
    x = p.clientX; y = p.clientY;
  }, { passive: true });
  win.addEventListener("touchmove", (e) => {           // a sideways drag is ours: not the browser's "back", not a scroll
    if (!t || !e.cancelable) return;
    const p = e.touches[0], dx = Math.abs(p.clientX - x), dy = Math.abs(p.clientY - y);
    if (dx > 12 && dx > 1.5 * dy) e.preventDefault();
  }, { passive: false });
  win.addEventListener("touchend", (e) => {
    if (!t || performance.now() - t > 700) return;
    const p = e.changedTouches[0], dx = p.clientX - x, dy = p.clientY - y;
    t = 0;
    if (Math.abs(dx) < 70 || Math.abs(dx) < 2.5 * Math.abs(dy) || String(win.getSelection())) return;
    run(dx > 0 ? "step" : "prev");
  }, { passive: true });
}

// auto mode, touch: a tap on a sentence is "next" (the text fills a phone's screen), so a long press jumps to it
let holdUntil = 0;                   // a click that ends a long press does nothing
function watchHolds(win) {
  let timer = 0, x = 0, y = 0;
  const drop = () => { clearTimeout(timer); timer = 0; };
  win.addEventListener("touchstart", (e) => {
    drop();
    const sp = e.touches.length === 1 && auto && !overlayOpen() && e.target.closest?.(".s");
    if (!sp) return;
    x = e.touches[0].clientX; y = e.touches[0].clientY;
    timer = setTimeout(() => {
      timer = 0;
      if (!F || F.win !== win) return;
      holdUntil = performance.now() + 900;
      navigator.vibrate?.(15);
      open(F.spans.indexOf(sp));
    }, 500);
  }, { passive: true });
  win.addEventListener("touchmove", (e) => {
    const p = e.touches[0];
    if (timer && Math.hypot(p.clientX - x, p.clientY - y) > 10) drop();
  }, { passive: true });
  win.addEventListener("touchend", drop, { passive: true });
  win.addEventListener("touchcancel", drop, { passive: true });
  win.addEventListener("contextmenu", (e) => { if (auto && e.target.closest?.(".s")) e.preventDefault(); });
}

/* ---------- status: where am I, remembered place ---------- */
let statusQueued = false;
function changed() {                 // the engine opened, closed or revealed something
  if (statusQueued) return;
  statusQueued = true;
  requestAnimationFrame(() => {
    statusQueued = false;
    if (!F) return;
    const a = active(), n = F.spans.length;
    const sh = a >= 0 && shown();
    const moved = a !== lastActive || sh !== lastShown;
    if (moved) practiceLeft = 0;
    if (a !== lastActive) {
      // the answer of the sentence you left must not go on (or be read again) over the new one
      if (current || gapTimer || F.win.speechSynthesis?.speaking) { F.win.speechSynthesis?.cancel(); hush(); }
      stopFa();
      lastActive = a; quietReveal = false; prompted = false;
      resetReps(a);                  // a new sentence: all of its rounds
      maybeFa(a);                    // before restart(), so the think time waits for the voice
    } else if (sh && !lastShown) {   // the answer just opened: by a command, the engine's button or Enter
      if (!quietReveal) readAnswer();
      quietReveal = false;
    }
    lastShown = sh;
    if (moved && auto) { cutRead = false; restart(); }   // however it moved: the new step's full time
    if (a >= 0) {
      save("at." + F.path, { i: a, shown: sh });
      const reached = sh ? a + 1 : a;
      if (reached > load("reached." + F.path, 0)) save("reached." + F.path, reached);
    }
    markSide(F.path);
    const at = !n ? 0 : a >= 0 ? a + 1 : place().i + 1;
    const stepButton = $('#transport [data-cmd="step"]');
    stepButton.disabled = !n;
    $('#transport [data-cmd="again"]').disabled = a < 0;
    $('#transport [data-cmd="prev"]').disabled = a === 0;
    $("#auto").disabled = !n;
    $("#stepLabel").textContent = a < 0 && n ? "ادامهٔ تمرین" : !sh ? "نمایش پاسخ" :
      at === n ? "پایان تمرین" : "جملهٔ بعدی";
    const ted = F.path.match(/^teded\/(\d+)-/);
    const name = ted ? F.title.replace(/^.*?—\s*/, "") : F.title;
    const group = ted ? "TED-Ed · " + ted[1] : F.group;
    $("#where").innerHTML = `<b dir="auto">${esc(group)}</b><bdi class="part">${esc(name)}</bdi><span class="count">${at} / ${n}</span>`;
    $("#where").classList.toggle("ted", !!ted);
    $("#where").title = F.title;
    $("#progress div").style.width = (n ? 100 * at / n : 0) + "%";
  });
}

frame.addEventListener("load", () => {
  const win = frame.contentWindow, doc = win.document;
  let title;
  try { title = win.eval("TITLE"); } catch { bootDone(); toast("This page is not a drill"); return; }
  const path = new URLSearchParams(win.location.search).get("d") || "";
  F = { win, doc, title, path, group: LESSONS.find((l) => l.path === path)?.group || "",
    spans: [...doc.querySelectorAll("#passage .s")] };
  if (!F.spans.length && auto) setAuto(false);
  lastActive = -1; lastShown = false;
  const link = doc.createElement("link");
  link.rel = "stylesheet"; link.href = new URL("frame.css", location.href).href;
  doc.head.append(link);
  applyLook();
  applyTyping();
  applyReadingRates();
  win.setFocusView?.(S.focus);
  for (const [from, to] of [["#src", "#lessonSource"], ["#pdf", "#lessonPdf"]]) {
    const link = doc.querySelector(from);
    $(to).hidden = !link || link.hidden;
    if (!$(to).hidden) $(to).href = link.href;
  }
  $("#resources").hidden = $("#lessonSource").hidden && $("#lessonPdf").hidden;
  win.addEventListener("clipready", () => { if (document.body.classList.contains("more")) buildSettings(); });
  win.addEventListener("keydown", onKey, true);
  doc.addEventListener("click", onLessonClick);
  doc.addEventListener("click", (e) => {             // auto mode, touch: a tap on a sentence is "next", not a jump to it
    if (!e.isTrusted || !e.target.closest?.(".s")) return;
    if (performance.now() < holdUntil) { e.stopPropagation(); e.preventDefault(); return; }   // the end of a long press
    if (!auto || !(e.pointerType === "touch" || coarse.matches) || overlayOpen()) return;
    e.stopPropagation(); e.preventDefault();
    closeDrawers();
    run("step");
  }, true);
  watchHolds(win);
  doc.addEventListener("click", (e) => {             // the lesson's own 🔊 buttons read here too, at the speed set
    const say = e.target.closest(".say");
    if (!say || !e.isTrusted) return;
    if (say.classList.contains("fa-say")) {
      e.stopPropagation(); e.preventDefault(); say.blur();
      replayPersian();
      return;
    }
    if (!say.dataset.say) return;
    e.stopPropagation(); e.preventDefault(); say.blur();
    onLessonClick(e);
    win.speechSynthesis?.cancel();                   // the page's own reading, if any
    if (say.closest(".en-box")) replayEnglish();
    else if (say === speaking) hush(); else play(say);    // the one being read: a second press stops it
  }, true);
  new win.MutationObserver(changed).observe(doc.getElementById("passage"),
    { subtree: true, attributes: true, attributeFilter: ["class", "hidden"] });
  const go = () => {
    if (F?.win === win && active() < 0) openPlace();
    changed();
    // the cover lifts when the fonts are in and the engine has brought the sentence to the top
    const wait = (ms) => new Promise((r) => setTimeout(r, ms));
    Promise.all([Promise.race([doc.fonts?.ready, wait(1500)]), wait(350)])
      .then(() => { if (F?.win === win) bootDone(); });
  };
  link.onload = go; link.onerror = go;               // open the sentence once the page has its final size
  watchSwipes(win);
});

/* ---------- commands: keys and the bar buttons (data-cmd) all run these ---------- */
const COMMANDS = {
  step, prev, quiet, bookmark, star, anki, pause, again, replayEnglish, replayPersian,
  focus: () => setView(true),
  transcript: () => setView(false),
  switchView: () => setView(!S.focus),
  auto: () => (auto && !paused ? pause() : play_()),   // P and the bar button: play / pause
  autoOn: play_,
  faster: () => setThink(-1),
  slower: () => setThink(1),
  shorterWait: () => setAfter(-1),
  longerWait: () => setAfter(1),
  settings: () => setMore(!document.body.classList.contains("more")),
  bigger: () => stepSize(1), smaller: () => stepSize(-1),
  speakAnswers: () => {
    setReadAloud(!S.speak && S.readPersian, !S.speak && S.readEnglish);
    toast(S.speak ? "Reading aloud on" : "Reading aloud off");
  },
  theme: () => setTheme(THEMES[(THEMES.indexOf(S.theme) + 1) % THEMES.length]),
  fullscreen: () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen())
    .catch(() => toast("Fullscreen not allowed here")),
  more: () => setMore(!document.body.classList.contains("more")),
  side: () => {                      // E, ▤: expanded → shrunk → hidden → expanded; on a phone the drawer, open / closed
    if (phone.matches || S.focus) { sideOpen = !sideOpen; showSide(); return; }
    if (!S.side) { S.side = true; S.sideSmall = false; }
    else if (!S.sideSmall) S.sideSmall = true;
    else S.side = false;
    save("side", S.side); save("sideSmall", S.sideSmall);
    F ? keepPlace(showSide) : showSide();
    toast(!S.side ? "Sidebar hidden" : S.sideSmall ? "Sidebar shrunk" : "Sidebar expanded");
  },
  help: () => {
    const help = $("#help");
    if (help.open) help.close();
    else help.showModal();
  },
};
const NEEDS_LESSON = new Set(["step", "prev", "bookmark", "star", "anki", "again", "replayEnglish", "replayPersian", "auto"]);

// the sheet stays open while you change it by key or by its own buttons
const KEEPS_MORE = new Set(["more", "settings", "faster", "slower", "shorterWait", "longerWait", "speakAnswers",
  "auto", "autoOn", "pause", "quiet", "bigger", "smaller", "theme"]);
function run(cmd) {
  if (!KEEPS_MORE.has(cmd)) setMore(false);
  if (cmd !== "side" && sideOpen) { sideOpen = false; showSide(); }
  if (cmd !== "help") $("#help").close();
  if (NEEDS_LESSON.has(cmd) && !F) return;
  COMMANDS[cmd]();
  if (auto && MOVES.has(cmd)) restart();   // e.g. next: the same step, its full time again
  if (document.body.classList.contains("more")) buildSettings();
}

function onKey(e) {                  // keys pressed in the shell or in the lesson
  const box = e.target.matches?.("textarea, input, select");
  if (e.key === "Escape") {
    e.preventDefault();
    if (box) e.target.blur();
    if (overlayOpen()) { $("#help").close(); closeDrawers(); }
    else run("quiet");
    return;
  }
  if ($("#help").open) {
    if (e.key === "?") $("#help").close();
    return;
  }
  if ((e.key === "Enter" || e.key === " ") && e.target.closest?.("button, summary")) return;
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  // typing: only Space in an empty box means "next"; Enter and Shift+Enter stay with the engine
  if (box && !(e.key === " " && e.target.tagName === "TEXTAREA" && !e.target.value)) return;
  const cmd = e.key === " " ? (e.shiftKey ? "prev" : "step") : KEYS[e.key.length === 1 ? e.key.toLowerCase() : e.key];
  if (cmd) { e.preventDefault(); e.stopPropagation(); run(cmd); }
}

function onClick(e) {                // the bar
  const btn = e.target.closest("button");
  if (!btn) return;
  btn.blur();                        // a focused button would take the next Space instead of the page
  if (btn.dataset.cmd) run(btn.dataset.cmd);
}
function onLessonClick(e) {          // a sentence or a button of the engine
  // Only deliberate expansion holds Auto. A remembered open section never blocks a new sentence.
  const detail = e.target.closest("summary")?.parentElement;
  if (detail) {
    detail.classList.toggle("reviewing", !detail.open);
    if (e.detail) e.target.closest("summary").blur();
    if (detail.open) detail.querySelectorAll(".reviewing").forEach(d => d.classList.remove("reviewing"));
  }
  if (!e.isTrusted) return;          // our own presses of the engine's buttons (voice, keys) close nothing
  e.target.closest("button")?.blur();
  // touch: a tap anywhere that is not a sentence or a control is "next" (answer first, then the next sentence)
  const tapNext = (e.pointerType === "touch" || coarse.matches) && !overlayOpen() && !String(F.win.getSelection())
    && !e.target.closest(".panel:has(.answer:not([hidden])), .s, button, a, textarea, input, select, label, .say, .toc, .jump");
  if (tapNext) { run("step"); return; }
  closeDrawers(); $("#help").close();
}

/* ---------- the phone / PWA Back button: close an open panel, else leave the app ---------- */
function closeTopPanel() {
  if ($("#help").open) { $("#help").close(); return true; }
  if (sideOpen) { sideOpen = false; showSide(); return true; }
  if (document.body.classList.contains("more")) { setMore(false); return true; }
  return false;
}
function armBack() { history.pushState({ app: 1 }, "", location.href); }
window.addEventListener("popstate", () => {
  if (closeTopPanel()) { armBack(); return; }   // a panel closed: keep the next Back in the app
  history.back();                                // nothing open: leave (browser tab, or the PWA)
});

/* ---------- auto-play settings, in the ⋯ sheet (O) ---------- */
const SETTINGS = [
  { key: "typing", list: [false, true], label: "Typing box for your translation", say: (v) => v ? "On" : "Off" },
  { key: "think", list: THINKS, label: "Time to think before the answer", say: (v) => `${v} s` },
  { key: "perWord", list: PER_WORD, label: "Extra time to think, per English word", say: (v) => v ? `+${v} s` : "none" },
  { key: "times", list: TIMES, label: "Times the answer is read", say: (v) => `${v}×` },
  { key: "practice", list: AFTERS, label: "Pronunciation pause after English", say: v => v ? `${v} s` : "Off" },
  { key: "after", list: AFTERS, label: "Wait after the answer, then next", say: (v) => `${v} s` },
  { key: "reps", list: REPS, label: "Repeat each sentence (Persian, then English)", say: (v) => v ? `+${v}×` : "Off" },
  { key: "persianRate", list: RATES, label: "Persian reading speed", say: (v) => `${v}×` },
  { key: "rate", list: RATES, label: "English reading speed", say: (v) => `${v}×` },
];
function buildSettings() {
  const n = F && active() >= 0 ? enWords() : 0;
  const think = Math.round((S.think + S.perWord * n) * 10) / 10;
  $("#readPersian").checked = S.speak && S.readPersian;
  $("#readEnglish").checked = S.speak && S.readEnglish;
  $("#typingSetting").checked = S.typing;
  $("#rate").value = S.rate;
  $("#persianRate").value = S.persianRate;
  $("#setList").innerHTML = SETTINGS.filter(s => s.key !== "typing" && s.list !== RATES).map((s) => {
    const i = s.list.indexOf(S[s.key]);
    return `<div class="row"><span>${esc(s.label)}</span>` +
      `<button data-set="${s.key}" data-d="-1" aria-label="Decrease ${esc(s.label)}"${i === 0 ? " disabled" : ""}>−</button>` +
      `<b>${esc(s.say(S[s.key]))}</b>` +
      `<button data-set="${s.key}" data-d="1" aria-label="Increase ${esc(s.label)}"${i === s.list.length - 1 ? " disabled" : ""}>+</button></div>`;
  }).join("");
  const hasClip = F?.win.hasFa?.(active());
  $("#setTryPersian").hidden = !hasClip;
  $("#setFlow").textContent = `This sentence (${n} words): ` + (S.speak && S.readPersian && hasClip ? "Persian clip → " : "") +
    `${think} s to think → answer ` +
    (S.speak && S.readEnglish ? `read aloud ${S.times > 1 ? S.times + " times" : "once"}` : "shown") +
    (S.speak && S.readEnglish && S.practice ? ` → ${S.practice} s to say it aloud` : "") +
    ` → ${S.after} s → ` +
    (S.reps > 0 ? `the same sentence ${S.reps} more time${S.reps > 1 ? "s" : ""}, then next.` : "next sentence.") +
    (S.speak ? "" : " (Nothing is read aloud.)");
}
function changeSetting(key, d) {
  const s = SETTINGS.find((x) => x.key === key);
  const i = s.list.indexOf(S[key]);
  S[key] = s.list[Math.max(0, Math.min(s.list.length - 1, (i < 0 ? s.list.indexOf(DEFAULTS[key]) : i) + d))];
  save(key, S[key]);
  if (key === "typing") applyTyping();
  if (key === "practice" && practiceLeft) practiceLeft = S.practice * 1000;
  if (key === "reps" && repLeft > S.reps) repLeft = S.reps;   // fewer rounds from now on, never more
  if (auto && F && (key === "think" || key === "perWord" ? !shown() : key === "after" && shown())) restart();
  buildSettings();
}
for (const select of document.querySelectorAll("#voiceSettings select")) {
  for (const rate of RATES) select.add(new Option(rate + "×", rate));
}
$("#voiceSettings").addEventListener("change", e => {
  if (e.target.matches("select")) {
    const key = e.target.id;
    S[key] = Number(e.target.value);
    save(key, S[key]);
    applyReadingRates();
    return;
  }
  setReadAloud($("#readPersian").checked, $("#readEnglish").checked);
  buildSettings();
});
$("#typingSetting").addEventListener("change", e => changeSetting("typing", e.target.checked ? 1 : -1));
$("#more").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  b.blur();
  if (b.dataset.set) changeSetting(b.dataset.set, +b.dataset.d);
  else if (b.id === "setDefaults") {
    for (const [k, v] of Object.entries(DEFAULTS)) { S[k] = v; save(k, v); }
    practiceLeft = 0;
    applyLook(); applyTyping(); applyReadingRates();
    if (auto && F) restart();
    buildSettings();
    toast("Settings back to the defaults");
  } else if (b.id === "setTryPersian") {
    hush();
    F?.win.playFa?.(active());
  } else if (b.id === "setTry") play(b, true, 1);   // its own sample sentence: never the hidden answer
});

let toastTimer = 0;
function toast(msg, ms = 1800) {
  const t = $("#toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), ms);
}

/* ---------- the loading cover: up until the exercise is at the saved place, in the saved look ---------- */
let bootTimer = 0;
function boot(msg) {
  $("#bootMsg").textContent = msg;
  $("#boot").classList.remove("done");
  clearTimeout(bootTimer); bootTimer = setTimeout(bootDone, 15000);   // never stuck behind it
}
function bootDone() {
  const b = $("#boot");
  clearTimeout(bootTimer);
  if (b.classList.contains("done")) return;
  b.classList.add("done");
  setTimeout(() => { if (b.classList.contains("done")) b.classList.remove("first"); }, 250);   // from now on: the frame only
}

/* ---------- keep the screen on ---------- */
let wakeLock = null;
async function keepAwake() {
  if (document.visibilityState !== "visible" || wakeLock) return;
  try {
    wakeLock = await navigator.wakeLock.request("screen");
    wakeLock.addEventListener("release", () => { wakeLock = null; });
  } catch { /* not allowed here */ }
}

/* ---------- progress handed over from another port (export.html on the old address) ---------- */
function importFromHash() {
  const m = location.hash.match(/^#lhf-import=(.*)$/);
  if (!m) return false;
  let n = 0;
  try {
    for (const [k, v] of Object.entries(JSON.parse(decodeURIComponent(m[1])))) {
      if (k.startsWith("lhf.") && typeof v === "string") { localStorage.setItem(k, v); n++; }
    }
  } catch { /* a broken link: keep what is here */ }
  history.replaceState(null, "", location.pathname);
  console.info("[import]", n, "saved settings and places");
  location.reload();                 // start again with the imported settings and places
  return true;
}

/* ---------- once: your places from the lingemy-exercise view (same browser, same address) ---------- */
function moveOldPlaces() {
  if (load("moved", false)) return;
  save("moved", true);
  const words = LESSONS.filter((l) => l.path.startsWith("ielts-words/"));
  const keep = (l, p) => {            // p: { i, shown } inside lesson l
    if (!l || !p || load("at." + l.path, null)) return;
    save("at." + l.path, { i: Math.min(p.i, l.units - 1), shown: !!p.shown });
    save("reached." + l.path, Math.max(load("reached." + l.path, 0), Math.min(l.units, p.shown ? p.i + 1 : p.i)));
  };
  for (const l of words) {            // the single lesson pages: /texts/02-Siblings.html
    const old = "/texts/" + l.path.split("/")[1] + ".html";
    keep(l, load("at." + old, null));
    const r = load("reached." + old, 0);
    if (r > load("reached." + l.path, 0)) save("reached." + l.path, Math.min(r, l.units));
  }
  const merged = "/merged/all-lessons.html";   // all lessons in one page: a place per lesson, in the same order
  for (const [ti, p] of Object.entries(load("ex." + merged, {}))) keep(words[ti], p);
  let at = load("at." + merged, null)?.i, last = load("last", "");
  if (last === merged && at != null) {
    for (const l of words) { if (at < l.units) { S.last = l.path; break; } at -= l.units; }
  } else if (last.startsWith("/texts/")) S.last = "ielts-words/" + last.slice(7, -5);
  save("last", S.last);
}

/* ---------- offline: sw.js keeps the view and every exercise on this device (https or localhost only) ---------- */
function keepOffline() {
  const sw = navigator.serviceWorker;
  if (!sw) return;
  navigator.storage?.persist?.().catch(() => {});      // ask the browser not to clear it when space runs low
  sw.addEventListener("message", (e) => {
    const r = e.data;
    if (!r || r.total == null) return;
    console.info("[offline]", r.cached, "of", r.total, "exercises cached", r.failed ? `(${r.failed} failed)` : "");
    if (!r.failed && !load("offline", false)) { save("offline", true); toast(`Offline ready ✓ ${r.total} exercises saved`, 4000); }
  });
  sw.register("sw.js").then(() => sw.ready).then((reg) => {
    reg.active?.postMessage({ cacheAll: LESSONS.map((l) => `../data/${l.path}.js`) });
  }).catch((err) => console.warn("[offline] no service worker:", err));
}

/* ---------- start ---------- */
async function init() {
  if (importFromHash()) return;
  boot("Loading exercises…");
  if (!THEMES.includes(S.theme)) S.theme = "light";
  for (const s of SETTINGS) if (!s.list.includes(S[s.key])) S[s.key] = DEFAULTS[s.key];   // a stored value no longer offered
  applyLook();
  // what this device cannot do is not offered: fullscreen (iPhone), + Anki away from the laptop
  if (!document.fullscreenEnabled) $('[data-cmd="fullscreen"]').hidden = true;
  if (!CAN_ANKI) $('#more [data-cmd="anki"]').closest('.group').hidden = true;
  showSide();
  showClock();
  document.addEventListener("keydown", onKey, true);
  document.addEventListener("click", onClick);
  document.addEventListener("visibilitychange", keepAwake);
  keepAwake();
  if (TTS) { pickVoice(); TTS.addEventListener?.("voiceschanged", pickVoice); }

  try { GROUPS = await (await fetch("../data/index.json")).json(); }
  catch { bootDone(); toast("Start it with: python3 serve.py", 10000); return; }
  GROUPS.unshift({ id: "starred", title: "⭐ ستاره‌دار", items: [{ id: STARRED, title: "جمله‌های ستاره‌دار", units: Stars.list().length }] });
  LESSONS = GROUPS.flatMap((g) => g.items.map((it) => ({ path: it.id, title: it.title, units: it.units, group: g.title })));
  keepOffline();
  moveOldPlaces();
  buildSide();
  const want = decodeURIComponent(location.hash.slice(1));
  const first = LESSONS.some((l) => l.path === want) ? want : S.last;
  // the stars of the other devices: wait for them a moment when the starred exercise opens first
  window.addEventListener("stars", starCount);
  window.addEventListener("storage", (e) => { if (e.key === "lhf.stars") starCount(); });
  const synced = Stars.sync();
  if (first === STARRED) await Promise.race([synced, new Promise((r) => setTimeout(r, 1500))]);
  goLesson(first);
  armBack();                         // the first Back closes a panel instead of leaving the app
}

init();
