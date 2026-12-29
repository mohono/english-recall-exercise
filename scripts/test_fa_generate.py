"""Offline checks for the Gemini recorder. Run with python3 scripts/test_fa_generate.py."""
import base64
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import wave

import fa_generate as recorder


def events(*data):
    return io.BytesIO(b"".join(b"data: " + json.dumps(item).encode() + b"\r\n\r\n"
                               for item in data))


def audio(samples):
    return {"event_type": "step.delta",
            "delta": {"type": "audio", "data": base64.b64encode(samples).decode()}}


DONE = {"event_type": "interaction.completed", "interaction": {"status": "completed"}}


class RecorderTests(unittest.TestCase):
    def test_new_lesson_requires_tavi_before_sending_text(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(recorder, "SCRIPTS", Path(tmp)), \
                patch("subprocess.run"), patch.object(recorder, "api_key", return_value="dummy"), \
                patch.object(recorder, "request") as request, patch("sys.stdout", new=io.StringIO()):
            root = Path(tmp)
            script = root / "teded" / "071-test.txt"
            script.parent.mkdir()
            script.write_text("سَلام <long pause>\n\nخُداحافِظ", encoding="utf-8")
            (root / "style.txt").write_text("Read the vowel marks.")
            (root / "manifest.json").write_text(json.dumps({"teded/071-test.txt": {}}))
            args = ["--lesson", "71", "--generate", "all"]
            other = {"displayName": "Another voice", "id": "other"}
            tavi = {"displayName": "Tavi", "id": "tavi-id"}
            for catalog in ([other], [tavi, dict(tavi, id="second-id")]):
                request.reset_mock()
                request.return_value = {"voices": catalog}
                with self.assertRaisesRegex(recorder.GenerationError, "Tavi"):
                    recorder.main(args)
                request.assert_called_once_with("dummy", "voices?type=prebuilt&search=Tavi&page_size=100")
                self.assertFalse(script.with_suffix(".wav").exists())

            wav = recorder.streamed_wav(events(audio(b"\x01\x00"), DONE))
            request.reset_mock()
            request.side_effect = [{"voices": [other, tavi]}, wav]
            recorder.main(args)
            self.assertEqual(request.call_count, 2)
            key, endpoint, payload = request.call_args.args
            self.assertEqual((key, endpoint), ("dummy", "interactions"))
            self.assertEqual(payload["model"], "gemini-3.8-flash-tts")
            self.assertEqual(payload["generation_config"]["speech_config"], [{"voice": "tavi-id"}])
            prompt = payload["input"][0]["content"][0]
            self.assertEqual(prompt["text"], script.read_text(encoding="utf-8"))
            self.assertEqual(prompt["annotations"][0]["style"], "Read the vowel marks.")
            self.assertEqual(script.with_suffix(".wav").read_bytes(), wav)

    def test_range_skips_existing_and_preserves_manual_lessons(self):
        names = ["055-manual", "054-last", "049-test.part02", "049-test.part01",
                 "039-done", "038-first", "037-earlier"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "style.txt").write_text("Test")
            (root / "manifest.json").write_text(json.dumps({n + ".txt": {} for n in names}))
            for name in names:
                (root / (name + ".txt")).write_text(name)
            wav = recorder.streamed_wav(events(audio(b"\x00\x01"), DONE))
            (root / "039-done.wav").write_bytes(wav)
            with patch.object(recorder, "SCRIPTS", root), patch("subprocess.run"), \
                    patch.object(recorder, "api_key", return_value="dummy"), \
                    patch.object(recorder, "tavi_id", return_value="test-voice"), \
                    patch.object(recorder, "request", return_value=wav) as request, \
                    patch("time.sleep"), patch("sys.stdout", new=io.StringIO()):
                for _ in range(2):
                    recorder.main(["--lessons", "38", "54", "--generate", "all"])
            sent = [call.args[2]["input"][0]["content"][0]["text"] for call in request.call_args_list]
            self.assertEqual(sent, ["038-first", "049-test.part01", "049-test.part02", "054-last"])
            self.assertFalse((root / "055-manual.wav").exists())

    def test_only_one_project(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(recorder, "ROOT", Path(tmp)), \
                patch.dict(os.environ, {}, clear=True):
            env = Path(tmp) / ".env"
            env.write_text('GEMINI_API_KEY="test-value"\n')
            self.assertEqual(recorder.api_key(), "test-value")
            os.environ["GEMINI_API_KEY"] = "different"
            with self.assertRaises(recorder.GenerationError):
                recorder.api_key()
            del os.environ["GEMINI_API_KEY"]
            env.write_text("GEMINI_API_KEY=one\nGEMINI_API_KEY=two\n")
            with self.assertRaises(recorder.GenerationError):
                recorder.api_key()

    def test_tavi_and_separate_instructions(self):
        catalog = {"voices": [{"displayName": "Tavi", "id": "test-voice"}]}
        with patch.object(recorder, "request", return_value=catalog):
            voice = recorder.tavi_id("test")
            self.assertEqual(voice, "test-voice")
            catalog["voices"].clear()
            with self.assertRaises(recorder.GenerationError):
                recorder.tavi_id("test")
        transcript = "سَلام <long pause>\n\nخُداحافِظ"
        body = recorder.speech_request(transcript, "Read slowly.", voice)
        self.assertTrue(body["stream"])
        self.assertFalse(body["store"])
        self.assertEqual(body["generation_config"]["speech_config"], [{"voice": voice}])
        part = body["input"][0]["content"][0]
        self.assertEqual(part["text"], transcript)
        self.assertEqual(part["annotations"][0]["style"], "Read slowly.")

    def test_stream_and_no_overwrite(self):
        chunks = [b"\x01\x00" * 8000, b"\x02\x00" * 16000]
        result = recorder.streamed_wav(events(audio(chunks[0]), audio(chunks[1]), DONE))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lesson.wav"
            self.assertEqual(recorder.save_wav(path, result), 1)
            with self.assertRaises(recorder.GenerationError):
                recorder.save_wav(path, recorder.streamed_wav(events(audio(chunks[0]), DONE)))
            with wave.open(str(path)) as wav:
                self.assertEqual(wav.readframes(24000), b"".join(chunks))

    def test_reject_incomplete_audio(self):
        chunk = audio(b"\x01\x00")
        for stream in (events(chunk), events(DONE), events(audio(b"x"), DONE),
                       events(chunk, {"event_type": "error", "error": {"code": 429}}),
                       events(chunk, {"event_type": "interaction.completed",
                                      "interaction": {"status": "incomplete"}})):
            with self.assertRaises(recorder.GenerationError):
                recorder.streamed_wav(stream)

    @patch("urllib.request.build_opener")
    def test_no_retry_or_key_in_url_or_error(self, build):
        send = build.return_value.open
        send.side_effect = urllib.error.HTTPError("url", 429, "private-value", {}, io.BytesIO())
        with self.assertRaisesRegex(recorder.GenerationError, "Quota") as error:
            recorder.request("private-value", "interactions", {"stream": True})
        send.assert_called_once()
        req = send.call_args.args[0]
        self.assertNotIn("private-value", req.full_url)
        self.assertNotIn("private-value", str(error.exception))
        self.assertEqual(req.get_header("X-goog-api-key"), "private-value")


if __name__ == "__main__":
    unittest.main()
