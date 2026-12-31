# The hands-free view

Every exercise in `data/` on one page, for studying on a laptop monitor a little way off or on a phone: a
sidebar of all exercises, big text, themes, keys, an auto mode, touch and your place
remembered. An exercise is only a data file; it runs in this view on the one shared engine, `drill.html`.

**Start:** `python3 serve.py` serves the project on http://127.0.0.1:8080 and opens the view in a Chrome app
window. It continues the last exercise at the sentence you were on. (Port 8765 is left free for AnkiConnect,
which the +Anki button uses.)

**Keys:** Space/Enter/→/N next (answer first, then the next sentence) · Shift+Space/←/B previous ·
P auto mode play / pause · = / − less / more time to think · ; / ' shorter / longer wait after the answer ·
O the ⋯ sheet (settings) · C bookmark · X (or \*) star · \+ Anki · . / , text size · V read aloud
on / off · E or L sidebar · T theme · F fullscreen · ? help · Esc stop (auto off) / close.
↑ ↓ PageUp PageDown scroll a long answer.

**Reading aloud:** Open **⋯ → Read aloud** to choose **Persian prompt** and **English answer** independently.
The Persian clip plays when a sentence opens. English plays when you reveal its answer by touch, keyboard,
or Auto. The speaker button in the top bar (or **V**) mutes and restores your selection.
The lesson’s individual speaker buttons play a clip or pronunciation on demand. Going back to a sentence, or
reopening your place, does not read it again. Chrome lets a page speak only after one click or key press, so
after starting, click once anywhere. The voice is the same one the lesson pages use. If it doesn't start (for
example a Google network voice while offline), it is tried again with a local voice.

**Auto mode** (P, ▶ Auto): opens a sentence and, with Persian enabled, plays its clip first (see “Persian
voice clips”) while the countdown waits, waits the think time (10 s), opens the answer and reads it aloud if English is enabled, waits a little (3 s), then goes to the next sentence. **Repeat each sentence** (⋯, Off / +1…+5) plays
extra full rounds before it moves on: one round is
Persian → think → English → wait, and the whole round starts again, not each half on its own; the answer is hidden
again at the start of every round. On a phone, the timer has its own strip above the bottom controls. On a laptop, the clock at the bottom right shows the step and its seconds: 💭 think, 🔊 reading, ⏭ the wait
after. The countdown only runs in quiet time: it waits while something is read aloud, while a panel (the ⋯
sheet, lessons, help) is open and while you type in the typing box. Any move (next, previous, a
click on a sentence) starts the time of the new step afresh, and going to another sentence stops the reading of
the old one.
P pauses it where it is; P again goes on, and an answer cut off by the pause is read again. Esc (or ■) turns auto
mode off. = / − change the think time, ; / ' the wait after the answer.

**Settings** open with **⋯** or **O**. Choose the two voices under **Read aloud**. Expand **Auto playback**
to adjust think time, extra time per English word, how many times to read the answer (1–3), the wait after
the answer and extra rounds of each sentence (Off or +1…+5).

**Reading speeds** are separate under **⋯ → Auto playback**. Persian starts at 1× (the original recording).
English keeps your saved speed and defaults to 0.75×. Both controls range from 0.5× to 1.2× and apply to
Auto and the lesson’s 🔊 buttons. **Try Persian** plays the current prompt when a clip is available.
**Try English** reads a sample sentence so the answer stays hidden. This browser remembers both speeds.
**Defaults** resets both speeds along with the other playback settings and the translation box.

**Persian voice clips:** a sentence whose Persian already has a clip shows a 🔊 beside it; a sentence without
one shows nothing. Every new TED-Ed lesson uses [Google AI Studio with Tavi](../persian-tts/README.md).
The app plays the prepared sentence clips. If a clip is missing, Persian playback skips that prompt.
A clip is kept as `audio/<collection>/<exercise>/<sha1(fa)>.m4a`, named by the Persian text rather than the
sentence number, so reordering an exercise never plays the wrong voice and an edited sentence needs a new clip.
Audio stays outside Git. Copy the verified clips to the server with rsync when deploying.
The `?v=<mtime>` on the URL makes the browser fetch a replaced clip again.

With **Persian prompt** enabled, the countdown waits for the clip. Both voices default to on.
A fresh browser session needs a click or key press before it can play sound.

**⭐ Starred sentences** (the Anki deck, in the app): ☆ under any sentence (or **X**) stars it, and
a small ★ marks it in its exercise. Every starred sentence is in **⭐ ستاره‌دار → جمله‌های ستاره‌دار**, first in
the sidebar: one exercise, drilled like any other (auto mode, keys, your place), in the order you
starred them, each run under the title of the exercise it came from. It keeps a copy of the sentence with its
words and grammar rows, so an edited data file does not change it. Taking the star away there dims the sentence;
it is gone the next time the exercise opens. The stars are kept on the server (`state/stars.json`, not in git),
so a star on the phone shows on the laptop too. Starred offline, it shows at once and reaches the server on the
next start or when the network is back.

**Sidebar** (☰, **E** or **L**): every exercise, grouped by collection (starred sentences, IELTS Up Words, summaries, TED-Ed,
grammar passages, grammar structures). A group opens and closes with a click on its name; the group you are in
opens by itself. Each exercise shows your place in it, or ✓ once you have seen its last answer. Click one to
switch to it, at your place in it. The » / « button at its top shrinks it to a narrow strip of numbers and
expands it again; E goes expanded → shrunk → hidden. Auto mode never goes on into the next exercise: it turns itself off at the end of the one you
are in, and P on a finished exercise starts it again from the top.

**On a phone or a narrow window:** `python3 serve.py --lan` also serves it to devices on the same Wi-Fi
and prints the address to open on the phone (without `--lan` only the laptop can reach it). The layout follows
the width:
- at every width the top bar keeps ☰, the title, the **speaker** and **⋯**; the transport (◀ ▶, Auto, ■) is in the
  bar too on a laptop and at the bottom on a phone. The ⋯ sheet holds every other control and all the
  auto-play settings (+Anki, text size, theme, help), so nothing needs a keyboard;
- up to 700px (phone): Reveal / Next and Auto sit at the bottom. Stop appears while Auto is running or paused. The sidebar becomes a drawer that
  ☰ opens over the lesson (tap an exercise and it closes), the ⋯ sheet opens over the lesson, help fills the
  screen, and the text starts at 18px. Swiping the lesson sideways moves too: right = next (answer first), left = previous.
- the main phone button reads **نمایش پاسخ** until the answer opens, then **جملهٔ بعدی**. The English and pronunciation
  appear first. Tap a Persian heading for vocabulary or grammar. Open headings are remembered across sentences and visits.
- **the sentence, its answer and واژه‌ها fit one screen**: after the answer opens the phone layout measures the active
  Persian sentence, the English line and the open vocabulary box, and scales them so all three are on screen at once —
  the box is squeezed first (down to 0.7×, the sentence untouched), and only if that is not enough does the whole unit
  shrink together (down to 0.5×, then the box again to 0.35×). A word's example sentence (the orange line) is folded
  behind a tap on the word (▾), so the list starts short and refits when you open one. Nothing changes at laptop width.
- on a touch screen, tap the lesson background to reveal the answer or advance. The answer itself is for reading,
  scrolling, selecting text and opening notes. Tapping a Persian sentence jumps to it.
- **while auto mode is on**, a tap on a sentence is "next" as well (on a phone the text fills the screen), and the
  answer panel and its controls keep their usual interactions. To jump to a
  sentence then, press and hold it for half a second.
- **Back** (the phone / PWA button): closes an open panel first — help, the sidebar drawer, the ⋯ sheet
  (settings) — and leaves the app only when nothing is open. It does not move between sentences.

What a device cannot do is not shown on it. Opened from another device over plain http (`http://<laptop-ip>`
or `http://91.107.186.193:8080`): no **+ Anki**, in the
⋯ sheet or in the lesson (AnkiConnect listens on the laptop's own 127.0.0.1:8765), and no ⛶ where the browser has
no fullscreen (iPhone). The screen is not kept awake there either (that needs https too).

Your place in every exercise (the sentence, and whether its answer was open), the furthest sentence reached
(shown in the sidebar), text size, theme, the auto-play settings and the typing box are remembered
in this browser. The screen is kept awake while the view is open.

## Install and offline

Open **https://91-107-186-193.sslip.io/app/** (the address must be https, or localhost, for any of this). Install it
with Chrome's install icon in the address bar, or "Add to Home screen" / "Install app" in the phone browser's
menu; it then opens in its own window from an icon.

On the first visit `sw.js` (the service worker) saves the view, the fonts and **every exercise** on the device
(about 15 MB) and shows "Offline ready ✓" once. After that it opens and works with no network, at your last
exercise and sentence. When online, everything is still fetched fresh (an edited or new exercise shows on the
next reload) and the saved copy is refreshed; the saved copy is used only when the network is gone or slower than
3 s. New exercises are saved on the next start.

The browser saves progress separately for each address. If you can still open the previous site,
open `/app/export.html?to=https://91-107-186-193.sslip.io/app/` on that site in the same browser
to transfer saved places and settings. Server-side starred sentences are shared across addresses.

## How it is built

- `sw.js` + `manifest.webmanifest` + `icons/` make it an installable, offline app (see "Install and offline").
  `sw.js` answers the fetches of `/data/` too; `hands.js` (`keepOffline`) registers it and asks it to cache every
  exercise in `data/index.json`.
- `stars.js` is the ⭐ store, loaded by the view and the engine: a copy of the list in `localStorage`
  (`lhf.stars`) and the changes not yet sent (`lhf.starQueue`), sent as add / remove ops to `/api/stars`.
  `serve.py` keeps the list in `state/stars.json`. `drill.html?d=starred/all` builds the starred exercise from
  that copy, not from a data file; the view adds it to the sidebar itself (it is not in `data/index.json`).
- `../serve.py` serves `app/` and `data/` only (not sources, scripts or `.env`), plus `/api/stars`. `data/index.json`, the list of
  collections and exercises with their titles and number of sentences, is rebuilt from the data files on every
  request, so a new exercise appears on its own.
- `drill.html` is the engine: `drill.html?d=<collection>/<id>` loads `data/<collection>/<id>.js` and shows it
  sentence by sentence (answer panel, speaker buttons, IPA, bookmark, + Anki; vocabulary rows and grammar rows).
  Every sentence box can have a typing box for your own English translation before the answer shows; it is
  never checked, stays until you move on, and never takes the keyboard by itself (⋯ turns it off).
  Fonts come from `fonts/`, not from the network.
- `index.html`, `hands.js`, `hands.css` are the view. The exercise runs in a frame from the same address, and
  `hands.js` adds `frame.css` to it (size, full width, themes) and drives the engine through
  its own elements: `span.s`, `.reveal`, `.say`, `.cp-btn`, `.anki-btn`.
- A loading cover (`#boot`) is up from the first paint, already in the saved theme, until the exercise stands at
  your place in the saved size and look; on a switch of exercise it covers only the lesson frame.
