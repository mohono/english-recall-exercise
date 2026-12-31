# The hands-free view

Every exercise in `data/` on one page, for studying on a laptop monitor a little way off or on a phone: a
sidebar of all exercises, big text, themes, keys, an auto mode, touch and your place
remembered. An exercise is only a data file; it runs in this view on the one shared engine, `drill.html`.

**Start:** `python3 serve.py` serves the project on http://127.0.0.1:8080 and opens the view in a Chrome app
window. It continues the last exercise at the sentence you were on. (Port 8765 is left free for AnkiConnect,
which the +Anki button uses.)

## Practicing a sentence

**Focus** shows one sentence at a time. **Transcript** shows the full passage with the current sentence
highlighted. Switch with **M**, the desktop view buttons or **⋯** on a phone. Your sentence, answer,
draft and playback stay in place. Your browser remembers the view. The source and PDF links are in **⋯**
when available, and at the end of the transcript.

Say the English translation, then press **Space** or **نمایش پاسخ** to reveal the original. Press again to
advance. **Again** (**R**) hides the answer, clears the current attempt and restarts the same sentence,
including the Persian prompt if enabled. Auto keeps its repeat count. If it was paused, it stays paused.

For writing practice enable **⋯ → Translation box**. It starts off unless you previously saved a preference.
After you reveal the answer, your attempt appears directly above the original for comparison. The app
doesn't grade or save the text.

Inside the answer box, **واژه‌ها** lists each English word and its Persian meaning. Open a word for the
definition, pronunciation and examples. Use its speaker for the word alone. **IPA** toggles the sentence
pronunciation. Long lists scroll at the selected size. Open vocabulary and grammar headings are remembered.

| Keys | Action |
|---|---|
| Space, Enter, →, N | Reveal, then advance |
| Shift+Space, ←, B | Previous sentence with the answer open |
| R | Try this sentence again |
| 1, 2 | Replay Persian, replay English once the answer is visible |
| M | Switch between Focus and Transcript |
| P, Esc | Play or pause Auto, stop playback or close a panel |
| =, − | Less or more time to think |
| ; and ' | Shorter or longer wait after the answer |
| O, V | Settings, mute or restore the selected voices |
| E, L | Lessons |
| C, X or *, + | Bookmark, star, add to Anki |
| . and , | Increase or decrease text size |
| T, F, ? | Theme, fullscreen, help |

**Reading aloud:** Open **⋯ → Read aloud** to choose **Persian prompt** and **English answer** independently.
The Persian clip plays when a sentence opens. English plays when you reveal its answer by touch, keyboard,
or Auto. The speaker button in the top bar (or **V**) mutes and restores your selection.
Press **1** to replay Persian. Tap **EN** to replay the answer or a word’s speaker to hear that word.
Going back to a sentence or reopening your place does not read it again.
Chrome lets a page speak only after one click or key press, so
after starting, click once anywhere. The voice is the same one the lesson pages use. If it doesn't start (for
example a Google network voice while offline), it is tried again with a local voice.

**Auto mode** (**P** or **▶ Auto**) shows the current phase above the playback controls.
A default round plays a Persian clip when available, gives you 10 seconds to think, reveals and reads the
English answer, gives you 2 seconds to say it aloud and waits 3 seconds before the next sentence.
The pronunciation pause starts only after the final English reading finishes. Set it to **Off** to skip it.
The wait after the answer is independent and also applies when reading is muted.

The timer waits while audio plays, while you type and while settings, help or the lesson drawer are open.
Opening a word, IPA or a note holds the timer until you close it or move on. Headings restored from a
previous sentence do not hold the timer. **P** pauses the Persian recording and resumes from that point.
An interrupted English answer starts again. **Esc** or **■** stops Auto.

**⋯ → Auto playback** controls think time, extra seconds per English word, answer readings (1–3),
pronunciation pause, wait after the answer, and extra rounds (Off or +1…+5). Each extra round hides
the answer and starts again from the Persian prompt.

**Reading speeds** are separate under **⋯ → Read aloud**. Persian starts at 1× (the original recording).
English keeps your saved speed and defaults to 0.75×. Both controls range from 0.5× to 1.2× and apply to
Auto and the lesson’s speaker buttons. **Try Persian** plays the current prompt when a clip is available.
**Try English** reads a sample sentence so the answer stays hidden. This browser remembers both speeds.
**Restore defaults** resets the speeds, voice selections, playback settings and translation box.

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
words and grammar rows, so an edited data file does not change it. For TED-Ed, it looks up the original
lesson’s audio using the saved Persian text. Taking the star away there dims the sentence;
it is gone the next time the exercise opens. The stars are kept on the server (`state/stars.json`, not in git),
so a star on the phone shows on the laptop too. Starred offline, it shows at once and reaches the server on the
next start or when the network is back.

**Lessons** (☰, **E** or **L**) can be searched by title or number, including Persian digits.
Enter selects the first match. In Focus and on phones, the lesson drawer closes when you select an exercise.
In desktop Transcript, **E** cycles between the expanded sidebar, a narrow strip of numbers and hidden.
Each exercise shows your place, or ✓ once you have seen its last answer. Auto stops at the end of an
exercise. Pressing **P** on a finished lesson starts from the top.

**Phone controls** keep Again, Reveal / Next and Auto at the bottom. Stop appears when Auto is running
or paused. Swipe right to advance and left to go back, or tap the lesson background to advance.
In Transcript, tap a Persian sentence to jump to it. While Auto is on, press and hold to jump instead.
The phone’s Back button closes open panels before leaving the app.

Run `python3 serve.py --lan` to open the app on another device on the same Wi-Fi. Use the printed
address for text practice. Persian audio needs HTTPS or localhost.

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

## Checking the playback controls

With Playwright and its Chromium browser installed, run `node scripts/test_playback.cjs` from the
project root. The test serves local app files inside the browser and simulates audio, exercises and stars.
It uses no personal progress or recordings.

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
