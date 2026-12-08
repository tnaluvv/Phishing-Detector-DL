# URL Phishing Detector Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a reproducible offline command-line pipeline that trains, evaluates, and uses a URL phishing classifier.

**Architecture:** Share deterministic URL parsing and feature extraction between training and prediction. Validate CSV input and split by registered domain before fitting preprocessing. Select a classifier on validation data and reserve test data for a separate final evaluation command.

**Tech Stack:** Python 3.11+, scikit-learn, NumPy, tldextract, joblib, pytest; standard-library argparse and csv. Resolve compatible versions during setup and record exact installed versions in experiment metadata and a lock file.

**Spec:** `docs/design-proposal.md` (approved 2026-10-11).

## Global Constraints

- Accept a documented CSV format with `url` and `label` fields, where `0` means legitimate and `1` means phishing.
- Training and prediction must share the same feature implementation.
- No component in the first milestone will fetch submitted websites.
- Only locally produced, trusted model artifacts will be loaded.
- Synthetic fixture metrics are not research results.
- No minimum accuracy is promised before collecting and evaluating real data.
- Use English code, CLI output, and documentation; explain progress in Russian.
- Do not download a research dataset until its source and usage terms are documented.

## Review Focus

1. Unicode domains, IP literals, and invalid ports must parse consistently or fail clearly (Task 1).
2. Duplicate normalized URLs with contradictory labels must never silently survive (Task 2).
3. Too few independent domains or a single-class partition must stop training with a useful error (Task 2).
4. Reused output folders and incompatible artifacts must not overwrite experiments or produce plausible bogus predictions (Tasks 3 and 4).
5. Evaluation input must exactly match the saved test partition, preventing accidental evaluation on training records (Task 4).

## File map

- `pyproject.toml`, `requirements-lock.txt`: installable package, CLI entry point, verified dependencies.
- `src/phishing_detector/__init__.py`: package version.
- `src/phishing_detector/urls.py`: URL validation, normalization, domain grouping.
- `src/phishing_detector/features.py`: fixed numeric feature schema and extraction.
- `src/phishing_detector/data.py`: CSV validation and reproducible partitioning.
- `src/phishing_detector/training.py`: model fitting, validation selection, run manifest.
- `src/phishing_detector/artifacts.py`: versioned trusted-artifact loading.
- `src/phishing_detector/evaluation.py`: metrics, predictions, and error reports.
- `src/phishing_detector/cli.py`: argument parsing and readable command errors.
- `tests/test_urls.py`, `tests/test_features.py`, `tests/test_data.py`, `tests/test_training.py`, `tests/test_cli.py`: behavior and integration checks.
- `tests/fixtures/synthetic_urls.csv`: explicitly synthetic pipeline fixture.
- `docs/data-contract.md`, `docs/experiments.md`: input contract, reproduction, limitations.
- `.github/workflows/tests.yml`: package installation and test suite on Windows and Linux.

### Task 1: Offline URL validation and features

**Interfaces:** `normalize_url(raw: str) -> str`, `domain_group(url: str) -> str`, `extract_features(url: str) -> dict[str, float]`; export ordered `FEATURE_NAMES: tuple[str, ...]`.

- [ ] Write tests asserting HTTPS and host case normalization, fragment removal, path/query preservation, IDNA host conversion, IP handling, and rejection of missing hosts, control characters, unsupported schemes, invalid ports, and ambiguous backslashes. Preserve userinfo so its presence can be a feature.
- [ ] Define normalization: require explicit HTTP(S), strip outer whitespace, lowercase scheme/host, IDNA-encode DNS hosts, preserve path/query/userinfo and explicit ports; remove fragments. IPv6 serialization retains brackets.
- [ ] Add packaging and test dependencies in `pyproject.toml`; run `python -m pytest tests/test_urls.py tests/test_features.py -q` and confirm failure is due to missing implementation.
- [ ] Implement parsing via standard-library `urllib.parse` and `ipaddress`. Use tldextract with `suffix_list_urls=()` and `include_psl_private_domains=True`; use its bundled snapshot only. IPs and hosts without a registrable domain group by their normalized host. Record tldextract version and bundled snapshot hash in each run.
- [ ] Implement these features in fixed order: URL length, host length, path length, query length, digit count, hyphen count, dot count, at-sign count, query-parameter count, HTTPS flag, IP-host flag, userinfo flag. Counts use the normalized URL; query parameters count nonempty ampersand-separated items.
- [ ] Assert for `https://example.com/login?x=1`: `https == 1`, `has_ip == 0`, `query_parameter_count == 1`, and identical feature-key order for all inputs. Test invalid URLs fail before extraction and mock network access to fail if called.
- [ ] Run both test files; expect all tests to pass. Resolve and record dependency versions, then commit `feat: add offline URL validation and features`.

### Task 2: Dataset contract and domain-separated partitions

**Interfaces:** frozen `Record(url: str, label: int, group: str)` and `Dataset(records: tuple[Record, ...], sha256: str, duplicates_removed: int)` in `data.py`; `load_dataset(path: Path) -> Dataset`; `split_dataset(dataset: Dataset, seed: int = 42) -> dict[str, tuple[Record, ...]]` with keys `train`, `validation`, `test`.

- [ ] Write tests for BOM-prefixed UTF-8 CSVs, empty files, missing/duplicate column headers, blank cells, nonbinary labels, invalid URLs, duplicate URLs, and contradictory labels. Assert duplicate identical rows collapse to one; contradictory normalized rows raise `ValueError` with row context.
- [ ] Write split tests asserting pairwise-disjoint groups, exact record coverage, reproducibility for seed 42, and both labels in every partition. Include a private-suffix case so separate tenant domains stay independent.
- [ ] Run `python -m pytest tests/test_data.py -q`; expect failures for missing dataset interfaces.
- [ ] Implement CSV validation using Task 1 functions. Fingerprint sorted normalized `(url, label)` records with deterministic UTF-8 serialization; preserve a separate raw-file hash in the run manifest.
- [ ] Implement two seeded `GroupShuffleSplit` calls: reserve approximately 20% of groups as test, then 25% of remaining groups as validation (approximately 60/20/20 overall). Never retry seeds to obtain better metrics. Reject fewer than five groups or any partition lacking either label; explain that more independent data or an explicitly revised split configuration is needed.
- [ ] Add `docs/data-contract.md` with schema, normalization, labels, data-source provenance fields, and split limitations. Add a synthetic fixture with enough distinct domains of both labels to pass the fixed split; identify it as synthetic in documentation.
- [ ] Run `python -m pytest tests/test_data.py -q`; expect pass, then commit `feat: validate datasets and split by domain`.

### Task 3: Reproducible training and validation selection

**Interfaces:** `train(csv_path: Path, output_dir: Path, seed: int = 42, synthetic: bool = False) -> Path` returns `manifest.json` path. Artifacts module exports `load_model(path: Path) -> dict` with schema version 1, feature names, estimator, and manifest linkage.

- [ ] Write tests asserting one shared partition for all models, train-only preprocessing, deterministic winner selection, model save/load equivalence, no test-metric computation during training, and rejection of a nonempty output directory.
- [ ] Run `python -m pytest tests/test_training.py -q`; expect failures for missing training functions.
- [ ] Fit three candidates: `DummyClassifier(strategy='most_frequent')`; `Pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=seed))`; `RandomForestClassifier(n_estimators=200, random_state=seed, n_jobs=1)`. Construct pipelines with explicit named steps. Treat nonconvergence as a failed run, not a successful result.
- [ ] Select between logistic regression and random forest by validation F1, then recall, then a fixed logistic-regression-first tie break. Report the dummy baseline separately even if it outperforms a learned model. Keep default class decision rules; do not tune thresholds on test data or refit on validation data in this milestone.
- [ ] Save `model.joblib`, `manifest.json`, `validation-metrics.json`, and `splits.csv` under a new run directory. Include all candidate parameters/validation scores, schema version, seed, dataset hashes, split assignment hash, dependency/Python versions, package/Git revision when available, PSL snapshot hash, feature order, winner, and synthetic flag.
- [ ] Verify the test suite passes and repeated runs agree on partitions and predictions (artifact bytes need not match). Commit `feat: train and select reproducible phishing classifiers`.

### Task 4: CLI, final evaluation, and end-to-end checks

**Interfaces:** `evaluate(csv_path: Path, run_dir: Path) -> Path` returns report path; `predict(url: str, model_path: Path) -> dict` returns normalized URL, predicted label, and model identity. `cli.main(argv: list[str] | None = None) -> int` exposes console command `phishing-detector`.

- [ ] Write CLI integration tests using the synthetic fixture for `train --csv INPUT --output RUN --synthetic`, `evaluate --csv INPUT --run RUN`, and `predict --url URL --model RUN/model.joblib`. Assert missing model/invalid input returns exit code 2 with a readable message; no fabricated output.
- [ ] Add tests for unsupported artifact schema, mismatched features, changed dataset fingerprints, modified saved splits, and existing test reports. Check the model/manifest hashes before evaluation. Only evaluate the test rows from the recorded split; do not accept an arbitrary replacement test set in this milestone.
- [ ] Run `python -m pytest tests/test_cli.py -q`; expect failures for the missing CLI and evaluation implementation.
- [ ] Implement argparse commands and JSON outputs. Predict returns a class estimate with a limitation message, without a confidence percentage. Document that joblib loading requires trusted local artifacts; schema checks cannot make an untrusted pickle safe.
- [ ] Report precision, recall, F1, accuracy, class support, and a confusion matrix with fixed label order `[0, 1]`. Save `test-metrics.json`, `test-predictions.csv`, and `errors.csv` (URL, true label, predicted label). Refuse repeat evaluation if the test report exists; a new research run must be explicitly separate.
- [ ] Document install and commands in README and `docs/experiments.md`, including privacy of URL lists, trusted model loading, domain-based split caveats, and that fixture metrics do not establish real-world performance.
- [ ] Add Windows/Linux CI using Python 3.11 and the verified lock file. Run `python -m pytest -q`, the three CLI commands in a temporary run directory, and `git diff --check`; expect pass and internally consistent reports. CI status must be checked after pushing; do not claim it passed from local checks alone.
- [ ] Commit `feat: expose detector CLI and held-out evaluation` and review the full change against the approved design before integration.

## Research follow-up (separate from the software milestone)

Select a real labeled dataset after checking its source, collection methodology,
dates, redistribution terms, and suitability for URL-based detection. Run the
validated pipeline, analyze false positives/negatives, and report limitations.
Synthetic tests complete software verification only; they do not complete the
research success criteria or justify claims in the thesis.

## Execution handoff

Plan status: approved and executed natively on 2026-10-11. Task 1 (URL features),
Task 2 (data/splits), Task 3 (training), and Task 4 (CLI/evaluation) are implemented.
The checklists above retain the original plan; this completion note records actual
delivery. User additions: Pandas, Gradient Boosting, Streamlit and UCI PhiUSIIL;
Jupyter explicitly excluded. Python 3.12 replaces the initial 3.11 floor to match
the resolved dependency lock. Streamlit and importer tests extend verification.
Recommended method: native execution in this chat, because all four tasks share
URL, dataset, and model interfaces. Subagent-driven execution is an alternative
with separate implementer/reviewer contexts and greater coordination overhead.
