# Persian recordings for TED-Ed

Every new video exercise needs a Persian clip for each prompt. Use only
**Google AI Studio with Tavi**, **Gemini 3.8 Flash TTS** and [style.txt](style.txt).
The terminal recorder uses the Gemini API with a Google AI Studio project key.
You can also record in the Studio interface with the same settings. If Tavi
is unavailable, leave that recording pending and resume with Tavi.

## Prepare a new lesson

1. Run `python3 scripts/fa-studio.py` from the project root to export the
   prompts and update [manifest.json](manifest.json).
2. Annotate every line of the new files in [teded/](teded/) for pronunciation,
   following [lesson 070](teded/070-The-machine-that-changed-our-understanding-of-human-history.txt).
   Check vowel marks and ezafe, spelled-out Persian numbers, Latin names and
   codes, and the `<long pause>` tags. Leave the app's original text intact.
3. Run `python3 scripts/fa-studio.py --check` to validate the text, order
   and clip names. Check the pronunciation marks separately by reading the
   script. Keep the original WAV beside each matching text file.

## Generate WAVs from the terminal

From the project root, run `python3 scripts/fa_generate.py` for an offline
preview. It validates the scripts, checks existing WAVs and identifies the
first missing recording. It needs only Python's standard library.

1. Sign in to [Google AI Studio](https://aistudio.google.com/apikey). Create
   or select a key for a **Free Tier** project with billing disabled. Verify
   this in the dashboard before running. The script cannot check your billing
   tier. A paid project's key can incur charges.
2. Set `GEMINI_API_KEY` in the environment or add one line to the Git-ignored
   `.env` at the project root. Replace the placeholder locally.

   ```dotenv
   GEMINI_API_KEY=your_key_here
   ```

   Keep the key private. If your shell and `.env` specify different keys,
   the recorder stops before contacting Google. [Rate limits](https://aistudio.google.com/docs/rate-limits)
   apply per project.

3. Run `python3 scripts/fa_generate.py --lesson 71 --generate next` to record
   one script. Substitute the current lesson number for 71. Listen to the
   result before continuing.
4. Run `python3 scripts/fa_generate.py --lesson 71 --generate all` for the remaining
   parts of the same lesson. The queue leaves one minute between recordings. If Google
   reports a [quota limit](https://aistudio.google.com/rate-limit), the
   process stops. Run the same command after the limit resets to resume.

When also recording manually, use `--lessons 38 54` to limit the automatic
queue to lessons 038 through 054, including both parts of lesson 049.
Preview with `python3 scripts/fa_generate.py --lessons 38 54`, then add
`--generate all` to record the missing WAVs within that range.

Live runs look up Tavi in the [Google voice library](https://aistudio.google.com/docs/speech-generation#voice-library)
and send the transcript and separate style directions to the Gemini API.
Google may use [free-tier content](https://aistudio.google.com/docs/terms#unpaid-services)
to improve its products.

The recorder reports each minute of [streamed audio](https://aistudio.google.com/docs/speech-generation#streaming).
It saves a 24 kHz mono WAV beside the script only after Google confirms
completion. A failed transfer can still use quota. Rerunning starts that
script from the beginning. Existing recordings and the app's per-sentence
audio stay untouched.

Run `python3 scripts/test_fa_generate.py` for offline tests with simulated
API responses.

## Record manually in AI Studio

1. Open [Generate Speech](https://aistudio.google.com/generate-speech). Choose
   **Gemini 3.8 Flash TTS**, one speaker and **Tavi** (quiet and intimate,
   medium-high pitch).
2. Use [style.txt](style.txt) in the style control if available. If you see only
   a transcript box, leave the style out. Gemini can read directions aloud
   when they're pasted into the transcript.
3. Paste the entire contents of **one** file from [teded/](teded/) into the
   transcript. Keep the inline `<long pause>` tags. Generate the audio and
   check the first and last lines against the text.
4. Download the original WAV beside its script. Change only the extension.
   For lesson 001 the pair should look like this.

   ```
   teded/001-Everything-you-need-to-know-about-bird-flu.txt
   teded/001-Everything-you-need-to-know-about-bird-flu.wav
   ```

Lessons 009, 011, 016, 033, 049, 057 and 067 each have two parts. Generate
each part separately and keep the `.part01` or `.part02` in the WAV filename.
Leave the WAVs untrimmed. This folder keeps them out of Git.

## How the clips match the app

Each nonblank line is one exercise item. A line may contain part of a sentence
or more than one sentence. The scripts retain Persian explanations in parentheses
and omit grey study hints and formatting tags. Keep the Persian vowel marks and
Latin spellings when copying. The style guide uses وَ for “va” at the start of
a sentence and وُ for the linking sound “o” between words. The
[Gemini pause tags](https://aistudio.google.com/docs/speech-generation#pacing-and-pauses)
help locate boundaries. Their duration can vary. Check the spoken words and
the number of clips before replacing existing audio.

[manifest.json](manifest.json) maps each script to its exercise, the first
item number (starting at 1) and the ordered clip filenames. The destination for
each clip is `audio/<exercise>/<clip>` from the project root. Filenames come
from the original Persian field including markup, as in the app.

Run `python3 scripts/fa-studio.py --check` from the project root to verify the
text, pause tags and mapping against the exercises. The exporter determines
the parts from the exercise text before expanding numbers for speech. The
check compares the resulting words and ignores pronunciation marks. Running
without `--check` preserves annotated scripts. If the underlying text changes,
update the corresponding lines by hand and check any matching WAV before
regenerating the mapping.

## Step 12 for a new TED-Ed lesson

After recording every part, prepare and verify the app clips. The example uses
lesson 071. Substitute the current lesson number each time. This workflow uses
Python 3, NumPy, PyAV, FFmpeg and faster-whisper with the multilingual
`small` model already cached locally. Alignment runs offline.

```bash
python3 scripts/fa_clips.py plan 71
```

The plan lives in `state/fa-clips/teded/<lesson>.json`. It matches the
annotated Persian lines to recognized words and looks for pauses near their
boundaries. Each row gives the prompt, what the recognizer heard, and start
and end times in seconds relative to that part's WAV. Prompt numbering
continues across parts. The time resets at the beginning of each WAV.

Check the first and last prompts of each part and listen to all flagged
items and their neighbors. Look for clipped words, unexpected speech, skips
and repetitions. Correct `start` and `end` in the plan as needed, keeping
the original WAV intact. Set each flagged row's `review` list to `[]` once
you have verified its audio. If speech is missing, fix the recording and move
the old plan aside before replanning. The tool preserves existing plans.

After reviewing the cuts, run

```bash
python3 scripts/fa_clips.py install 71
python3 scripts/fa_clips.py check 71
```

Installation checks the script, recording and manifest against the plan,
then builds the entire lesson in a temporary directory. Each 24 kHz mono
AAC clip must decode, contain sound and match the reviewed duration before
the lesson appears in `audio/teded/`. Existing lesson directories are
preserved. Use `check` to verify an installed lesson against its saved plan.
Listen to sample clips in the app. Keep the plan and recordings locally.
The [Anki subdeck](../.claude/skills/anki-vocab-cards/SKILL.md) completes
the other half of Step 12.
