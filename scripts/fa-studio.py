#!/usr/bin/env python3
"""Export Persian prompts for Gemini 3.8 Flash TTS, or verify them with --check."""
import argparse
import hashlib
import json
import re

import drill
from fa_numbers import spell_numbers

OUT = drill.ROOT / "persian-tts"
COLLECTIONS = ("teded",)
GAP = " <long pause>\n\n"
# Short vowels, tanvin, shadda, sokun and the combining ezafe above final heh.
# Keep the letters, punctuation, ZWNJs and pause tags significant.
VOCALIZATION = re.compile(r"[\u064b-\u0652]|(?<=ه)\u0654")


def matches_export(name, expected):
    path = OUT / name
    if not path.is_file():
        return False
    actual = path.read_text(encoding="utf-8")
    if name.endswith(".txt"):
        # The recordings use annotated scripts, while the app hashes the original fa.
        return VOCALIZATION.sub("", actual) == VOCALIZATION.sub("", expected)
    return actual == expected


def spoken(fa):
    # Omit the app's grey hints. Keep names and Persian explanations in the text.
    text = re.sub(r"<c>.*?</c>", "", fa)
    text = re.sub(r"</?en>", "", text)
    text = re.sub(r" +([.،؛!؟:])", r"\1", text)
    text = " ".join(text.removeprefix("• ").split())
    # Break after the time expression so "پیش" does not take an ezafe.
    text = text.replace("۱۱٬۰۰۰ سال پیش کشاورزی", "۱۱٬۰۰۰ سال پیش، کشاورزی")
    if not text or "<" in text or ">" in text:
        raise ValueError(f"Check prompt markup: {fa!r}")
    return text


def clip_name(fa):
    # app/drill.html hashes the original string, including any markup and hints.
    return hashlib.sha1(fa.encode("utf-8")).hexdigest()[:12] + ".m4a"


def parts(lines):
    # Leave room for the pauses in long recordings. Prefer a complete sentence
    # near the middle so neither recording starts or ends mid-sentence.
    if (len(lines) <= 80 and sum(len(s.split()) for s in lines) <= 950
            and len(GAP.join(lines)) <= 6400):
        yield lines
        return
    if len(lines) == 1:
        raise ValueError("A single prompt is too long to export")
    mid = len(lines) // 2
    ends = [i for i in range(1, len(lines))
            if abs(i - mid) <= 5 and lines[i - 1].endswith((".", "!", "؟", "»"))]
    split = min(ends, key=lambda i: abs(i - mid), default=mid)
    yield from parts(lines[:split])
    yield from parts(lines[split:])


def export():
    files = {}
    manifest = {}
    for collection in COLLECTIONS:
        for src in sorted((drill.DATA / collection).glob("*.js")):
            ref = f"{collection}/{src.stem}"
            items = drill.read(src)["items"]
            chunks = list(parts([spoken(it["fa"]) for it in items]))
            start = 0
            for number, lines in enumerate(chunks, 1):
                suffix = f".part{number:02d}" if len(chunks) > 1 else ""
                name = f"{ref}{suffix}.txt"
                # Expand only after splitting. Existing WAV parts and their first
                # item numbers must stay in sync with the original exercises.
                files[name] = GAP.join(spell_numbers(line) for line in lines) + "\n"
                manifest[name] = {
                    "exercise": ref,
                    "first_item": start + 1,
                    "clips": [clip_name(it["fa"]) for it in items[start:start + len(lines)]],
                }
                start += len(lines)
    return files, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report missing, stale or edited exports without writing")
    args = parser.parse_args()
    files, manifest = export()
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    extra = {p.relative_to(OUT).as_posix() for p in OUT.glob("*/*.txt")} - files.keys()
    changed = [OUT / name for name, text in files.items() if not matches_export(name, text)]
    if extra:
        raise SystemExit("Check unexpected scripts before continuing:\n" + "\n".join(sorted(extra)))
    if args.check and changed:
        raise SystemExit("Missing or changed:\n" + "\n".join(map(str, changed)))
    for path in changed:
        if path.suffix == ".txt" and any(path.parent.glob(path.stem + ".[wW][aA][vV]")):
            raise SystemExit(f"Recording exists for {path.name}. Check it before changing the transcript.")
        if path.suffix == ".txt" and path.exists() and VOCALIZATION.search(path.read_text(encoding="utf-8")):
            raise SystemExit(f"Update {path.name} manually to preserve the pronunciation marks.")
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(files[path.relative_to(OUT).as_posix()], encoding="utf-8")
    exercises = {entry["exercise"] for entry in manifest.values()}
    count = sum(len(entry["clips"]) for entry in manifest.values())
    print(f"{len(exercises)} exercises, {count} prompts, {len(manifest)} scripts")


if __name__ == "__main__":
    main()
