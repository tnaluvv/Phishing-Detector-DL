"""Check portability and fail-closed behavior without fitting or scoring."""
import json
import tempfile
import unittest
from pathlib import Path

from experiment_io import fingerprint, freeze, require_replay, require_hash


class FrozenRunTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)

    def test_legacy_line_endings(self):
        for name in ("hdfs_gru.py", "url_cnn.py", "url_split.csv", "hdfs_blocks.csv",
                     "hdfs_thresholds.json"):
            p = self.folder / name
            p.write_bytes(b"alpha\nbeta\n\r\n")
            expected = fingerprint(p)
            for newline in (b"\n", b"\r\n"):
                p.write_bytes(newline.join([b"alpha", b"beta", b"", b""]))
                require_hash(p, expected)
            p.write_bytes(b"changed\nbeta\n\n")
            with self.assertRaises(ValueError):
                require_hash(p, expected)

    def test_published_modules_match_legacy_checkpoint(self):
        for name in ("url_cnn.py", "hdfs_gru.py"):
            p = self.folder / name
            p.write_bytes(b"call()\n\r\n")
            expected = fingerprint(p)
            for newline in (b"\n", b"\r\n"):
                p.write_bytes(b"call()" + newline)
                require_hash(p, expected)
            p.write_bytes(b"other()\n")
            with self.assertRaises(ValueError):
                require_hash(p, expected)

    def test_binary_hash_is_strict(self):
        p = self.folder / "cnn.pt"
        p.write_bytes(b"a\r\nb")
        expected = fingerprint(p)
        p.write_bytes(b"a\nb")
        self.assertNotEqual(fingerprint(p), expected)

    def test_missing_frozen_file_stops_replay(self):
        files = [self.folder / "missing.pt"]
        require_replay(files, False)
        with self.assertRaises(FileNotFoundError):
            require_replay(files, True)

    def test_locked_values_remain_exact(self):
        p = self.folder / "lock.json"
        original = {"model": {"threshold": 0.4, "sha256": "abc"}}
        freeze(p, original)
        before = p.read_bytes()
        trial = json.loads(p.read_text())
        trial["model"]["threshold"] += 1e-8
        self.assertEqual(freeze(p, trial), original)
        for field, bad in [("sha256", "xyz"), ("threshold", 0.5)]:
            with self.assertRaises(ValueError):
                freeze(p, {"model": {**original["model"], field: bad}})
        self.assertEqual(p.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
