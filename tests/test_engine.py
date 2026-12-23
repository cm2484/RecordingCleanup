import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from RecordingCleanup import engine

class Retention(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        # Simulated time avoids touching filesystem ctime.
        self.now = time.time() + 7200
        self.rule = {"path": "/media/usb/movie/Test", "uuid": "test-uuid", "mode": "count", "count": 2, "days": 4}

    def tearDown(self):
        os.close(self.fd)
        self.tmp.cleanup()

    def rec(self, name, age, extras=True):
        p = self.root / (name + ".ts")
        p.write_bytes(b"video")
        stamp = int(self.now - age * 86400)
        os.utime(p, (stamp, stamp))
        if extras:
            (self.root / (name + ".ts.meta")).write_text("service\ntitle\ndescription\n%d\n" % stamp)
            (self.root / (name + ".eit")).write_bytes(b"event")
            (self.root / (name + ".ts.001")).write_bytes(b"part")
        return p

    def plan(self):
        return engine.choose(engine.enumerate_recordings(self.fd, self.now), self.rule, self.now)

    def test_count_counts_recordings_not_sidecars(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        self.assertEqual([r.name for r in self.plan()], ["one.ts"])
        self.assertEqual(len(self.plan()[0].members), 4)

    def test_age(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        self.rule["mode"] = "age"
        self.assertEqual([r.name for r in self.plan()], ["one.ts", "two.ts"])

    def test_combined_or(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        self.rule["mode"] = "both"
        self.assertEqual([r.name for r in self.plan()], ["one.ts", "two.ts"])

    def test_recent_files_are_protected(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        self.now = time.time()
        self.assertEqual(self.plan(), [])

    def test_symlink_and_nested_folder_ignored(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        (self.root / "evil.ts").symlink_to(self.root / "one.ts")
        (self.root / "sub").mkdir()
        (self.root / "sub" / "old.ts").write_bytes(b"untouched")
        self.assertEqual([r.name for r in self.plan()], ["one.ts"])

    def test_unrelated_file_not_deleted(self):
        self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        (self.root / "one.ts.unrelated").write_bytes(b"keep")
        with patch.object(engine, "open_rule", side_effect=lambda r: os.dup(self.fd)), patch.object(engine, "any_open", return_value=False):
            self.assertEqual(engine.apply(self.rule, lambda: True, lambda m: None, self.now), 1)
        self.assertFalse((self.root / "one.ts").exists())
        self.assertFalse((self.root / "one.ts.meta").exists())
        self.assertFalse((self.root / "one.eit").exists())
        self.assertFalse((self.root / "one.ts.001").exists())
        self.assertTrue((self.root / "one.ts.unrelated").exists())
        self.assertTrue((self.root / "two.ts").exists())

    def test_idle_false(self):
        self.rec("one", 9)
        self.assertEqual(engine.apply(self.rule, lambda: False, lambda m: None, self.now), 0)

    def test_open_file_skipped(self):
        p = self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        with p.open("rb") as f:
            self.assertTrue(engine.any_open(self.plan()[0]))
        with patch.object(engine, "open_rule", side_effect=lambda r: os.dup(self.fd)), patch.object(engine, "any_open", return_value=True):
            self.assertEqual(engine.apply(self.rule, lambda: True, lambda m: None, self.now), 0)
        self.assertTrue(p.exists())

    def test_changed_fingerprint_detected(self):
        p = self.rec("one", 9); self.rec("two", 7); self.rec("three", 2)
        r = self.plan()[0]
        p.write_bytes(b"changed")
        self.assertFalse(engine.still_current(self.fd, r))

    def test_wrong_uuid_rejected(self):
        with patch.object(engine, "mount_identity", return_value=("wrong", 1)):
            with self.assertRaisesRegex(ValueError, "UUID"):
                engine.open_rule(self.rule)

    def test_config_roundtrip_and_default(self):
        path = str(self.root / "settings.json")
        self.assertFalse(engine.load_config(path)["enabled"])
        cfg = {"enabled": False, "rules": [self.rule], "daily_time": "03:45"}
        engine.save_config(path, cfg)
        self.assertEqual(engine.load_config(path), cfg)

    def test_legacy_config_migrates(self):
        path = str(self.root / "settings.json")
        old = {"enabled": True, "rules": [self.rule]}
        engine.save_config(path, old)
        self.assertEqual(engine.load_config(path), dict(old, daily_time="02:00"))

    def test_daily_time_validation(self):
        for value in ("00:00", "02:00", "23:59"):
            self.assertEqual(engine.validate_daily_time(value), value)
        for value in ("24:00", "2:00", "02:60", "", None, 200):
            with self.assertRaises(ValueError):
                engine.validate_daily_time(value)

    def test_mount_root_rejected(self):
        with self.assertRaises(ValueError):
            engine.mount_identity(str(self.root))

    def test_invalid_zero_count(self):
        self.rule["count"] = 0
        with self.assertRaises(ValueError):
            engine.validate_rule(self.rule)

if __name__ == "__main__":
    unittest.main()
