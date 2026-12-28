# Persian recordings for TED-Ed

The [pronunciation test](teded/pronunciation-test/README.md) compares the
original spellings with alternatives for narration. The lesson scripts now
spell out Persian numbers. Latin names and codes keep their original spelling.

1. Open [Generate Speech](https://aistudio.google.com/generate-speech). Choose
   **Gemini 3.8 Flash TTS**, one speaker and a voice you like for Iranian Persian.
   Keep that voice for the other recordings.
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

## Lesson 001 retakes

[The short script](teded/retakes/001.txt) covers items 1, 8, 19, 21, 27 and 48
in that order. The first recording misread 2024 in item 1. The other five
lines are optional pronunciation refinements. Use the same speaker and
[retake style](teded/retakes/style.txt). Save the six lines together as
`teded/retakes/001.wav`, keeping the full lesson WAV in its original location.

## How the clips will match the app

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
