"""Offline CSV contract checks. Model parity is tested in notebook 05."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from predict import parse_events, predict_file


class HandoverTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "input.csv"
        self.dest = Path(tmp.name) / "output.csv"
        fake = patch("predict.load_detector", return_value=(lambda values: [0.5] * len(values), 0.5))
        self.load = fake.start()
        self.addCleanup(fake.stop)

    def test_event_formats(self):
        for text in ("E5 E22 E5", "[E5,E22,E5]", '["E5", "E22", "E5"]', "E5,E22,E5"):
            self.assertEqual(parse_events(text), "E5 E22 E5")
        for text in ("", "[]", "E1 bad", "[E2", "E3,,E5"):
            with self.assertRaises(ValueError):
                parse_events(text)

    def test_preserve_input_and_inclusive_threshold(self):
        rows = [["id", "url", "note"], ["001", "https://a.example/x,y", "Лог\n1"]]
        with self.src.open("w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows(rows)
        predict_file(self.src, self.dest)
        with self.dest.open(encoding="utf-8", newline="") as f:
            self.assertEqual(list(csv.reader(f)), [rows[0]+["score","alert"], rows[1]+["0.5","1"]])
        self.load.assert_called_once_with("url")

    def test_bad_headers(self):
        for line in ("", "id", "url,events", "url,url", "events,alert", "score,url"):
            self.src.write_text(line+"\n")
            with self.assertRaises(ValueError):
                predict_file(self.src, self.dest)
            self.assertFalse(self.dest.exists())

    def test_bad_row_keeps_old_output(self):
        self.dest.write_text("previous")
        for text in ("events\nE1\n[]", "url,id\n,007", "url\na,b"):
            self.src.write_text(text)
            with self.assertRaises(ValueError):
                predict_file(self.src, self.dest, overwrite=True)
            self.assertEqual(self.dest.read_text(), "previous")

    def test_protect_input(self):
        self.src.write_text("events\nE2 E3")
        with self.assertRaises(ValueError):
            predict_file(self.src, self.src, overwrite=True)
        predict_file(self.src, self.dest)
        with self.assertRaises(FileExistsError):
            predict_file(self.src, self.dest)
        self.load.assert_called_once_with("events")


if __name__ == "__main__":
    unittest.main()
