"""Offline checks for the TED-Ed clip workflow. Run with python3 scripts/test_fa_clips.py."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

import numpy as np

import fa_clips as clips


class ClipTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        root = patch.object(clips, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.plan = self.root / "plan.json"
        self.output = self.root / "audio" / "teded" / "001-test"
        base = self.root / "persian-tts"
        (base / "teded").mkdir(parents=True)
        manifest = {}
        pulse = np.zeros(clips.RATE, dtype="<i2")
        pulse[3000:-3000] = 9000 * np.sin(.12 * np.arange(len(pulse) - 6000))
        for i in (1, 2):
            name = f"teded/001-test.part0{i}.txt"
            manifest[name] = dict(exercise="teded/001-test", first_item=2*i-1,
                                  clips=[f"{i}a.m4a", f"{i}b.m4a"])
            (base / name).write_text("سَلام <long pause>\n\nخُداحافِظ\n", encoding="utf-8")
            with wave.open(str((base / name).with_suffix(".wav")), "wb") as audio:
                audio.setparams((1, 2, clips.RATE, 0, "NONE", ""))
                audio.writeframes(pulse.tobytes() * 2)
        (base / "manifest.json").write_text(json.dumps(manifest))
        self.parts = clips.sources(1)
        words = [(.1, .9, " سلام"), (1.1, 1.9, " خداحافظ")]
        with patch.object(clips, "timestamps", return_value=words):
            clips.make_plan(self.parts, self.plan)

    def test_split_both_parts_and_preserve_installed_audio(self):
        ranges = list(clips.reviewed_ranges(self.parts, self.plan))
        self.assertEqual([r[1] for r in ranges], ["1a.m4a", "1b.m4a", "2a.m4a", "2b.m4a"])
        self.assertEqual([r[2] for r in ranges], [0, 1, 0, 1])
        clips.install(self.output, ranges)
        clips.verify(self.output, ranges)
        with self.assertRaisesRegex(ValueError, "Preserved"):
            clips.install(self.output, ranges)
        with self.assertRaisesRegex(ValueError, "Preserved"):
            clips.make_plan(self.parts, self.plan)
        (self.output / "1a.m4a").write_bytes(b"damaged")
        with self.assertRaises((ValueError, OSError)):
            clips.verify(self.output, ranges)

    def test_stale_plan_and_incomplete_recording(self):
        wav = self.root / self.parts[1]["wav"]
        wav.write_bytes(wav.read_bytes()[:-100])
        with self.assertRaisesRegex(ValueError, "changed"):
            list(clips.reviewed_ranges(clips.sources(1), self.plan))
        with self.assertRaisesRegex(ValueError, "truncated"):
            clips.read_audio(wav)

    def test_review_and_order(self):
        plan = json.loads(self.plan.read_text())
        for change, message in [({"review": ["pause"]}, "review"), ({"start": .5}, "order"),
                                ({"item": 3}, "order"), ({"end": 3}, "order")]:
            with self.subTest(change=change):
                data = json.loads(json.dumps(plan))
                data["items"][1].update(change)
                self.plan.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, message):
                    list(clips.reviewed_ranges(self.parts, self.plan))

    def test_failed_install_keeps_partial_files_out_of_app(self):
        ranges = list(clips.reviewed_ranges(self.parts, self.plan))
        with patch.object(clips, "encode", side_effect=[None, OSError("failed")]):
            with self.assertRaises(OSError):
                clips.install(self.output, ranges)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
