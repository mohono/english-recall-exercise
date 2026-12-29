# Working rules

Decisions made with the user while building these drills. They apply to every skill and every change here.

## Content

- **Hints never reveal the answer.** A grey `<c>(…)</c>` hint in a Persian sentence may only say what *not* to
  use (`نه <en>pain</en>`) or give neutral context. It never names the target word, its word family, its first
  letter or anything pointing at it ("با <en>about</en>", "اسمِ هم‌خانوادهٔ …" are forbidden). Explanations
  that give the answer away go in `note`, which shows only after the answer.
  *Why:* «توی راهنما نباید خبری از کلمه‌ای که باید توی جمله انگلیسی گفته بشه باشه… چیزی که باید باهاش گفته
  بشه رو من باید حدس بزنم» (2026-10-05). The drill is active recall.
- **Full table coverage (IELTS Up Words).** Every word in both tables of a lesson, every item of the "other
  structures" column and every Speaking-Tip-only word is the answer to at least one unit, using invented
  sentences in «تمرین تکمیلی» where the main text lacks it. Nothing is skipped.
  *Why:* the PDFs are not read any more; anything left out of the drill is never learned.
- **One exercise per session**, and **a sample before bulk**: when many exercises or files of one kind are to
  be generated, make one and wait for approval before the rest.

## Reading aloud

Keep narration English-only for exercises outside TED-Ed. New TED-Ed exercises follow Step 12 below.

## New TED-Ed exercises

- **Step 12 applies to every new video from 071 onward**, including individual links and each video
  in a batch. Follow the [TED-Ed skill](../.claude/skills/teded-vocab-drill/SKILL.md). Review requests
  for existing exercises leave their cards and recordings alone unless the user asks for changes.
- Give each video its own Anki subdeck. Reuse headwords already covered anywhere under `IELTS Vocab`.
  Each new card needs two original examples in the video's sense, both with natural Persian translations.
  Verify that Anki reports zero outstanding words.
- Use **Google AI Studio with Tavi** for every Persian prompt. Follow the [recording guide](../persian-tts/README.md)
  and the pronunciation conventions in `persian-tts/teded/`. Check each recording, split it into ordered
  clips and verify that every prompt has playable audio. If Tavi is unavailable, keep the recording
  pending and resume with the same voice. Never substitute another voice or speech service.
- Report the number of new and previously covered words and the number of verified clips out of all
  prompts. If either output is incomplete, report what remains for that lesson and resume it by number.

## Structure

- This project replaced `lingemy-exercise`, `teded-exercise` and `grammar-exercise` on 2026-11-11. Those are
  archives now; new exercises go here.
- An exercise is a data file in `data/`; the engine is `app/drill.html` and is shared. There are no per-lesson
  HTML files and no templates to keep in sync.
- `scripts/import.py` re-imports from the old projects and **overwrites** `data/`. Never run it after
  exercises were edited here.
- The Anki summary tool stayed in `lingemy-exercise/tools`.
- `scripts/tedvid.py` builds the offline TED-Ed companions: a 720p MP4 with the exercise's own Persian
  sentences embedded as a soft-subtitle track, plus its `.fa.srt` sidecar, in `videos/teded/` — never in
  git — and a **single-page** bilingual en/fa sentence PDF in `data/teded/pdf/` (in git, linked from the
  exercise page through the optional top-level `pdf` field; the script shrinks the two-column type until
  it fits one A4 page and refuses if it would need less than 5pt). Persian timings come from word-matching
  the items' `en` against TED-Ed's official English captions (`sources/teded/subs/`); per-video state is in
  `sources/teded/video-manifest.json`. Do not add bare video ids to `video-ledger.md` outside the ledger's
  own table — `fetch.py` reads every 11-char backtick token there as a processed id.
