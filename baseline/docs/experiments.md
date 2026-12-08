# Reproducing experiments

Use Python 3.12 and `requirements-lock.txt`. Each run needs a new or empty output
directory. The current experiment uses `data/processed/pwd2021-v2.csv` and
`artifacts/pwd2021-v2`; see the [README](../README.md) for preparation commands.
The [data contract](data-contract.md) defines labels, import audits, reserved
domain groups and URL preprocessing version 2.

## Training and selection

The default seed is 42. Domain-disjoint splits target 60/20/20 percent of groups.
No hyperparameter search or threshold tuning is performed. Logistic Regression
is scaled using training data only; Random Forest and Gradient Boosting use the
same lexical features and partitions. The majority dummy classifier is reported
separately. Validation F1 selects the learned model; ties use recall, then
Logistic Regression, Random Forest, Gradient Boosting order.

The model is not refit after selection. `evaluate` checks dataset and artifact
hashes and uses only the saved test partition. It refuses an existing report.
This guards accidental reuse; it cannot prevent a researcher from deliberately
making another run. Do not use test feedback to tune a reported experiment.

Outputs include the model, metadata manifest, all split assignments, validation
metrics for every model, and test metrics/predictions/errors for the winner.
Precision, recall and F1 use phishing as the positive class (`1`). Confusion matrix
rows are actual classes and columns predicted classes in order `[0, 1]`.

## Coverage and prediction

Training records alone determine independent registered-domain counts for each
class and URL category: root, non-root path without a query, and query. A query
takes precedence over the path when assigning a category. These counts are saved
in both the model payload and manifest.

Interactive/CLI prediction requires at least five training domain groups per
class for the submitted URL's category. Otherwise it returns `inconclusive`
with no predicted label. This fixed coverage rule detects gross missing support;
it is not probability calibration, an accuracy guarantee, or a general
out-of-distribution detector. Passing it does not establish that a particular
URL is represented well in training.

Test metrics describe raw classifier predictions over the complete recorded test
partition. Reports also state `unsupported_records`, so a run with deployment
abstentions must not present those metrics as the accuracy of returned verdicts.
The current PWD2021 run has zero unsupported test records.

Preprocessing version 2 treats an empty HTTP(S) root path and `/` identically.
It preserves non-root trailing slashes and query parameters. Old artifacts are
incompatible: rerun training into a new directory rather than editing their
version metadata or reusing an old estimator with new preprocessing.

## Reproducibility and evaluation limits

The manifest records dataset hashes, feature order, split/model hashes, dependency
versions, parameters, seed, preprocessing version, training coverage and bundled
PSL hash. Its `raw_sha256` hashes the input CSV; the importer provenance separately
hashes the original SQL download. The PSL never updates over the network.

The recorded Git revision is `HEAD`, not a complete working-tree snapshot. If a
run uses uncommitted changes, its report must identify that fact and retain the
changes in the eventual revision; `HEAD` alone does not reproduce that run.

Domain separation does not exclude every relationship between sites, such as
shared templates, campaigns, hosting or collection methods. Temporal evaluation
and contemporary external data remain further research steps.

Known demonstration-domain groups are excluded before the PWD2021 experiment and
stored in a separate holdout. Manual examples from those groups check reported
regressions, not general performance. They were selected after errors were noticed
and are not an independent accuracy benchmark. Do not relabel or automatically
trust a URL because it belongs to a familiar domain.

Keep the [historical PhiUSIIL report](first-experiment.md) separate from the
[current correction report](url-correction-2026-10-19.md). The changed datasets
and test populations prevent interpreting their score difference as a controlled
before/after model comparison. Do not reuse the historical test set to select
changes to the new experiment.

## Synthetic software checks

```powershell
.venv/Scripts/python.exe -m phishing_detector.cli train --csv tests/fixtures/synthetic_urls.csv --output artifacts/smoke-v2 --synthetic
.venv/Scripts/python.exe -m phishing_detector.cli evaluate --csv tests/fixtures/synthetic_urls.csv --run artifacts/smoke-v2
```

Use a fresh output directory. `--synthetic` labels the run and app output; the
program cannot infer artificial provenance. Small fixtures may yield inconclusive
interactive predictions because they do not meet the domain-coverage minimum.
Never cite fixture scores as phishing-detection performance.

URL-level files can contain sensitive query strings. Keep raw data, split files,
predictions and model artifacts local; share aggregate results and provenance.
Models must be locally produced and trusted. The app does not offer model uploads.

## Registered-domain name experiment

The January pilot suggested a weakness on root URLs without digits or hyphens.
We applied the same definition to the previously used PWD2021 validation
partition. Root means no query and an empty or root path after normalization.
The digit/hyphen check uses the whole normalized URL. It identified 270 missed
phishing cases among 437 such roots, compared with 16 among 871 remaining
phishing roots. This diagnosis motivated a single research candidate.

**Feature and comparison.** Add one number to the original twelve lexical
features. It measures how unusual the spelling of the first label of the
registered domain is in the vocabulary of legitimate training domains. Count
the next character conditional on the preceding two. Use two start markers,
an end marker and add-one smoothing across 38 possible next characters (26
lowercase ASCII letters, ten digits, a hyphen and the end marker). Average
the negative natural log probabilities over all predicted characters,
including the end marker. The normalized ASCII domain supplies the input.
Subdomains and public suffixes contribute no characters. Use zero for IP
literals and for hosts with no registrable label in the bundled suffix list. A high value measures an unusual spelling under the reference
distribution. The Random Forest learns how to use that value.

Count each eligible legitimate training domain once. When constructing a
training feature, remove the entire contribution of that row's domain if it
occurs in the reference vocabulary, even if other rows have a different label.
This avoids giving a training URL an advantage from having its own name in the
dictionary. Use the full frozen training reference for validation. Fit the same
Random Forest on the recorded training rows in their original order, keeping
the hyperparameters, seed, decision rule and coverage policy fixed.

**Decision rule set before candidate evaluation.** Advance the feature to a
future independent comparison only if it detects more phishing in the target
group, raises no additional false alarms in that group or overall (by total
count), strictly improves overall phishing F1, and preserves coverage. Report
the original and candidate counts even if any condition fails. Keep the
internal test and external cohorts outside this development experiment.

Run the paired study from the repository root using the locked environment:

```powershell
.venv/Scripts/python.exe -m scripts.experiment_domain_name --output artifacts/research/domain-name-replay
```

Supply a new output directory. The original run is stored locally at
`artifacts/research/domain-name-v1/`. Its aggregate `report.json` has SHA-256
`6592b275d1424658cf6aa2150c683eeaff3181e461f52c3e1fad72064e970b01`.
The report includes the paired transitions in every stratum, baseline and candidate
fingerprints, group counts, reconstruction of the original validation metrics
and the decision for each criterion. The chapter presents the observed trade-off
and model decision. [Results and discussion](results-and-discussion.md#phishing-at-the-root-of-an-ordinary-looking-domain).
