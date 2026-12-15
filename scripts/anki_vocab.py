#!/usr/bin/env python3
"""Generate Anki vocabulary flashcards from a drill's explained words.

Reads an exercise at data/<collection>/<id>.js (the DRILL({ … }); file the in-app drills use),
pulls every word/expression in its `words` arrays, and creates one Anki note per word in that
video's own subdeck using a per-language note type. Anki must be running with the AnkiConnect
addon (http://localhost:8765). Do NOT run `anki --version` — it spawns a clashing instance.

Two languages are supported, chosen by the drill's collection (or `--lang`):
  * English (default, everything that existed before):
        parent deck "IELTS Vocab", note type "IELTS Vocab", audio {{tts:en_US:…}}
  * German (collections listed in DE_COLLECTIONS, e.g. ted-ed-de):
        parent deck "German Vocab", note type "German Vocab", audio {{tts:de_DE:…}}
    Cards land in per-video subdecks "German Vocab::NNN · <title>", deduped only within the
    German deck tree, so nothing about the English "IELTS Vocab" deck or model is touched.

Subcommands:
  ensure-model [coll/id]     Create the note type if missing; (re)apply its CSS + card template.
                             With a drill, also create that video's subdeck.
  list <collection>/<id>     Print the words still needing a card, with their context, as JSON.
  add <collection>/<id> FILE Create the video's subdeck if needed and add the cards. Re-running is
                             safe (words already carded anywhere in that language's deck tree are skipped).

FILE is a JSON object mapping each word (exactly its `w` from the data file) to its examples:

  "invasive": {
    "ex1": ["Kudzu is an invasive plant…", "کودزو گیاهی مهاجم است…"],
    "ex2": ["The lionfish is invasive…",  "ماهی شیری گونه‌ای مهاجم است…"]
  }

For a German drill the example sentences (ex1/ex2) are German, and `w`/`m` follow the German
data format. Optional per-word keys:

  "hl":   the whole "in the video" sentence with the target pre-wrapped in
          <span class="hl">…</span> — use only when auto-highlight misses (irregulars,
          phrase-starters, separable prefixes). e.g. "... <span class=\"hl\">lief</span> ..."
  "expl": override the explanation (default is built from the word's context definition `m`
          and collocations `more`, so it stays single-sense and faithful to the video).
  "fa":   override Meaning_FA (the card front). Anki refuses a note whose FIRST field duplicates
          another note's, so when two words share one Persian gloss give the newcomer wording here.

Each card: FRONT = the Persian meaning; BACK = headword (with the language's TTS button), the video
sentence (highlighted + its own play button) and Persian meaning, the context-only meaning, then two
new examples (same sense, each a play button + Persian), and the video source.
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ANKI = "http://localhost:8765"

# --------------------------------------------------------------------------- language configs
# Field names, keyed by role. The answer-language fields carry an EN/DE suffix; the Persian fields
# are fixed. For "en" this reproduces the original "IELTS Vocab" field set exactly.
def _fields(lang):
    L = lang.upper()   # 'EN' | 'DE'
    return {
        "Meaning_FA": "Meaning_FA",
        "word": f"Word_{L}",
        "sentences": f"Sentences_{L}",
        "Sentence_FA": "Sentence_FA",
        "Explanation": "Explanation",
        "Ex1": f"Ex1_{L}",
        "Ex2": f"Ex2_{L}",
        "Ex1_FA": "Ex1_FA",
        "Ex2_FA": "Ex2_FA",
        "Source": "Source",
    }

LANGS = {
    "en": {
        "model": "IELTS Vocab",
        "parent_deck": "IELTS Vocab",
        "tts": "en_US",
        "fields": _fields("en"),
    },
    "de": {
        "model": "German Vocab",
        "parent_deck": "German Vocab",
        "tts": "de_DE",
        "fields": _fields("de"),
    },
}
# collections whose drills answer in German (the data keeps the `en` key = German sentence)
DE_COLLECTIONS = {"ted-ed-de"}

# English stop words used only to pick highlight tokens; German has its own set below.
STOP_EN = {"to", "be", "do", "of", "the", "a", "an", "in", "on", "for", "at", "is", "are", "was", "were",
           "your", "yourself", "my", "one", "two", "somebody", "something", "it", "that", "this", "as",
           "and", "or", "with", "from", "out", "some", "any", "who", "which", "their", "its", "he", "she",
           "they", "we", "us", "me"}
STOP_DE = {"der", "die", "das", "ein", "eine", "einen", "einem", "eines", "und", "oder", "aber", "denn",
           "weil", "dass", "wenn", "mit", "auf", "im", "am", "an", "aus", "bei", "bei", "bei", "zu", "nach",
           "für", "von", "um", "den", "dem", "des", "ist", "sind", "bin", "bist", "hat", "hast", "haben",
           "war", "waren", "nicht", "ich", "du", "er", "sie", "es", "wir", "ihr", "mir", "dir", "uns", "mich",
           "dich", "auch", "noch", "schon", "wie", "was", "wer", "als", "so", "man", "mehr", "sehr", "nur"}

CSS = """
.card{--accent:#6366f1;--accent2:#0ea5e9;--ink:#0f172a;--muted:#64748b;--line:#e8e8f0;
  font-family:'Inter','Segoe UI',system-ui,-apple-system,Arial,sans-serif;
  font-size:18px;line-height:1.6;color:var(--ink);
  background:radial-gradient(120% 120% at 0% 0%, #f7f8ff 0%, #ffffff 45%);
  max-width:720px;margin:0 auto;padding:26px 24px;}
.front{min-height:46vh;display:flex;flex-direction:column;justify-content:center;gap:20px;}
.front .q{font-size:34px;font-weight:800;letter-spacing:-.5px;color:var(--ink);direction:rtl;text-align:right;
  font-family:'Vazirmatn','Noto Naskh Arabic',Tahoma,'Segoe UI',sans-serif;line-height:1.7;}
.front .sub{font-size:13px;color:var(--muted);letter-spacing:.6px;text-transform:uppercase;direction:ltr;text-align:left;}
.hr{height:3px;width:64px;border-radius:99px;background:linear-gradient(90deg,var(--accent),var(--accent2));margin:0 auto;}
.hw{display:flex;align-items:center;gap:12px;margin-bottom:6px;}
.hw .w{font-size:38px;font-weight:800;letter-spacing:-.6px;direction:ltr;
  background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent;line-height:1.2;}
.sec{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin-top:14px;
  box-shadow:0 1px 2px rgba(15,23,42,.04),0 8px 24px -16px rgba(15,23,42,.18);}
.lbl{font-size:11px;font-weight:700;letter-spacing:.8px;text-transform:uppercase;color:var(--accent);margin-bottom:8px;}
.en{direction:ltr;text-align:left;}
.fa{direction:rtl;text-align:right;font-family:'Vazirmatn','Noto Naskh Arabic',Tahoma,'Segoe UI',sans-serif;
  font-size:20px;line-height:2.05;color:#334155;}
.sentence{font-size:19px;color:#1e293b;}
.hl{background:linear-gradient(transparent 55%,#fde68a 55%);padding:0 2px;border-radius:2px;font-weight:600;}
.expl{font-size:16.5px;color:#334155;}
.expl .rel{color:var(--muted);}
.exitem{padding:8px 0;}
.exitem + .exitem{border-top:1px dashed var(--line);}
.n{display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:7px;
  background:#eef2ff;color:var(--accent);font-weight:800;font-size:13px;margin-right:6px;}
.src{margin-top:16px;font-size:12px;color:var(--muted);text-align:center;letter-spacing:.2px;}
button{border:none;background:#eef2ff;color:var(--accent);border-radius:99px;padding:3px 10px;font-size:12px;cursor:pointer;vertical-align:middle;}
button:active{transform:scale(.96);}
"""


def _front(cfg):
    hint = "which German word is this?" if cfg["tts"] == "de_DE" else "which English word is this?"
    return '<div class="q">{{Meaning_FA}}</div>\n<div class="sub">%s</div>' % hint


def _back(cfg):
    # %-formatting so Anki's literal {{field}} braces are not touched by f-string brace rules.
    t, F = cfg["tts"], cfg["fields"]
    return "".join([
        '<div class="hw"><span class="w">{{tts:%s:%s}}</span></div>\n' % (t, F["word"]),
        '<div class="hr"></div>\n',
        '<div class="sec"><div class="lbl">In the video</div>\n',
        '  <div class="en sentence">{{tts:%s:%s}}</div>\n' % (t, F["sentences"]),
        '  <div class="fa">{{Sentence_FA}}</div></div>\n',
        '<div class="sec"><div class="lbl">What it means here</div>\n',
        '  <div class="en expl">{{Explanation}}</div></div>\n',
        '<div class="sec"><div class="lbl">Examples</div>\n',
        '  <div class="exitem en"><span class="n">1</span> {{tts:%s:%s}}\n' % (t, F["Ex1"]),
        '     <div class="fa">{{Ex1_FA}}</div></div>\n',
        '  <div class="exitem en"><span class="n">2</span> {{tts:%s:%s}}\n' % (t, F["Ex2"]),
        '     <div class="fa">{{Ex2_FA}}</div></div></div>\n',
        '<div class="src">{{Source}}</div>',
    ])


def _in_order_fields(cfg):
    f = cfg["fields"]
    return ["Meaning_FA", f["word"], f["sentences"], "Sentence_FA",
            "Explanation", f["Ex1"], f["Ex1_FA"], f["Ex2"], f["Ex2_FA"], "Source"]


def cfg_for(lang):
    return LANGS["de" if lang == "de" else "en"]


def lang_for(drill, override=""):
    if override in ("en", "de"):
        return override
    coll = (drill or "").split("/")[0]
    return "de" if coll in DE_COLLECTIONS else "en"


# --------------------------------------------------------------------------- anki transport
def _call(action, params=None):
    payload = {"action": action, "v": 6}
    if params is not None:
        payload["params"] = params
    req = urllib.request.Request(ANKI, data=json.dumps(payload).encode())
    try:
        return json.load(urllib.request.urlopen(req, timeout=25))
    except Exception as e:
        sys.exit(f"AnkiConnect unreachable at {ANKI} ({e}). Is Anki running with the AnkiConnect addon?")


def _result(action, params=None):
    r = _call(action, params)
    if isinstance(r, dict) and r.get("error"):
        sys.exit(f"AnkiConnect {action} failed: {r['error']}")
    return r.get("result") if isinstance(r, dict) and "result" in r and "error" in r else r


def ensure_model(cfg, drill=None):
    names = _result("modelNames") or []
    model = cfg["model"]
    if model not in names:
        _call("createModel", {"modelName": model, "inOrderFields": _in_order_fields(cfg), "css": CSS,
                              "cardTemplates": [{"Name": "Card 1", "Front": _front(cfg), "Back": _back(cfg)}]})
        print(f"created note type '{model}'")
    else:
        _call("updateModelStyling", {"model": {"name": model, "css": CSS}})
        _call("updateModelTemplates", {"model": {"name": model, "templates": {"Card 1": {"Front": _front(cfg), "Back": _back(cfg)}}}})
        print(f"updated styling + template of '{model}'")
    if drill:
        words, _ = load_words(drill)
        print(_ensure_deck(deck_for(cfg, drill_title(words))))


# --------------------------------------------------------------------------- data parsing
def load_words(drill):
    if drill.endswith(".js"):
        drill = drill[:-3]
    path = DATA / f"{drill}.js"
    if not path.exists():
        sys.exit(f"no such drill: {path} (pass as <collection>/<id>)")
    s = path.read_text(encoding="utf8").strip()
    if s.startswith("DRILL("):
        s = s[s.index("{"): s.rindex("}") + 1]
    data = json.loads(s)
    words, order = {}, []
    for it in data.get("items", []):
        for wd in it.get("words", []):
            w = wd["w"]
            if w not in words:
                words[w] = {"w": w, "en": it["en"], "fa": it["fa"],
                            "m": wd.get("m", ""), "more": wd.get("more", ""),
                            "faM": wd.get("fa", ""), "title": data.get("title", drill)}
                order.append(w)
    return words, order


def _stem(t, lang):
    t = t.lower()
    if lang == "de":
        for suf in ("en", "em", "er", "es", "e"):   # light German ending strip; hl override is still the fallback
            if t.endswith(suf) and len(t) - len(suf) >= 3:
                return t[:-len(suf)]
        return t
    for suf in ("ing", "ies", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return (t[:-3] + "y") if suf == "ies" else t[:-len(suf)]
    return t if len(t) <= 4 else t[:len(t) - 2]


def _candidates(w, lang):
    stop = STOP_DE if lang == "de" else STOP_EN
    c = re.sub(r"\([^)]*\)", " ", w)
    toks = [t for t in re.split(r"[^A-Za-zÄÖÜäöüß]+", c) if len(t) >= 3 and t.lower() not in stop]
    return sorted(set(toks), key=len, reverse=True)


def highlight(sent, w, lang):
    for tok in _candidates(w, lang):
        m = re.search(r"\b" + re.escape(_stem(tok, lang)) + r"\w*", sent, re.IGNORECASE)
        if m:
            return sent[:m.start()] + '<span class="hl">' + m.group(0) + "</span>" + sent[m.end():]
    return sent


def build_expl(d):
    m = d["m"].strip()
    expl = (m[0].upper() + m[1:]).rstrip(".") + "." if m else ""
    if d["more"]:
        expl += " <span class='rel'>Collocations / related: " + d["more"] + ".</span>"
    return expl.strip()


# --------------------------------------------------------------------------- deck / labels
_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def drill_title(words):
    return next(iter(words.values()))["title"] if words else ""


def _video_of(title):
    """'ویدیوی ۲ — Is salt …?' -> (2, 'Is salt …?'); None when the drill is not a numbered video."""
    t = (title or "").strip()
    m = re.search(r"(?:ویدیوی|video)\D*?([۰-۹0-9]+)", t, re.IGNORECASE)
    if not m:
        return None
    parts = re.split(r"[—–]", t, maxsplit=1)
    eng = parts[1].strip() if len(parts) > 1 and parts[1].strip() else t
    return int(m.group(1).translate(_FA_DIGITS)), eng


def source_label(title):
    v = _video_of(title)
    return f"TED‑Ed · {v[1]} (video {v[0]})" if v else (title or "").strip()


def deck_for(cfg, title):
    """One subdeck per video, so a video's cards stay separate from every other video's."""
    parent = cfg["parent_deck"]
    v = _video_of(title)
    if not v:
        return parent
    name = re.sub(r"\s+", " ", f"{v[0]:03d} · {v[1]}").replace("::", "/").replace("\\", "/").strip()
    return f"{parent}::{name}"


def _ensure_deck(deck):
    if deck in (_result("deckNames") or []):
        return f"deck '{deck}' already exists"
    _call("createDeck", {"deck": deck})
    return f"created deck '{deck}'"


def deck_words(cfg):
    """Words already carded anywhere in this language's deck tree — a repeated word keeps its first video's card."""
    ids = _result("findNotes", {"query": f'"deck:{cfg["parent_deck"]}"'}) or []
    present = set()
    for i in range(0, len(ids), 200):
        for x in (_result("notesInfo", {"notes": ids[i:i + 200]}) or []):
            present.add(x["fields"][cfg["fields"]["word"]]["value"])
    return present


# --------------------------------------------------------------------------- commands
def cmd_list(drill, lang=""):
    cfg = cfg_for(lang_for(drill, lang))
    words, order = load_words(drill)
    title = drill_title(words)
    present = deck_words(cfg)
    todo = [w for w in order if w not in present]
    manifest = [{"w": w, "sentence": words[w]["en"], "sentence_fa": words[w]["fa"],
                 "meaning_fa": words[w]["faM"], "definition": words[w]["m"],
                 "more": words[w]["more"]} for w in todo]
    print(json.dumps({"drill": drill, "lang": cfg["tts"][:2], "title": title,
                      "deck": deck_for(cfg, title), "model": cfg["model"],
                      "total": len(order), "already_in_deck": len(present & set(order)),
                      "todo": len(todo), "words": manifest}, ensure_ascii=False, indent=2))


def cmd_add(drill, cards_file, lang=""):
    cfg = cfg_for(lang_for(drill, lang))
    tl = "de" if cfg is LANGS["de"] else "en"
    words, order = load_words(drill)
    title = drill_title(words) or drill
    source = source_label(title)
    deck = deck_for(cfg, title)
    print(_ensure_deck(deck))
    cards = json.loads(Path(cards_file).read_text(encoding="utf8"))
    present = deck_words(cfg)
    f = cfg["fields"]
    ok, skipped, missing_hl, errs = 0, 0, [], []
    for w, c in cards.items():
        if w not in words:
            errs.append((w, "not in this drill")); continue
        if w in present:
            skipped += 1; continue
        d = words[w]
        sent = c.get("hl") or highlight(d["en"], w, tl)
        if '<span class="hl">' not in sent:
            missing_hl.append(w)
        fields = {
            "Meaning_FA": c.get("fa") or d["faM"], f["word"]: w, f["sentences"]: sent, "Sentence_FA": d["fa"],
            "Explanation": c.get("expl") or build_expl(d),
            f["Ex1"]: c["ex1"][0], f["Ex1_FA"]: c["ex1"][1],
            f["Ex2"]: c["ex2"][0], f["Ex2_FA"]: c["ex2"][1],
            "Source": source,
        }
        r = _call("addNote", {"note": {"fields": fields, "modelName": cfg["model"], "deckName": deck}})
        if isinstance(r, dict) and r.get("error"):
            errs.append((w, r["error"]))
        else:
            ok += 1
    print(f"added {ok} to '{deck}' ({cfg['model']}), skipped {skipped} (already present), errors {len(errs)}")
    if missing_hl:
        print("no auto-highlight (pass an 'hl' override if you want the word marked):", ", ".join(missing_hl))
    for w, e in errs:
        print("  ERR", w, "->", e)


def main():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--lang", default="", choices=["", "en", "de"])
    ap.add_argument("-h", "--help", action="store_true")
    args, rest = ap.parse_known_args()
    if args.help or not rest:
        print(__doc__); sys.exit(0)
    cmd = rest[0]
    if cmd == "ensure-model":
        drill = rest[1] if len(rest) > 1 else None
        ensure_model(cfg_for(lang_for(drill or "", args.lang)), drill)
    elif cmd == "list" and len(rest) == 2:
        cmd_list(rest[1], args.lang)
    elif cmd == "add" and len(rest) == 3:
        cmd_add(rest[1], rest[2], args.lang)
    else:
        print(__doc__); sys.exit("bad args")


if __name__ == "__main__":
    main()
