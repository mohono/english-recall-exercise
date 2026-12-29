"""Generate missing Persian TED-Ed WAVs with Gemini 3.8 Flash TTS and Tavi.

Run without arguments for an offline preview. --generate next records one
missing script. --generate all resumes the queue. Use only a Free Tier project.
"""
import argparse
import base64
import binascii
import http.client
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "persian-tts"
MODEL = "gemini-3.8-flash-tts"
VOICE = "Tavi"


class GenerationError(Exception):
    """A message safe to print without credentials or raw API responses."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api_key():
    # Read just one variable. Never execute .env or send other project secrets.
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    path = ROOT / ".env"
    if path.is_file():
        entries = re.findall(r"^[ \t]*(?:export[ \t]+)?GEMINI_API_KEY[ \t]*=[ \t]*(.*)$",
                             path.read_text(encoding="utf-8"), flags=re.M)
        if len(entries) > 1:
            raise GenerationError("Keep only one GEMINI_API_KEY entry in .env.")
        if entries:
            local = entries[0].split("#", 1)[0].strip().strip("\"'")
            if key and local and local != key:
                raise GenerationError("GEMINI_API_KEY differs between .env and the environment. "
                                      "Select a single Free Tier project.")
            key = local or key
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", key) or key == "your_key_here":
        raise GenerationError("Set GEMINI_API_KEY for one Free Tier project in the local .env file.")
    return key


def request(key, path, payload=None):
    # Respect system HTTPS settings without forwarding credentials or text to redirects.
    url = "https://generativelanguage.googleapis.com/v1beta/" + path
    body = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    req.add_unredirected_header("x-goog-api-key", key)
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(req, timeout=900 if body else 30) as response:
            if payload and payload.get("stream"):
                return streamed_wav(response)
            result = json.load(response)
        if not isinstance(result, dict):
            raise GenerationError("Unexpected response from Google.")
        return result
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 429:
            raise GenerationError("Quota reached. Check the project's rate limits and rerun after reset.") from None
        raise GenerationError(f"Google returned HTTP {exc.code} for {path.split('?')[0]}. "
                              "Check the project's access, model and voice in AI Studio.") from None
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise GenerationError(f"Google request failed ({type(exc).__name__}).") from None


def tavi_id(key):
    catalog = request(key, "voices?type=prebuilt&search=Tavi&page_size=100")
    matches = set()
    for voice in catalog.get("voices", []):
        display = voice.get("displayName") or voice.get("display_name")
        ident = voice.get("id") or voice.get("name", "").removeprefix("voices/")
        if ident and (display or ident).casefold() == VOICE.casefold():
            matches.add(ident)
    if len(matches) != 1 or catalog.get("nextPageToken") or catalog.get("next_page_token"):
        raise GenerationError("Couldn't uniquely confirm Tavi in this project's prebuilt voices.")
    return matches.pop()


def speech_request(transcript, style, voice_id):
    return {
        "model": MODEL,
        "store": False,
        "stream": True,
        "input": [{"type": "user_input", "content": [{
            "type": "text", "text": transcript,
            "annotations": [{"type": "speech_metadata", "style": style}],
        }]}],
        "response_format": {"type": "audio", "mime_type": "audio/l16", "sample_rate": 24000},
        "generation_config": {"speech_config": [{"voice": voice_id}]},
    }


def streamed_wav(response):
    # Gemini sends server-sent events with headerless, little-endian PCM.
    output = io.BytesIO()
    report_at = 60
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for line in response:
            if not line.startswith(b"data:"):
                continue
            raw = line[5:].strip()
            if raw == b"[DONE]":
                raise GenerationError("Stream ended without completion confirmation.")
            event = json.loads(raw)
            kind = event.get("event_type")
            if kind == "error":
                if event.get("error", {}).get("code") == 429:
                    raise GenerationError("Quota reached. Rerun after reset.")
                raise GenerationError("Gemini reported an error during speech generation.")
            if kind == "interaction.completed":
                if event.get("interaction", {}).get("status") != "completed" or not wav.getnframes():
                    raise GenerationError("Speech generation did not complete.")
                break
            delta = event.get("delta", {})
            if kind != "step.delta" or delta.get("type") != "audio":
                continue
            try:
                pcm = base64.b64decode(delta.get("data", ""), validate=True)
            except (binascii.Error, ValueError, TypeError):
                raise GenerationError("Invalid audio encoding.") from None
            if len(pcm) % 2:
                raise GenerationError("Incomplete audio sample.")
            wav.writeframesraw(pcm)
            if wav.getnframes() >= report_at * 24000:
                print(f"Received {report_at} seconds of audio.", flush=True)
                report_at += 60
        else:
            raise GenerationError("Audio stream interrupted. No WAV saved.")
    return output.getvalue()


def duration(source):
    try:
        with wave.open(source, "rb") as wav:
            frames = wav.getnframes()
            if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 24000):
                raise GenerationError("Expected 24 kHz mono 16-bit PCM.")
            if not frames or len(wav.readframes(frames)) != 2 * frames:
                raise GenerationError("Empty or truncated WAV.")
            return frames / wav.getframerate()
    except (wave.Error, EOFError):
        raise GenerationError("Invalid WAV header.") from None


def save_wav(target, data):
    seconds = duration(io.BytesIO(data))
    # Publish only a complete file. A simultaneous manual download wins.
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".wav") as temp:
        temp.write(data)
        temp.flush()
        os.fsync(temp.fileno())
        try:
            os.link(temp.name, target)
        except FileExistsError:
            raise GenerationError(f"An existing recording was preserved: {target.name}") from None
    return seconds


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", choices=("next", "all"),
                        help="send scripts to Google using a project you verified is Free Tier")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--lesson", type=int, help="select one lesson, including its parts")
    scope.add_argument("--lessons", type=int, nargs=2, metavar=("FIRST", "LAST"),
                       help="select an inclusive range in ascending order, including all parts")
    args = parser.parse_args(argv)
    if args.lessons and not 1 <= args.lessons[0] <= args.lessons[1]:
        parser.error("Use a positive lesson range in ascending order.")
    subprocess.run([sys.executable, str(ROOT / "scripts/fa-studio.py"), "--check"], check=True)
    style = (SCRIPTS / "style.txt").read_text(encoding="utf-8").strip()
    if not style:
        raise GenerationError("Missing voice directions in style.txt.")
    manifest = json.loads((SCRIPTS / "manifest.json").read_text(encoding="utf-8"))
    scripts = [SCRIPTS / name for name in sorted(manifest)]
    if args.lesson is not None or args.lessons:
        first, last = args.lessons or (args.lesson, args.lesson)
        scripts = [s for s in scripts if first <= int(s.name.split("-", 1)[0]) <= last]
    if not scripts:
        parser.error("Lesson not found.")
    pending = []
    for script in scripts:
        existing = list(script.parent.glob(script.stem + ".[wW][aA][vV]"))
        if existing:
            for path in existing:
                try:
                    duration(str(path))
                except GenerationError as exc:
                    raise GenerationError(f"Review {path.name}: {exc}") from None
        else:
            pending.append(script)
    print(f"{MODEL} / {VOICE} | {len(scripts) - len(pending)} existing, {len(pending)} missing")
    if not pending:
        return
    if not args.generate:
        print(f"Offline preview. Next recording: {pending[0].with_suffix('.wav').name}")
        return
    key = api_key()
    voice = tavi_id(key)
    queue = pending[:1] if args.generate == "next" else pending
    for i, script in enumerate(queue, 1):
        if i > 1:
            time.sleep(60)
        if any(script.parent.glob(script.stem + ".[wW][aA][vV]")):
            continue
        print(f"[{i}/{len(queue)}] {script.name}", flush=True)
        transcript = script.read_text(encoding="utf-8").strip()
        payload = speech_request(transcript, style, voice)
        data = request(key, "interactions", payload)
        seconds = save_wav(script.with_suffix(".wav"), data)
        print(f"Saved {seconds:.2f} seconds for review.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except GenerationError as exc:
        sys.exit(f"Paused. {exc}")
    except subprocess.CalledProcessError:
        sys.exit("Fix the failed script check first.")
