"""Compare the two frozen research artifacts on a locked external CSV, offline.

Run from the repository root. Exact-run replay requires the original candidate
validation report and the model bytes it fingerprints.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier

import experiment_path_token as experiment
from phishing_detector.artifacts import file_hash, verified_run, write_json
from phishing_detector.coverage import url_category, unsupported_reason
from phishing_detector.evaluation import predict_labels
from phishing_detector.external_evaluation import _read_observations, _summarize_sources
from phishing_detector.features import FEATURE_NAMES, extract_features
from phishing_detector.import_pwd2021 import EXCLUDED_DOMAINS
from phishing_detector.urls import domain_group


BASELINE = Path("artifacts/pwd2021-v2")
CANDIDATE = Path("artifacts/research/path-token-v1")
JANUARY = Path("data/processed/external-pilot-2026.csv")
JANUARY_SHA256 = "fd14e48c30a3339cc11c266367c39985600186d5b6046a630f6a44961dc17f79"
VALIDATION_SHA256 = "fc6b68957dc02859c7a1c9309aab087c297c051305803b497a67628a01819501"


def checked_bytes(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected.lower():
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return raw


def frozen_models():
    report = json.loads(checked_bytes(CANDIDATE / "validation-report.json", VALIDATION_SHA256))
    provenance = report["provenance"]
    if (not report["gate"]["passed"] or not all(report["gate"]["checks"].values())
            or file_hash(BASELINE / "manifest.json") != provenance["baseline_manifest_sha256"]
            or file_hash(Path(experiment.__file__)) != provenance["experiment_script_sha256"]):
        raise ValueError("Frozen validation gate, baseline manifest or feature implementation differs")
    manifest, baseline = verified_run(BASELINE)
    model_path = CANDIDATE / "research-candidate.joblib"
    if (file_hash(model_path) != report["candidate_model_sha256"]
            or manifest["model_sha256"] != experiment.FROZEN_MODEL
            or manifest["split_sha256"] != experiment.FROZEN_SPLITS
            or manifest["dataset_sha256"] != provenance["dataset_sha256"]):
        raise ValueError("Frozen estimator or dataset fingerprint differs")
    candidate = joblib.load(model_path)
    names = [*FEATURE_NAMES, experiment.FEATURE]
    if (candidate["research_schema"] != report["experiment"]
            or candidate["feature_names"] != names or report["feature_names"] != names
            or candidate["provenance"] != provenance
            or candidate["added_feature"] != report["added_feature"]
            or candidate["training_coverage"] != report["training_coverage"]
            or candidate["training_coverage"] != manifest["training_coverage"]
            or not isinstance(candidate["estimator"], RandomForestClassifier)
            or candidate["estimator"].n_features_in_ != len(names)
            or candidate["estimator"].get_params() != baseline["estimator"].get_params()):
        raise ValueError("Frozen candidate parameters, input contract or provenance differs")
    return manifest, baseline, candidate["estimator"], report


def previous_observations():
    january = _read_observations(checked_bytes(JANUARY, JANUARY_SHA256))
    urls = set(january)
    groups = {domain_group(url) for url in january}
    with (BASELINE / "splits.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            # The verified split contains canonical URL and registered-domain values.
            urls.add(row["url"])
            groups.add(row["group"])
    return groups, urls


def read_cohort(path, expected, previous_domains, previous_urls=frozenset()):
    grouped = _read_observations(checked_bytes(path, expected))
    rows, domains = [], set()
    for url, matches in grouped.items():
        group = domain_group(url)
        if len(matches) != 1 or group in domains:
            raise ValueError("Duplicate normalized URL or registered domain in locked cohort")
        if url in previous_urls or group in previous_domains or group in EXCLUDED_DOMAINS:
            raise ValueError("Overlap with PWD2021, a reserved domain or the January pilot")
        rows.append(matches[0])
        domains.add(group)
    if {row.label for row in rows} != {0, 1}:
        raise ValueError("Locked cohort requires both classes")
    return rows


def summarize(mask, y, old, new):
    covered = old != -1
    result = experiment.compare(mask, covered, y, old, new)
    classes = {}
    for label, name in ((0, "legitimate"), (1, "phishing")):
        members = mask & (y == label)
        n = int(members.sum())
        abstained = int((members & ~covered).sum())
        classes[name] = {"n": n, "abstained": abstained, "coverage": experiment.ratio(n - abstained, n)}
    result["classes"] = classes
    for name in ("baseline", "candidate"):
        metrics = result[name]
        metrics["detection_rate_all_phishing"] = experiment.ratio(metrics["tp"], classes["phishing"]["n"])
        metrics["false_alarm_rate_all_legitimate"] = experiment.ratio(metrics["fp"], classes["legitimate"]["n"])
        metrics["precision"] = experiment.ratio(metrics["tp"], metrics["tp"] + metrics["fp"])
        metrics["accuracy"] = experiment.ratio(metrics["tp"] + metrics["tn"], result["covered"])
    return result


def score(rows, manifest, baseline, candidate):
    urls = [row.url for row in rows]
    baseline_labels = predict_labels(urls, manifest, baseline)
    old = np.array([-1 if label is None else label for label in baseline_labels])
    y = np.array([row.label for row in rows])
    token = np.array([experiment.has_path_token(url) for url in urls])
    category = np.array([url_category(url) for url in urls])
    # Use the verified candidate's identical training support rule.
    covered = np.array([unsupported_reason(url, manifest["training_coverage"]) is None for url in urls])
    if not np.array_equal(covered, old != -1):
        raise ValueError("The two support rules produce different abstentions")
    new = np.full(len(y), -1, dtype=int)
    if covered.any():
        features = [list(extract_features(urls[i]).values()) for i in np.flatnonzero(covered)]
        new[covered] = candidate.predict(np.column_stack((features, token[covered])))
    path = category == "path"
    masks = {"overall": np.ones(len(y), dtype=bool), "root": category == "root",
             "nonroot_path_no_query": path, "query": category == "query",
             "token_present": token, "token_absent": ~token, "legitimate_token_present": (y == 0) & token,
             "nonroot_path_no_query_token_present": path & token, "nonroot_path_no_query_token_absent": path & ~token}
    strata = {name: summarize(mask, y, old, new) for name, mask in masks.items()}
    return strata, zip(rows, category, token, old, new, strict=True)


def run(csv_path, sha256, output):
    output = output.resolve()
    research = Path("artifacts/research").resolve()
    if (output.exists() or not output.is_relative_to(research) or output == research
            or output.is_relative_to(CANDIDATE.resolve())):
        raise ValueError("Choose a new output directory under artifacts/research outside the frozen candidate")
    manifest, baseline, candidate, validation = frozen_models()
    groups, urls = previous_observations()
    rows = read_cohort(csv_path, sha256, groups, urls)
    strata, details = score(rows, manifest, baseline, candidate)
    report = {
        "experiment": validation["experiment"], "input_sha256": sha256.lower(),
        "candidate_model_sha256": validation["candidate_model_sha256"], "validation_report_sha256": VALIDATION_SHA256,
        "january_input_sha256": JANUARY_SHA256, "scorer_sha256": file_hash(Path(__file__)),
        "model_provenance": validation["provenance"], "input_rows": len(rows),
        "distinct_registered_domains": len({domain_group(row.url) for row in rows}),
        "previous_url_or_domain_overlaps": 0, "sources": _summarize_sources(rows), "strata": strata,
        "metrics_scope": "Paired predictions and model precision, recall, F1, FPR and accuracy use covered rows. "
                         "Detection and false alarm rates include all members of the respective reference class.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        folder = Path(staging) / "completed"
        folder.mkdir()
        verdicts = {-1: "inconclusive", 0: "legitimate", 1: "phishing"}
        with (folder / "predictions.csv").open("x", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["input_row", "url", "label", "source", "observed_at", "group", "category",
                             "has_path_token", "baseline", "candidate"])
            for row, category, token, old, new in details:
                writer.writerow([row.row, row.url, row.label, row.source, row.observed_at, domain_group(row.url),
                                 category, int(token), verdicts[old], verdicts[new]])
        report["predictions_sha256"] = file_hash(folder / "predictions.csv")
        write_json(folder / "report.json", report)
        folder.rename(output)
    return output / "report.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="CSV SHA-256 from the frozen collection metadata")
    parser.add_argument("--output", type=Path, required=True, help="New directory below artifacts/research")
    args = parser.parse_args()
    print(run(args.csv, args.sha256, args.output))
