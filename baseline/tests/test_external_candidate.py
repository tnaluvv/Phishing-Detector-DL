import csv
import hashlib
import importlib
from pathlib import Path

import numpy as np
import pytest


@pytest.fixture
def scorer(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    return importlib.import_module("compare_external_candidate")


def write_rows(path, urls):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["url", "label", "source", "observed_at"])
        for url, label in urls:
            writer.writerow([url, label, "fixture", "2026-05-04"])
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("extra", [
    ("https://OFFICIAL.test/about#part", 0),  # Normalized duplicate.
    ("https://official.test/about", 1),       # Conflicting label.
    ("https://sub.official.com/path", 1),     # Different URL on the same domain.
    ("https://prior.com/new", 1),             # Previous study domain.
    ("https://accounts.google.com/path", 0),  # Reserved demonstration domain.
    ("httpx://invalid.test/", 1),
])
def test_cohort_is_rejected_as_a_whole(scorer, tmp_path, extra):
    path = tmp_path / "input.csv"
    fingerprint = write_rows(path, [("https://official.test/about", 0),
                                    ("https://official.com/report", 0),
                                    ("https://incident.test/login", 1), extra])
    with pytest.raises(ValueError):
        scorer.read_cohort(path, fingerprint, {"prior.com"})


def test_require_locked_bytes_and_both_reference_classes(scorer, tmp_path):
    path = tmp_path / "input.csv"
    fingerprint = write_rows(path, [("https://sample-a.test", 0), ("https://sample-b.test", 0)])
    with pytest.raises(ValueError, match="both classes"):
        scorer.read_cohort(path, fingerprint, set())
    with pytest.raises(ValueError, match="SHA-256"):
        scorer.read_cohort(path, "0" * 64, set())


def test_rates_count_abstentions_and_pair_same_rows(scorer):
    labels = np.array([1, 1, 1, 0, 0])
    old = np.array([0, 1, -1, 1, -1])
    new = np.array([1, 1, -1, 0, -1])
    result = scorer.summarize(np.ones(5, dtype=bool), labels, old, new)
    assert result["covered"] == 3
    assert result["coverage"] == 3 / 5
    assert result["classes"]["phishing"] == {"n": 3, "abstained": 1, "coverage": 2 / 3}
    assert result["baseline"]["detection_rate_all_phishing"] == 1 / 3
    assert result["candidate"]["detection_rate_all_phishing"] == 2 / 3
    assert result["baseline"]["false_alarm_rate_all_legitimate"] == 1 / 2
    assert result["candidate"]["false_alarm_rate_all_legitimate"] == 0
    assert result["paired_predictions"]["phishing"]["0_to_1"] == 1
    assert result["paired_predictions"]["legitimate"]["1_to_0"] == 1
    only_phishing = scorer.summarize(labels == 1, labels, old, new)
    assert only_phishing["candidate"]["false_alarm_rate_all_legitimate"] is None
    assert only_phishing["classes"]["legitimate"]["coverage"] is None
