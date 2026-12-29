"""Plan, install or check Tavi clips for one new TED-Ed lesson. See persian-tts/README.md."""
import argparse
from difflib import SequenceMatcher
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import wave

import av
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RATE = 24000
# Matching tolerates common Persian transcription variants. Keep the written prompts intact.
LETTERS = str.maketrans("۰۱۲۳۴۵۶۷۸۹يآأؤكإئصثطظضذحعق", "0123456789یااوکایسستزززهاغ")


def normalized(text):
    return "".join(c for c in text.lower().translate(LETTERS) if c.isalnum())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def recognizer():
    from faster_whisper import WhisperModel

    return WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4,
                        local_files_only=True)


def timestamps(wav):
    segments, _ = recognizer().transcribe(
        str(wav), language="fa", beam_size=1, temperature=0, word_timestamps=True,
        condition_on_previous_text=False, no_repeat_ngram_size=5)
    return [(w.start, w.end, w.word) for s in segments for w in s.words]


def read_audio(wav):
    with wave.open(str(wav), "rb") as f:
        if f.getparams()[:3] != (1, 2, RATE):
            raise ValueError(f"Expected 24 kHz mono 16-bit WAV: {wav}")
        samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
        if not len(samples) or len(samples) != f.getnframes():
            raise ValueError(f"Empty or truncated WAV: {wav}")
    return samples


def split_points(lines, words, db):
    """Match letters across the recording, then move each proposed cut to a nearby pause."""
    if len(lines) == 1:
        return []
    expected = [normalized(s) for s in lines]
    actual = [normalized(w[2]) for w in words]
    match = SequenceMatcher(None, "".join(expected), "".join(actual), autojunk=False)
    anchors = [(i + k + .5, j + k + .5) for i, j, n in match.get_matching_blocks()
               for k in range(n)]
    if not anchors or len(words) < 2:
        raise ValueError("Cannot locate the spoken prompts. Review the WAV and script.")
    offsets = np.interp(np.cumsum([len(s) for s in expected])[:-1], *zip(*anchors))
    word_breaks = np.cumsum([len(s) for s in actual])[:-1]
    # Convert word timestamps in seconds to the same 10 ms frames as the pauses.
    edges = np.flatnonzero(np.diff(np.r_[False, db < -40, False])).reshape(-1, 2)
    pauses = edges[np.diff(edges, axis=1).ravel() >= 5]
    if not len(pauses):
        raise ValueError("No pauses detected. Review the WAV.")
    middle = pauses.mean(axis=1)
    width = pauses[:, 1] - pauses[:, 0]
    cuts = []
    for pos in offsets:
        j = int(np.argmin(abs(word_breaks - pos)))
        predicted = (words[j][1] + words[j + 1][0]) * 50
        distance = abs(middle - predicted)
        best = np.argmax(np.minimum(width, 100) + np.minimum(width, 25) - distance)
        cuts.append((int(middle[best]), width[best] < 23 or distance[best] > 70))
    return cuts


def propose(wav, lines, first):
    samples = read_audio(wav)
    frames = samples[:len(samples) // 240 * 240].astype(float).reshape(-1, 240) / 32768
    db = 10 * np.log10(1e-10 + np.mean(frames ** 2, axis=1))
    words = [w for w in timestamps(wav) if normalized(w[2])]
    cuts = split_points(lines, words, db)
    borders = [0] + [point for point, _ in cuts] + [len(db)]
    rows = []
    for i, line in enumerate(lines):
        start, end = borders[i:i + 2]
        # Ignore isolated clicks when trimming the pause. Retain soft consonants at each edge.
        activity = db[start:end] > -43
        speech = np.flatnonzero(np.convolve(activity, np.ones(7), mode="same") >= 3) if len(activity) else []
        if not len(speech):
            raise ValueError(f"Cannot separate prompt {first + i} in {wav.name}. Review the recording.")
        left = max(start, start + int(speech[0]) - 15) / 100
        right = min(end, start + int(speech[-1]) + 21) / 100
        heard = "".join(w[2] for w in words if left <= (w[0] + 2 * w[1]) / 3 < right)
        match = SequenceMatcher(None, normalized(line), normalized(heard), autojunk=False)
        flags = []
        if match.ratio() < .67 or any(
                (a < 4 or b > len(match.a) - 4) and abs((d - c) - (b - a)) > 5
                for _, a, b, c, d in match.get_opcodes()):
            flags.append("text")
        if any(uncertain for _, uncertain in cuts[max(0, i - 1):i + 1]):
            flags.append("pause")
        if not .45 <= right - left <= 21:
            flags.append("duration")
        rows.append(dict(item=first + i, start=left, end=right, text=line, heard=heard,
                         review=flags))
    return rows


def sources(number):
    directory = ROOT / "persian-tts"
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    entries = [(name, e) for name, e in manifest.items() if name.startswith(f"teded/{number:03d}-")]
    if len({e["exercise"] for _, e in entries}) != 1:
        raise ValueError(f"Expected one exercise for lesson {number}. Check the manifest.")
    parts = []
    for name, entry in sorted(entries, key=lambda x: x[1]["first_item"]):
        script = directory / name
        recordings = list(script.parent.glob(script.stem + ".[wW][aA][vV]"))
        if len(recordings) != 1:
            raise ValueError(f"Expected one recording for {name}, found {len(recordings)}.")
        wav = recordings[0]
        parts.append(dict(**entry, wav=str(wav.relative_to(ROOT)), audio_sha=digest(wav),
                          script_sha=digest(script), script=name))
    return parts


def make_plan(parts, path):
    if path.exists():
        raise ValueError(f"Preserved existing plan. Review or move it before replanning: {path}")
    rows = []
    for part in parts:
        script = ROOT / "persian-tts" / part["script"]
        lines = script.read_text(encoding="utf-8").strip().split(" <long pause>\n\n")
        if len(lines) != len(part["clips"]):
            raise ValueError(f"Unexpected prompt count for {script}")
        rows.extend(propose(ROOT / part["wav"], lines, part["first_item"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump({"sources": parts, "items": rows}, f, ensure_ascii=False, indent=2)
    print(f"Review {path}\nFlagged items:", [r["item"] for r in rows if r["review"]])


def reviewed_ranges(parts, path):
    plan = json.loads(path.read_text(encoding="utf-8"))
    if plan["sources"] != parts or len(plan["items"]) != sum(len(p["clips"]) for p in parts):
        raise ValueError("Recording, script, mapping or prompt count changed. Make a new plan.")
    pending = [row["item"] for row in plan["items"] if row["review"]]
    if pending:
        raise ValueError(f"Check these cuts and clear their review lists in {path}: {pending}")
    for part in parts:
        wav = ROOT / part["wav"]
        duration = len(read_audio(wav)) / RATE
        last = 0
        for item, name in enumerate(part["clips"], part["first_item"]):
            row = plan["items"][item - 1]
            start, end = row["start"], row["end"]
            if row["item"] != item or not last <= start < end <= duration or end - start < .15:
                raise ValueError(f"Review the order and times of prompt {item} in {wav.name}")
            last = end
            yield wav, name, start, end


def encode(wav, start, end, out):
    # Select exact PCM frames to avoid timestamp-based seeking on long recordings.
    with wave.open(str(wav), "rb") as source:
        first = round(start * RATE)
        source.setpos(first)
        pcm = source.readframes(round(end * RATE) - first)
    filters = (f"afade=t=in:d=0.005,afade=t=out:st={end-start-.006:.6f}:d=0.006,"
               "apad=pad_dur=0.10,loudnorm=I=-16:TP=-2.2:LRA=11")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "s16le", "-ac", "1",
                    "-ar", str(RATE), "-i", "pipe:0", "-af", filters, "-ar", str(RATE),
                    "-ac", "1", "-c:a", "aac", "-b:a", "80k", "-movflags", "+faststart",
                    str(out)], input=pcm, check=True)


def verify(directory, ranges):
    checked = set()
    for _, name, start, end in ranges:
        if name in checked:
            continue
        with av.open(str(directory / name)) as audio:
            if len(audio.streams.audio) != 1:
                raise ValueError(f"Expected a single audio track: {name}")
            track = audio.streams.audio[0]
            if (track.codec_context.name, track.rate, track.channels) != ("aac", RATE, 1):
                raise ValueError(f"Expected mono 24 kHz AAC: {name}")
            samples, peak = 0, 0
            for frame in audio.decode(audio=0):
                samples += frame.samples
                peak = max(peak, np.max(np.abs(frame.to_ndarray())))
            if peak < .01 or abs(samples / RATE - (end - start + .1)) > .12:
                raise ValueError(f"Silent clip or unexpected duration: {name}")
            checked.add(name)


def install(directory, ranges):
    if directory.exists():
        raise ValueError(f"Preserved existing clips. Use check for an installed lesson: {directory}")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        staged = Path(tmp) / "clips"
        staged.mkdir()
        for wav, name, start, end in ranges:
            if not (staged / name).exists():  # Identical prompts share an app filename.
                encode(wav, start, end, staged / name)
        verify(staged, ranges)
        staged.rename(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "install", "check"))
    parser.add_argument("lesson", type=int)
    args = parser.parse_args()
    subprocess.run([sys.executable, str(ROOT / "scripts/fa-studio.py"), "--check"], check=True)
    parts = sources(args.lesson)
    exercise = parts[0]["exercise"]
    path = ROOT / "state" / "fa-clips" / (exercise + ".json")
    if args.action == "plan":
        make_plan(parts, path)
        return
    ranges = list(reviewed_ranges(parts, path))
    directory = ROOT / "audio" / exercise
    if args.action == "install":
        install(directory, ranges)
    else:
        verify(directory, ranges)
    print(f"{exercise}: verified {len(ranges)} prompts from {len(parts)} recording(s)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, wave.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Paused. {exc}")
