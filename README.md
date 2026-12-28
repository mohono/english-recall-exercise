# english-recall-exercise

One home for the Persian → English active-recall drills: you read a Persian sentence, say or write the
English, then reveal the original with its words or its grammar explanation.

```
python3 serve.py            # http://127.0.0.1:8080, opens the view
python3 serve.py --lan      # also for a phone on the same Wi-Fi
```

Online at **https://91-107-173-6.sslip.io/app/** (open to anyone; Caddy on the server gives it https and
proxies to serve.py on port 8080). It installs as an app (PWA) and works offline: see "Install and offline" in
`app/README.md`. The old http://91.107.173.6:8080/app/ still answers. After committing, `scripts/deploy.sh`
pushes to GitHub and updates the server.

| Collection | In `data/` | Source | Skill that adds to it |
|---|---|---|---|
| واژگان — IELTS Up Words (80 lessons) | `ielts-words/` | `sources/ielts-words/lessons/*.pdf` | `ielts-vocab-drill` |
| واژگان — خلاصه‌ها (5) | `ielts-summaries/` | made from Anki cards | none |
| TED-Ed | `teded/` | transcripts via supadata.ai, `sources/teded/` | `teded-vocab-drill` |
| گرامر — متن‌ها (5 courses × 10 texts) | `grammar-passages/` | written per session, `sources/grammar/` | `ielts-passage-drill` |
| گرامر — ساختارها (37 structures × 10) | `grammar-daily/` | the old daily pool | none |
| صدای فارسی (clips) | `audio/` | made with `scripts/fa-voices.py` | none |

## How it fits together

- **⭐ Starred sentences**: star any sentence and drill all of them as one exercise, first in the sidebar. The list
  is kept on the server in `state/stars.json` (not in git), shared by every device. See `app/README.md`.
- **`app/`** is the view and the one shared engine. See `app/README.md` for keys, voice, auto mode, phone use.
- **`data/<collection>/<id>.js`** is one exercise: `DRILL({ "title", "storeKey", "source"?, "pdf"?, "items": [ … ] });`
  with plain JSON inside. A unit has `fa`, `en` and optionally `ipa`, `newPara`, `section`, `words`, `note`
  (vocabulary) and `skeleton`, `why`, `whyKey`, `trap`, `misses`, `alt`, `rule` (grammar). There is no HTML,
  CSS or JS in an exercise. `data/collections.json` names the collections and sets their order;
  `data/index.json` is generated.
- **Persian voice clips** live in `audio/<collection>/<exercise>/<sha1(fa)>.m4a` (not in git). A lesson plays one
  with the 🔊 beside the Persian, and Auto plays it before the think time when **Persian prompt** is enabled.
  **English answer** controls reading the revealed answer independently. Both switches are under **⋯ → Read aloud**.
  `scripts/fa-voices.py --drill <collection>/<id>` fills a whole exercise at once with one of the six Persian
  Piper voices of eboo's free text-to-speech page (no API key; models are cached in `~/.cache/eboo-tts/`).
  There is no upload button; copy the clips to the server with rsync.
- **Persian recordings in Google AI Studio** use [the TED-Ed scripts and voice directions](persian-tts/README.md).
  Save each WAV beside its text file. Run `python3 scripts/fa-studio.py --check` to verify the prompt order
  and clip names against the lessons.
- **TED-Ed offline companions**: `scripts/tedvid.py all teded/<id>` makes a 720p MP4 with the exercise's own
  Persian sentences as an embedded subtitle track (plus a `.fa.srt` sidecar) in `videos/teded/` — not in git —
  and a one-page bilingual en/fa sentence PDF in `data/teded/pdf/` (in git; the exercise page links it,
  label «متن دو زبانه (PDF) ⬇»).
- **`scripts/drill.py`** `build` turns the block a skill writes into a data file, `check` validates one (for
  TED-Ed also against the transcript), `check --all` validates everything, `index` rebuilds the index.
  **`scripts/add_ipa.py`** adds American IPA. **`scripts/fetch.py`** picks the next TED-Ed video and fetches
  its transcript (`SUPADATA_API_KEY` in `.env`, never committed).
- **`docs/`** says how to ask for each kind of new exercise ([docs/README.md](docs/README.md)) and lists the
  working rules ([docs/rules.md](docs/rules.md)).
- **`.claude/skills/`** hold the three skills. Their content rules are the ones from the old projects; they
  write data files here.

The exercises were imported once with `scripts/import.py` from `lingemy-exercise`, `teded-exercise` and
`grammar-exercise`, which are left as they were. Do not run the import again after editing exercises here: it
overwrites them. The audio / video tools and the Anki summary tool are still in `lingemy-exercise/tools`.

Not in git: `.env`, `scripts/.venv/` and `scripts/.nltk_data/`
(for `add_ipa.py`; setup is in its docstring), and `audio/` (the Persian voice clips — the server's copy).
