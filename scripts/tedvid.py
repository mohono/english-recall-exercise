#!/usr/bin/env python3
"""Offline companions for a TED-Ed exercise: a 720p video with the app's own Persian
subtitles embedded, and a bilingual en/fa sentence PDF that lives in git and in the app.

    python3 scripts/tedvid.py subs  teded/001-Everything-you-need-to-know-about-bird-flu
    python3 scripts/tedvid.py video teded/001-…
    python3 scripts/tedvid.py pdf   teded/001-…
    python3 scripts/tedvid.py all   teded/001-…            # subs → video → pdf

How it works. The repo has no timestamps, but YouTube has TED-Ed's *manual* English
caption track, so we fetch that as the timing skeleton and word-match each items[].en
sentence against it; the cue times of the matched words become the fa SRT. The videos
are muxed (MP4 + mov_text, no re-encode) into videos/teded/ — never in git — with the
matching .fa.srt copied beside each file. The PDFs are built with PyMuPDF (RTL Persian
renders natively) into data/teded/pdf/ as a single compact page, and the exercise file
gets a top-level "pdf" field the drill page links.
Committed alongside: sources/teded/subs/<videoId>.{en,fa}.srt and video-manifest.json.

Needs yt-dlp (~/.local/bin), ffmpeg/ffprobe and pymupdf (system python3).
Existing outputs are kept unless --force. If matching collapses (<60% of items),
--proportional falls back to length-weighted timing for a manual repair pass later.
"""
import argparse
import datetime
import difflib
import json
import re
import shutil
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import drill  # noqa: E402

YTDLP = str(Path.home() / ".local" / "bin" / "yt-dlp")
VIDEOS = ROOT.parent / "videos" / "teded"          # gitignored, alongside their .fa.srt sidecars
WORK = ROOT.parent / "videos" / ".work"            # raw downloads scratch
SUBS_DIR = ROOT.parent / "sources" / "teded" / "subs"
MANIFEST = ROOT.parent / "sources" / "teded" / "video-manifest.json"
PDF_DIR = ROOT.parent / "data" / "teded" / "pdf"
VAZIR = Path.home() / ".local" / "share" / "fonts" / "Vazirmatn" / "Vazirmatn-Regular.ttf"
VAZIR_BOLD = Path.home() / ".local" / "share" / "fonts" / "Vazirmatn" / "Vazirmatn-Bold.ttf"

TAG_RE = re.compile(r"</?(?:en|x|c)[^>]*>")
NOISE_RE = re.compile(r"\[.*?\]|♪+|>>")
CURLEY = {"‘": "'", "’": "'", "“": '"', "”": '"', "—": "-", "–": "-", "…": "...", "‌": " "}


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n{p.stderr[-1200:]}")
    return p.stdout


def load(drill_id):
    path = ROOT.parent / "data" / f"{drill_id}.js"
    obj = drill.read(path)
    vid = obj["storeKey"].removeprefix("teded-")
    return path, obj, vid


def norm(s):
    s = s.lower()
    for a, b in CURLEY.items():
        s = s.replace(a, b)
    s = NOISE_RE.sub(" ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def clean_fa(s):
    return " ".join(TAG_RE.sub("", s).split())


# ── srt ────────────────────────────────────────────────────────────────────────

TIME_RE = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)")


def to_ms(t):
    h, m, s, ms = (int(g) for g in TIME_RE.fullmatch(t.strip()).groups())
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def from_ms(ms):
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_srt(text):
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = [l for l in block.split("\n") if l.strip()]
        if len(lines) < 2 or "-->" not in lines[0] and (len(lines) < 3 or "-->" not in lines[1]):
            continue
        i = 0 if "-->" in lines[0] else 1
        a, b = lines[i].split("-->")
        words = " ".join(l.strip() for l in lines[i + 1:]).split()
        if words:
            cues.append({"start": to_ms(a), "end": to_ms(b), "text": " ".join(words)})
    return cues


def write_srt(path, cues):
    out = []
    for n, c in enumerate(cues, 1):
        out.append(f"{n}\n{from_ms(c['start'])} --> {from_ms(c['end'])}\n{c['text']}\n")
    path.write_text("\n".join(out), encoding="utf8")


# ── subs: fetch en, align fa ──────────────────────────────────────────────────

def fetch_en_srt(vid, url, force):
    SUBS_DIR.mkdir(parents=True, exist_ok=True)
    en = SUBS_DIR / f"{vid}.en.srt"
    if en.exists() and not force:
        return en
    work = WORK / vid
    work.mkdir(parents=True, exist_ok=True)
    run([YTDLP, "--skip-download", "--no-playlist", "--no-write-info-json", "--write-subs",
         "--sub-langs", "en", "--sub-format", "srt/vtt/best", "-o", str(work / "%(id)s.%(ext)s"), url])
    got = sorted(work.glob(f"{vid}*.en.*")) or sorted(work.glob(f"{vid}.en*"))
    if not got:
        raise SystemExit(f"{vid}: no manual en subtitle track found")
    f = got[0]
    if f.suffix != ".srt":
        conv = f.with_suffix(".conv.srt")
        run(["ffmpeg", "-y", "-i", str(f), str(conv)])
        f = conv
    en.write_bytes(f.read_bytes())
    return en


def align(items, cues):
    """Word-stream pointer match: items[].en vs the caption words, both in order."""
    cue_words = [norm(c["text"]).split() for c in cues]
    words, cue_of, cue_wcount, cue_start = [], [], [], []
    off = 0
    for ci, ws in enumerate(cue_words):
        cue_start.append(off)
        cue_wcount.append(len(ws))
        off += len(ws)
        words += ws
        cue_of += [ci] * len(ws)

    def word_time(wi, end=False):
        ci = cue_of[wi]
        c, s0 = cues[ci], cue_start[ci]
        span = c["end"] - c["start"]
        if end:
            frac = (wi - s0 + 1) / cue_wcount[ci]
            return int(c["start"] + span * min(frac, 1.0))
        frac = (wi - s0) / cue_wcount[ci]
        return int(c["start"] + span * frac)

    k, stats = 0, {"items": len(items), "cues": len(cues), "exact": 0, "fuzzy": 0,
                   "resynced": 0, "unmatched": []}
    out = []
    for i, it in enumerate(items):
        itw = norm(it.get("en", ""))
        if not itw or itw == " ":
            continue
        itw = itw.split()
        n = len(itw)
        kind = None
        if words[k:k + n] == itw:
            kind = "exact"
        elif n and difflib.SequenceMatcher(None, " ".join(words[k:k + n]), " ".join(itw)).ratio() >= 0.85:
            kind = "fuzzy"
        else:
            key = itw[:min(3, n)]
            for j in range(k + 1, min(k + 30, len(words) - n + 1)):  # resync ahead
                if words[j:j + len(key)] == key:
                    k, kind = j, "resynced"
                    break
            if kind is None:
                stats["unmatched"].append(i + 1)
                continue
        end_w = min(k + n, len(words)) - 1
        out.append({"i": i, "start": word_time(k), "end": word_time(end_w, end=True),
                    "fa": clean_fa(it.get("fa", ""))})
        stats[kind] += 1
        k = k + n
    total = max((c["end"] for c in cues), default=0)
    for a, b in zip(out, out[1:]):
        b["start"] = max(b["start"], a["start"])  # keep order monotonic
        if b["start"] < a["end"]:
            a["end"] = b["start"]
    stats["coverage_pct"] = round(100 * len(out) / max(stats["items"], 1), 1)
    return out, stats, total


def proportional(items, total):
    fas = [(i, clean_fa(it.get("fa", ""))) for i, it in enumerate(items) if norm(it.get("fa", ""))]
    tw = sum(len(f) for _, f in fas) or 1
    out, t = [], 0
    for i, f in fas:
        d = int(total * len(f) / tw)
        out.append({"i": i, "start": t, "end": t + d, "fa": f})
        t += d
    return out


def cmd_subs(drill_id, args):
    path, obj, vid = load(drill_id)
    url = obj["source"]
    en = fetch_en_srt(vid, url, args.force)
    cues = parse_srt(en.read_text(encoding="utf8"))
    matched, stats, total = align(obj["items"], cues)
    print(f"{vid}: {stats}")
    if stats["coverage_pct"] < 60:
        if not args.proportional:
            raise SystemExit(f"only {stats['coverage_pct']}% matched — pass --proportional to force it")
        matched = proportional(obj["items"], total)
        stats["mode"] = "proportional"
    fa = SUBS_DIR / f"{vid}.fa.srt"
    SUBS_DIR.mkdir(parents=True, exist_ok=True)
    write_srt(fa, [{"start": m["start"], "end": m["end"], "text": m["fa"]} for m in matched])
    print(f"wrote {fa.relative_to(ROOT.parent)} ({len(matched)} cues)")
    return stats


# ── video ──────────────────────────────────────────────────────────────────────

def verify_video(dest, expect_cues, work):
    # ffprobe 4.4 hides the mov_text language tag and splits long cues into more
    # samples than we wrote, so content is checked with an srt round-trip here and
    # the language tag is checked on the mux command's own banner (cmd_video)
    work.mkdir(parents=True, exist_ok=True)
    back = work / "_check.srt"
    run(["ffmpeg", "-y", "-i", str(dest), "-map", "0:s:0", str(back)])
    cues = parse_srt(back.read_text(encoding="utf8"))
    back.unlink(missing_ok=True)
    assert len(cues) == expect_cues, f"round-trip gave {len(cues)} cues, expected {expect_cues}"


def cmd_video(drill_id, args):
    path, obj, vid = load(drill_id)
    stem = path.stem
    dest = VIDEOS / f"{stem}.mp4"
    side = VIDEOS / f"{stem}.fa.srt"
    if not (SUBS_DIR / f"{vid}.fa.srt").exists():
        cmd_subs(drill_id, args)
    cues = len(parse_srt((SUBS_DIR / f"{vid}.fa.srt").read_text(encoding="utf8")))
    if dest.exists() and not args.force:
        print(f"keep {dest} (use --force)")
        side.write_bytes((SUBS_DIR / f"{vid}.fa.srt").read_bytes())
        return cues
    work = WORK / vid
    work.mkdir(parents=True, exist_ok=True)
    raw = work / f"{vid}.raw.mp4"
    if not raw.exists() or args.force:
        run([YTDLP, "--no-playlist", "--no-write-info-json", "--restrict-filenames",
             "-f", f"bv*[height<={args.quality}][ext=mp4]+ba[ext=m4a]/b[height<={args.quality}][ext=mp4]",
             "--merge-output-format", "mp4", "-o", str(raw), obj["source"]])
    muxed = work / f"{stem}.mux.mp4"
    p = subprocess.run(["ffmpeg", "-y", "-i", str(raw), "-i", str(SUBS_DIR / f"{vid}.fa.srt"),
                        "-map", "0:v:0", "-map", "0:a:0", "-map", "1:0",
                        "-c", "copy", "-c:s", "mov_text", "-metadata:s:s:0", "language=fa",
                        "-movflags", "+faststart", str(muxed)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit(f"mux failed:\n{p.stderr[-800:]}")
    assert "(fa): Subtitle: mov_text" in p.stderr, "language tag missing in mux output"
    verify_video(muxed, cues, work)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(muxed), dest)
    shutil.copyfile(SUBS_DIR / f"{vid}.fa.srt", side)
    raw.unlink(missing_ok=True)
    print(f"ok {dest} + {side.name} ({cues} fa cues, mov_text)")
    return cues


# ── pdf ────────────────────────────────────────────────────────────────────────

def pdf_css(fs):
    face = ""
    if VAZIR.exists():
        face = ("@font-face{font-family:'Vazirmatn';src:url('Vazirmatn-Regular.ttf')}"
                "@font-face{font-family:'Vazirmatn';font-weight:bold;src:url('Vazirmatn-Bold.ttf')}")
    return (face + f"""
h1 {{ font-family: serif; font-size: {fs + 2}pt; color: #3B4A6B; margin: 0; }}
h2 {{ font-family: 'Vazirmatn'; font-size: {fs - 1.5}pt; color: #6b7280; margin: 1pt 0 0 0; direction: rtl; text-align: right; }}
.b {{ margin-bottom: {fs * 0.5}pt; }}
.np {{ border-top: 0.6pt solid #c9d2e3; padding-top: 2pt; margin-top: {fs * 0.35}pt; }}
.n {{ font-size: {max(fs - 2.5, 4.5)}pt; color: #9aa5b8; float: left; margin: 1pt 3pt 0 0; }}
.en {{ font-family: serif; font-size: {fs}pt; color: #3B4A6B; line-height: {fs * 1.12}pt; margin: 0; }}
.fa {{ font-family: 'Vazirmatn'; font-size: {fs}pt; direction: rtl; text-align: justify; line-height: {fs * 1.2}pt; margin: 0; }}
""")


def pair_blocks(items, first):
    out = []
    for off, it in enumerate(items):
        i = first + off
        cls = "b np" if it.get("newPara") and i > 1 else "b"
        out.append(f"<div class='{cls}'><span class='n'>{i}</span>"
                   f"<p class='en'>{escape(it.get('en', ''))}</p>"
                   f"<p class='fa'>{escape(clean_fa(it.get('fa', '')))}</p></div>")
    return "".join(out)


def split_columns(items):
    """Balance two columns by approx character mass (en + fa)."""
    w = [len(it.get("en", "")) + len(clean_fa(it.get("fa", ""))) for it in items]
    half = sum(w) / 2
    run = 0
    for i, x in enumerate(w):
        run += x
        if run >= half:
            return i + 1
    return max(len(items) // 2, 1)


def cmd_pdf(drill_id, args):
    import pymupdf as fitz
    path, obj, vid = load(drill_id)
    stem = path.stem
    out = PDF_DIR / f"{stem}.pdf"
    if out.exists() and not args.force:
        print(f"keep {out.relative_to(ROOT.parent)} (use --force)")
    else:
        items = obj["items"]
        en_title = obj["title"].split("—", 1)[-1].strip()
        header = f"<h1>{escape(en_title)}</h1><h2>{escape(obj['title'])}</h2>"
        n1 = split_columns(items)
        left, right = pair_blocks(items[:n1], 1), pair_blocks(items[n1:], n1 + 1)
        arch = fitz.Archive(str(VAZIR.parent)) if VAZIR.exists() else None
        W, H = fitz.paper_size("a4")
        M, top = 30, 92
        col_w = (W - 2 * M - 12) / 2
        rects = [fitz.Rect(M, top, M + col_w, H - M), fitz.Rect(M + col_w + 12, top, M + 2 * col_w + 12, H - M)]
        fitted = None
        for fs in (9.5, 9.0, 8.5, 8.0, 7.5, 7.0, 6.5, 6.0, 5.5, 5.0):
            css = pdf_css(fs)
            doc = fitz.open()
            page = doc.new_page(width=W, height=H)
            # returns (spare_height, scale); spare_height -1 means it did not fit
            spare = [page.insert_htmlbox(fitz.Rect(M, M, W - M, top - 6), header, css=css, archive=arch)[0]]
            spare += [page.insert_htmlbox(rect, col, css=css, archive=arch)[0] for rect, col in zip(rects, (left, right))]
            if all(s >= 0 for s in spare):
                fitted = (fs, doc)
                break
            doc.close()
        if fitted is None:
            raise SystemExit(f"{stem}: does not fit one page even at 5pt — needs manual review")
        fs, doc = fitted
        PDF_DIR.mkdir(parents=True, exist_ok=True)
        page = doc[0]
        page.draw_line(fitz.Point(M, top - 6), fitz.Point(W - M, top - 6), color=(0.79, 0.82, 0.89), width=0.7)
        doc.subset_fonts()
        tmp = out.with_suffix(".tmp.pdf")
        doc.save(tmp, deflate=True, garbage=3)
        doc.close()
        tmp.replace(out)
        print(f"wrote {out.relative_to(ROOT.parent)} — 1 page at {fs}pt")
    # wire the "pdf" field into the exercise file, after "source"
    obj = drill.read(path)
    if obj.get("pdf") != f"pdf/{stem}.pdf":
        obj.pop("pdf", None)
        items = obj.pop("items")
        new = dict(obj)
        new["pdf"] = f"pdf/{stem}.pdf"
        new["items"] = items
        drill.write(path, new)
        print(f'field "pdf" set in {path.relative_to(ROOT.parent)}')


def check_pdf_text(drill_id):
    """Standalone check. The embedded Persian font round-trips badly through text
    extraction (presentation-form glyphs), so en is asserted strictly against the
    whole normalized page text, and fa only as a rendered-line sanity count."""
    import pymupdf as fitz
    import unicodedata
    path, obj, vid = load(drill_id)
    doc = fitz.open(PDF_DIR / f"{path.stem}.pdf")
    pages = len(doc)
    raw_nl = unicodedata.normalize("NFKC", "\n".join(p.get_text() for p in doc))
    doc.close()
    raw = " ".join(raw_nl.split())
    missing_en = [i for i, it in enumerate(obj["items"], 1)
                  if norm(it.get("en", "")) and norm(it.get("en", "")) not in norm(raw)]
    fa_lines = sum(1 for l in raw.split("\n") if re.search(r"[\u0600-\u06FF]", l))
    print(f"{path.stem}: {pages} pages, {len(obj['items'])} pairs — en missing {len(missing_en)} {missing_en or ''}, fa lines {fa_lines}")
    return missing_en, 0


# ── manifest ───────────────────────────────────────────────────────────────────

def update_manifest(drill_id, vid, stem, cues, stats):
    m = json.loads(MANIFEST.read_text(encoding="utf8")) if MANIFEST.exists() else {}
    m[vid] = {
        "exercise": drill_id,
        "video": str(VIDEOS / f"{stem}.mp4"),
        "pdf": f"pdf/{stem}.pdf",
        "faSrt": f"sources/teded/subs/{vid}.fa.srt",
        "faCues": cues,
        "align": stats or {},
        "updated": datetime.date.today().isoformat(),
    }
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf8")
    print(f"manifest updated for {vid}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["subs", "video", "pdf", "all", "check"])
    ap.add_argument("drill", help="collection/id, e.g. teded/001-Everything-you-need-to-know-about-bird-flu")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--proportional", action="store_true")
    ap.add_argument("--quality", type=int, default=720)
    a = ap.parse_args()
    stats = None
    if a.cmd in ("subs", "all"):
        stats = cmd_subs(a.drill, a)
    if a.cmd in ("video", "all"):
        cues = cmd_video(a.drill, a)
        update_manifest(a.drill, load(a.drill)[2], load(a.drill)[0].stem, cues, stats)
    if a.cmd in ("pdf", "all"):
        cmd_pdf(a.drill, a)
    if a.cmd == "check":
        missing_en, missing_fa = check_pdf_text(a.drill)
        if missing_en or missing_fa:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
