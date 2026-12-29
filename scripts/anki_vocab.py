#!/usr/bin/env python3
"""Generate Anki vocabulary flashcards from a drill's explained words.

Reads an exercise at data/<collection>/<id>.js (the DRILL({ … }); file the in-app drills use),
pulls every word/expression in its `words` arrays, and creates one Anki note per word in that
video's own subdeck of the "IELTS Vocab" deck (e.g. "IELTS Vocab::002 · Is salt …?") using the
"IELTS Vocab" note type. Anki must be running with the AnkiConnect addon (http://localhost:8765).
Do NOT run `anki --version` — it spawns a clashing instance.

Subcommands:
  ensure-model [coll/id]     Create the note type if missing; (re)apply its CSS + card template.
                             With a drill, also create that video's subdeck.
  list <collection>/<id>     Print the words still needing a card, with their context, as JSON.
  add <collection>/<id> FILE Create the video's subdeck if needed and add the cards. Re-running is
                             safe (words already carded anywhere in the deck tree are skipped).

FILE is a JSON object mapping each word (exactly its `w` from the data file) to its examples:

  "invasive": {
    "ex1": ["Kudzu is an invasive plant…", "کودزو گیاهی مهاجم است…"],
    "ex2": ["The lionfish is invasive…",  "ماهی شیری گونه‌ای مهاجم است…"]
  }

  Optional per-word keys:
    "hl":   the whole "in the video" sentence with the target pre-wrapped in
            <span class="hl">…</span> — use only when auto-highlight misses (irregulars,
            phrase-starters). e.g. "long <span class=\"hl\">buried</span> in the earth…"
    "expl": override the explanation (default is built from the word's context definition `m`
            and collocations `more`, so it stays single-sense and faithful to the video).
    "fa":   override Meaning_FA (the card front). Anki refuses a note whose FIRST field duplicates
            another note's, so when two words share one Persian gloss ("to cause … to do" vs "to
            lead … to do" both = باعث شدن که) give the newcomer different wording here.

Each card: FRONT = the Persian meaning; BACK = headword (with an en_US TTS button), the video
sentence (highlighted + its own play button) and Persian meaning, the context-only meaning, then
two new examples (same sense, each a play button + Persian), and the video source.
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
MODEL = "IELTS Vocab"
PARENT_DECK = "IELTS Vocab"          # each video gets a subdeck: "IELTS Vocab::002 · <title>"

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


# --------------------------------------------------------------------------- model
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

FRONT = '<div class="q">{{Meaning_FA}}</div>\n<div class="sub">which English word is this?</div>'
BACK = (
 '<div class="hw"><span class="w">{{tts:en_US:Word_EN}}</span></div>\n'
 '<div class="hr"></div>\n'
 '<div class="sec"><div class="lbl">In the video</div>\n'
 '  <div class="en sentence">{{tts:en_US:Sentences_EN}}</div>\n'
 '  <div class="fa">{{Sentence_FA}}</div></div>\n'
 '<div class="sec"><div class="lbl">What it means here</div>\n'
 '  <div class="en expl">{{Explanation}}</div></div>\n'
 '<div class="sec"><div class="lbl">Examples</div>\n'
 '  <div class="exitem en"><span class="n">1</span> {{tts:en_US:Ex1_EN}}\n'
 '     <div class="fa">{{Ex1_FA}}</div></div>\n'
 '  <div class="exitem en"><span class="n">2</span> {{tts:en_US:Ex2_EN}}\n'
 '     <div class="fa">{{Ex2_FA}}</div></div></div>\n'
 '<div class="src">{{Source}}</div>'
)

FIELDS = ["Meaning_FA", "Word_EN", "Sentences_EN", "Sentence_FA",
          "Explanation", "Ex1_EN", "Ex1_FA", "Ex2_EN", "Ex2_FA", "Source"]


def ensure_model(drill=None):
    names = _result("modelNames") or []
    if MODEL not in names:
        _call("createModel", {"modelName": MODEL, "inOrderFields": FIELDS, "css": CSS,
                              "cardTemplates": [{"Name": "Card 1", "Front": FRONT, "Back": BACK}]})
        print(f"created note type '{MODEL}'")
    else:
        _call("updateModelStyling", {"model": {"name": MODEL, "css": CSS}})
        _call("updateModelTemplates", {"model": {"name": MODEL, "templates": {"Card 1": {"Front": FRONT, "Back": BACK}}}})
        print(f"updated styling + template of '{MODEL}'")
    if drill:
        print(_ensure_deck(deck_for(drill_title(load_words(drill)[0]))))


# --------------------------------------------------------------------------- data parsing
STOP = {"to", "be", "do", "of", "the", "a", "an", "in", "on", "for", "at", "is", "are", "was", "were",
        "your", "yourself", "my", "one", "two", "somebody", "something", "it", "that", "this", "as",
        "and", "or", "with", "from", "out", "some", "any", "who", "which", "their", "its", "he", "she",
        "they", "we", "us", "me"}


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


def _stem(t):
    t = t.lower()
    for suf in ("ing", "ies", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return (t[:-3] + "y") if suf == "ies" else t[:-len(suf)]
    return t if len(t) <= 4 else t[:len(t) - 2]


def _candidates(w):
    c = re.sub(r"\([^)]*\)", " ", w)
    toks = [t for t in re.split(r"[^A-Za-z]+", c) if len(t) >= 3 and t.lower() not in STOP]
    return sorted(set(toks), key=len, reverse=True)


def highlight(sent, w):
    for tok in _candidates(w):
        m = re.search(r"\b" + re.escape(_stem(tok)) + r"\w*", sent, re.IGNORECASE)
        if m:
            return sent[:m.start()] + '<span class="hl">' + m.group(0) + "</span>" + sent[m.end():]
    return sent


def build_expl(d):
    m = d["m"].strip()
    expl = (m[0].upper() + m[1:]).rstrip(".") + "." if m else ""
    if d["more"]:
        expl += " <span class='rel'>Collocations / related: " + d["more"] + ".</span>"
    return expl.strip()


def deck_words():
    """Words already carded anywhere in the deck tree — a repeated word keeps its first video's card."""
    ids = _result("findNotes", {"query": f'"deck:{PARENT_DECK}"'}) or []
    present = set()
    for i in range(0, len(ids), 200):
        for x in (_result("notesInfo", {"notes": ids[i:i + 200]}) or []):
            present.add(x["fields"]["Word_EN"]["value"])
    return present


# --------------------------------------------------------------------------- commands
def cmd_list(drill):
    words, order = load_words(drill)
    title = drill_title(words)
    present = deck_words()
    todo = [w for w in order if w not in present]
    manifest = [{"w": w, "sentence": words[w]["en"], "sentence_fa": words[w]["fa"],
                 "meaning_fa": words[w]["faM"], "definition": words[w]["m"],
                 "more": words[w]["more"]} for w in todo]
    print(json.dumps({"drill": drill, "lang": "en", "title": title,
                      "deck": deck_for(title), "model": MODEL,
                      "total": len(order), "already_in_deck": len(present & set(order)),
                      "todo": len(todo), "words": manifest}, ensure_ascii=False, indent=2))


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


def deck_for(title):
    """One subdeck per video, so a video's cards stay separate from every other video's."""
    v = _video_of(title)
    if not v:
        return PARENT_DECK
    name = re.sub(r"\s+", " ", f"{v[0]:03d} · {v[1]}").replace("::", "/").replace("\\", "/").strip()
    return f"{PARENT_DECK}::{name}"


def _ensure_deck(deck):
    if deck in (_result("deckNames") or []):
        return f"deck '{deck}' already exists"
    _call("createDeck", {"deck": deck})
    return f"created deck '{deck}'"


def cmd_add(drill, cards_file):
    words, order = load_words(drill)
    title = drill_title(words) or drill
    source = source_label(title)
    deck = deck_for(title)
    print(_ensure_deck(deck))
    cards = json.loads(Path(cards_file).read_text(encoding="utf8"))
    present = deck_words()
    ok, skipped, missing_hl, errs = 0, 0, [], []
    for w, c in cards.items():
        if w not in words:
            errs.append((w, "not in this drill")); continue
        if w in present:
            skipped += 1; continue
        d = words[w]
        sent = c.get("hl") or highlight(d["en"], w)
        if '<span class="hl">' not in sent:
            missing_hl.append(w)
        fields = {
            "Meaning_FA": c.get("fa") or d["faM"], "Word_EN": w, "Sentences_EN": sent, "Sentence_FA": d["fa"],
            "Explanation": c.get("expl") or build_expl(d),
            "Ex1_EN": c["ex1"][0], "Ex1_FA": c["ex1"][1],
            "Ex2_EN": c["ex2"][0], "Ex2_FA": c["ex2"][1],
            "Source": source,
        }
        r = _call("addNote", {"note": {"fields": fields, "modelName": MODEL, "deckName": deck}})
        if isinstance(r, dict) and r.get("error"):
            errs.append((w, r["error"]))
        else:
            ok += 1
    print(f"added {ok} to '{deck}' ({MODEL}), skipped {skipped} (already present), errors {len(errs)}")
    if missing_hl:
        print("no auto-highlight (pass an 'hl' override if you want the word marked):", ", ".join(missing_hl))
    for w, e in errs:
        print("  ERR", w, "->", e)


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--lang", choices=["en"])
    parser.add_argument("-h", "--help", action="store_true")
    args, a = parser.parse_known_args()
    if args.help or not a:
        print(__doc__); sys.exit(0)
    cmd = a[0]
    if cmd == "ensure-model" and len(a) <= 2:
        ensure_model(a[1] if len(a) > 1 else None)
    elif cmd == "list" and len(a) == 2:
        cmd_list(a[1])
    elif cmd == "add" and len(a) == 3:
        cmd_add(a[1], a[2])
    else:
        print(__doc__); sys.exit("bad args")


if __name__ == "__main__":
    main()
