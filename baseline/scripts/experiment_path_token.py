"""One paired PWD2021 validation experiment. Run from the repository root:

python scripts/experiment_path_token.py --output artifacts/research/path-token-v1
"""
import argparse
import csv
import hashlib
import json
import platform
import re
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import joblib
import numpy as np
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier

from phishing_detector.artifacts import file_hash, verified_run, write_json
from phishing_detector.coverage import training_coverage, unsupported_reason, url_category
from phishing_detector.data import Record
from phishing_detector.features import FEATURE_NAMES
from phishing_detector.metrics import matrix, scores
from phishing_detector.urls import normalize_url


TOKEN = re.compile(r"(?<![a-z0-9])(?:login|logon|signin|sign-in|auth|authenticate|account|verify|verification)(?![a-z0-9])")
FEATURE = "has_path_token"
FROZEN_MODEL = "6e45dd4b700bb565d598d90ad84f95e64040123cd0a9d86a9f1aa5c779b8a37c"
FROZEN_SPLITS = "f7a0002a7c20ce083bbb8b8147aa53cd410a65ab9c397c43c5e1c4a300f35527"


def has_path_token(url: str) -> bool:
    """Match a bounded authentication/account token in the once-decoded path."""
    return bool(TOKEN.search(unquote(urlsplit(normalize_url(url)).path).lower()))


def read_partitions(path, counts):
    # training.train writes train, validation, test in order, with unchanged row order.
    parts = {}
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        for name in ("train", "validation"):
            rows = []
            for row in islice(reader, counts[name]):
                if row["split"] != name:
                    raise ValueError(f"Unexpected split in the {name} block")
                rows.append(Record(row["url"], int(row["label"]), row["group"]))
            if len(rows) != counts[name]:
                raise ValueError(f"Incomplete {name} block")
            parts[name] = rows
    return parts


def partition_details(rows):
    digest = hashlib.sha256()
    for row in rows:
        line = json.dumps([row.url, row.label, row.group], ensure_ascii=False, separators=(",", ":"))
        digest.update((line + "\n").encode())
    return {
        "n": len(rows),
        "phishing": sum(r.label for r in rows),
        "legitimate": sum(r.label == 0 for r in rows),
        "independent_domains": len({r.group for r in rows}),
        "ordered_records_sha256": digest.hexdigest(),
    }


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def metrics(y, p):
    tn = int(np.sum((y == 0) & (p == 0)))
    fp = int(np.sum((y == 0) & (p == 1)))
    fn = int(np.sum((y == 1) & (p == 0)))
    tp = int(np.sum((y == 1) & (p == 1)))
    return {"tn": tn, "fp": fp, "fn": fn, "tp": tp, "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn), "fpr": ratio(fp, tn + fp)}


def compare(mask, covered, y, baseline, candidate):
    selected = mask & covered
    y, baseline, candidate = y[selected], baseline[selected], candidate[selected]
    transitions = {}
    for label, name in ((0, "legitimate"), (1, "phishing")):
        transitions[name] = {
            f"{old}_to_{new}": int(np.sum((y == label) & (baseline == old) & (candidate == new)))
            for old in (0, 1) for new in (0, 1)
        }
    return {
        "n": int(mask.sum()), "covered": len(y), "coverage": ratio(len(y), int(mask.sum())),
        "baseline": metrics(y, baseline), "candidate": metrics(y, candidate),
        "paired_predictions": transitions,
    }


def run(baseline_dir: Path, output: Path):
    baseline_dir, output = baseline_dir.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(baseline_dir):
        raise ValueError("Choose a new output directory outside the frozen baseline")
    manifest, payload = verified_run(baseline_dir)
    if manifest["model_sha256"] != FROZEN_MODEL or manifest["split_sha256"] != FROZEN_SPLITS:
        raise ValueError("This experiment requires the frozen PWD2021 v2 model and splits")
    baseline = payload["estimator"]
    if not isinstance(baseline, RandomForestClassifier) or baseline.get_params() != manifest["parameters"]["random_forest"]:
        raise ValueError("Unexpected frozen estimator or parameters")

    parts = read_partitions(baseline_dir / "splits.csv", manifest["split_counts"])
    train, validation = parts["train"], parts["validation"]
    if {r.group for r in train} & {r.group for r in validation}:
        raise ValueError("A domain group occurs in both train and validation")
    coverage = training_coverage(train)
    if coverage != manifest["training_coverage"]:
        raise ValueError("Reconstructed training coverage differs from the baseline")
    covered = np.array([unsupported_reason(r.url, coverage) is None for r in validation])
    val_matrix = np.asarray(matrix(validation))
    y = np.array([r.label for r in validation])
    old = baseline.predict(val_matrix)
    if scores(y, old) != manifest["validation_metrics"]["random_forest"]:
        raise ValueError("Frozen predictions do not reproduce the manifest's validation metrics")

    token = np.array([has_path_token(r.url) for r in validation])
    train_token = np.array([has_path_token(r.url) for r in train])
    candidate = clone(baseline)
    candidate.fit(np.column_stack((matrix(train), train_token)), [r.label for r in train])
    new = np.full(len(y), -1, dtype=int)
    new[covered] = candidate.predict(np.column_stack((val_matrix[covered], token[covered])))
    path = np.array([url_category(r.url) == "path" for r in validation])
    masks = {"overall": np.ones(len(y), dtype=bool), "nonroot_path_no_query": path,
             "token_present": token, "token_absent": ~token,
             "nonroot_path_no_query_token_present": path & token,
             "nonroot_path_no_query_token_absent": path & ~token}
    strata = {name: compare(mask, covered, y, old, new) for name, mask in masks.items()}
    # Both estimators use the frozen support rule; a -1 denotes an abstention.
    old_masked = np.where(covered, old, -1)
    overall, paths = strata["overall"], strata["nonroot_path_no_query"]
    checks = {
        "higher_nonroot_path_no_query_tp": paths["candidate"]["tp"] > paths["baseline"]["tp"],
        "higher_overall_f1": overall["candidate"]["f1"] > overall["baseline"]["f1"],
        "no_increase_in_overall_fp": overall["candidate"]["fp"] <= overall["baseline"]["fp"],
        "identical_abstentions": bool(np.array_equal(old_masked == -1, new == -1)),
    }
    provenance = {
        "dataset_sha256": manifest["dataset_sha256"], "split_sha256": FROZEN_SPLITS,
        "baseline_model_sha256": FROZEN_MODEL, "baseline_manifest_sha256": file_hash(baseline_dir / "manifest.json"),
        "experiment_script_sha256": file_hash(Path(__file__)),
        "preprocessing_version": manifest["preprocessing_version"],
        "python": platform.python_version(), "verified_baseline_dependencies": manifest["dependencies"],
    }
    feature = {"name": FEATURE, "regex": TOKEN.pattern,
               "input": "unquote(urlsplit(normalize_url(url)).path).lower()", "encoding": "0 or 1"}
    report = {
        "experiment": "pwd2021-v2-path-token-v1", "decision_partition": "validation",
        "decision_rule": "estimator.predict (unchanged)", "provenance": provenance,
        "parameters": candidate.get_params(), "feature_names": [*FEATURE_NAMES, FEATURE], "added_feature": feature,
        "partitions": {name: partition_details(rows) for name, rows in parts.items()},
        "training_token_present": int(train_token.sum()), "training_coverage": coverage,
        "coverage_rule": "At least five training domain groups per class in the URL category.",
        "frozen_validation_metrics_reproduced": True, "strata": strata,
        "gate": {"checks": checks, "passed": all(checks.values())},
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        bundle = Path(staging) / "run"
        bundle.mkdir()
        model_path = bundle / "research-candidate.joblib"
        joblib.dump({"research_schema": "pwd2021-v2-path-token-v1", "estimator": candidate,
                     "feature_names": report["feature_names"], "added_feature": feature,
                     "training_coverage": coverage, "provenance": provenance}, model_path, compress=3)
        report["candidate_model_sha256"] = file_hash(model_path)
        write_json(bundle / "validation-report.json", report)
        bundle.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare one path-token candidate on frozen validation rows.")
    parser.add_argument("--baseline", type=Path, default=Path("artifacts/pwd2021-v2"))
    parser.add_argument("--output", type=Path, required=True, help="New directory for the report and research model")
    args = parser.parse_args()
    result = run(args.baseline, args.output)
    print(json.dumps({"report": str(args.output / "validation-report.json"), "gate": result["gate"],
                      "overall": result["strata"]["overall"]}, indent=2))
