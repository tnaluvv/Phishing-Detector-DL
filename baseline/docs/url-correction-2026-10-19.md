# URL preprocessing correction and PWD2021 experiment

Date: 2026-10-19. Local run: `artifacts/pwd2021-v2` (not committed).
Code revision: `7204e2a`. Training occurred before that commit: the manifest
records parent `596f63df000ee2b77a248a3e2ac14bbe29f94da0` while the version 2
changes were uncommitted. Commit `7204e2a` contains the source used in this run;
the parent commit alone does not reproduce it. Python: 3.12.14; preprocessing
version: 2; random seed: 42.

## Problem and correction

The previous model flagged legitimate browser URLs, including Coursera course
pages. It could also change its verdict between an HTTP(S) hostname with an empty
path and the same hostname followed by `/`.

The original PhiUSIIL source has an empty path for every one of its 134,850
legitimate URLs. A classifier can exploit that source artifact rather than learn
patterns that transfer to real legitimate links with paths and queries. The
historical F1 of 0.99459 is a measurement on that dataset, not evidence of similar
reliability on arbitrary browser URLs. The original
[experiment report](first-experiment.md) is retained without replacing its results.

Version 2 uses one preprocessing function for training and prediction. It
canonicalizes an empty/root HTTP(S) path, so `https://www.google.com` and
`https://www.google.com/` have identical features. It preserves other paths,
their trailing slashes and query strings. `/learn/course` and `/learn/course/`
can denote different resources; identical predictions for such a pair are not
a normalization guarantee. Models using previous preprocessing are rejected and
must be retrained.

The new model is trained on PWD2021 separately. No domain allowlist was added.
Prediction also checks training support for the submitted URL category and
returns `inconclusive` when either class has fewer than five independent domain
groups. This is a basic coverage safeguard, not a confidence estimate.

## Data and provenance

Source: [PWD2021, Mendeley Data v1](https://data.mendeley.com/datasets/n96ncsr5g4/1),
Ariyadasa, Subhash; Fernando, Shantha; Fernando, Subha (2021),
"Phishing Websites Dataset", doi:10.17632/n96ncsr5g4.1, CC BY 4.0.
Original labels: 0 legitimate, 1 phishing. Only URL and label are used.
The SQL is parsed as text; it is never executed.

The raw source has 50,000 legitimate and 30,000 phishing records. Of the legitimate
records, 42,978 have a non-root path and 3,115 have a query; these counts overlap.
That supplies examples absent from the original legitimate PhiUSIIL population.
See [the data contract](data-contract.md) for source attribution and import rules.

| Import outcome | Rows |
|---|---:|
| Exported for train/validation/test | 77,753 |
| Reserved demonstration-domain holdout | 1,829 |
| Duplicate occurrences removed | 393 |
| Invalid records rejected | 23 |
| Conflicting-label records rejected | 2 |
| Total source records | 80,000 |

Exported classes: 48,154 legitimate and 29,599 phishing. All records from the
registered-domain groups `coursera.org`, `google.com`, `wikipedia.org`,
`github.com` and `example.com` are excluded from the experimental splits and
retained separately with their source labels. They are not treated as safe by
inference code. One conflicting normalized URL accounts for the two rejected
conflicting-label records.

Provenance and manifest SHA-256 values:

| Item | SHA-256 |
|---|---|
| Original `index.sql` | `3de752bb74332c8f2c01cbc1355b6eda0e2a6d5bcf9a87fddf9b26b5bc8f1ccc` |
| Exported input CSV | `53a71571c6fac854e2319de509d52a1a958d691f88960ea11a18ee268b37350e` |
| Normalized experiment dataset | `8bb24f0982a598e8e67e0a31d95b50493bc4e5d98f6688cdefa0c0d10d195eee` |
| Reserved holdout CSV | `9b279118ad54da7a2968dae6661c48f610567b865a1c83ebdeb23c88b95152e8` |

The seeded domain-disjoint split contains 47,026 training, 15,241 validation and
15,486 test records. The training loader removes no further duplicates because
the importer already deduplicated the CSV.

## Model selection on validation data

All models use the same features and partitions. Scaling is fitted on training
data only. Selection uses validation F1; the selected model is not refitted.

| Model | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Majority dummy | 0.00000 | 0.00000 | 0.00000 | 0.63100 |
| Logistic Regression | 0.74524 | 0.59193 | 0.65980 | 0.77475 |
| Random Forest | 0.79650 | 0.75160 | 0.77340 | 0.83748 |
| Gradient Boosting | 0.81509 | 0.71248 | 0.76034 | 0.83426 |

Random Forest is the selected model. No hyperparameters or decision thresholds
were tuned on the test set.

## Held-out test result

Precision: **0.76517**; recall: **0.72410**; F1: **0.74407**;
accuracy: **0.81183**, on 15,486 records. Phishing is the positive class.

| Actual / predicted | Legitimate | Phishing |
|---|---:|---:|
| Legitimate | 8,336 | 1,300 |
| Phishing | 1,614 | 4,236 |

These are raw classifier metrics. There are zero unsupported test records under
the coverage rule. The 1,300 false positives and 1,614 missed phishing examples
show substantial remaining limitations; correcting the reported examples does
not establish production readiness. The legitimate false-positive rate is
1,300 / 9,636 = **13.49%** on this test partition.

A descriptive breakdown of the frozen test predictions is recorded in
`test-category-metrics.json`; it was computed without retraining or tuning.
Query takes precedence over path when assigning each record to a category.

| Test URL category | Records | F1 | Accuracy | False positives / legitimate records |
|---|---:|---:|---:|---:|
| Root | 3,088 | 0.7776 | 0.7710 | 210 / 1,355 |
| Non-root path without query | 10,985 | 0.6728 | 0.8139 | 997 / 7,837 |
| Query, with any path | 1,413 | 0.9169 | 0.8846 | 93 / 444 |

Non-root paths without queries have the lowest phishing F1 in this partition.
The categories have different class proportions, so these figures describe
subsets of the same test set rather than controlled causal comparisons.

Training-only coverage counts independent domain groups, not URL rows:

| URL category | Legitimate domains | Phishing domains |
|---|---:|---:|
| Root | 3,747 | 3,329 |
| Non-root path without query | 12,945 | 5,556 |
| Query, with any path | 973 | 1,729 |

## Reported-regression checks

The saved `regression-checks.json` records legitimate predictions for:

- `https://www.coursera.org/learn/cyber-threat-hunting` and its trailing-slash variant.
- `https://www.coursera.org` with and without its root slash.
- `https://www.google.com` with and without its root slash.
- `https://en.wikipedia.org/wiki/Phishing`.
- `https://github.com/tnaluvv/phishing-website-detector`.

Root-pair entries contain the same canonical URL in the saved results. These
cases were chosen after user-reported errors and are regression checks, not an
independent performance benchmark. Their domain groups were excluded before
training. No claim is made that all Coursera URLs or all legitimate URLs will
receive the correct verdict.

## Software verification and remaining work

The full local test suite passed: **103 tests in 24.47 seconds**. The checks
cover normalization, preservation of non-root paths and queries, importer
accounting and label handling, artifact-version compatibility, coverage-based
abstention, and the application path. A live Streamlit browser check at
`http://localhost:8501` submitted the reported Coursera course URL and displayed
`Model estimate: Likely legitimate`. No CI result is claimed here for this
correction.

PWD2021 is also historical and source-selected. Domain grouping cannot remove
all campaign, template, collection or time biases. The old and new metrics use
different datasets and test populations; their numerical difference is not a
controlled comparison of model quality. Further work should collect contemporary
independent evaluation data, analyze false positives and missed phishing, and
measure performance by URL structure without tuning on the reported test set.
