# First PhiUSIIL URL-only experiment

> Historical baseline, superseded for the application's default model on
> 2026-10-19. All 134,850 legitimate source URLs have an empty path, which biases
> this URL-only experiment. The scores below are preserved measurements of that
> dataset and partition, not evidence of comparable reliability on browser URLs.
> See the [version 2 correction report](url-correction-2026-10-19.md).
> Its PWD2021 results use a different dataset and are not directly comparable.
> Old model artifacts are incompatible with the current preprocessing version.

Date: 2026-10-11. Code revision: `8ac8464`.
Local run: `artifacts/phiusiil-v1` (not committed).

## Data preparation

Source: [PhiUSIIL, UCI](https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset),
Prasad and Chandra (2024), CC BY 4.0.
Raw CSV SHA-256: `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`.
Normalized dataset SHA-256: `45fb56d4e6489d355129605af459af84802f5e6d86a5ba9317f68a12d6d3e3b9`.

Of 235,795 source rows, 5 were excluded by the documented strict IDNA policy,
leaving 235,790 valid input rows. Removing 643 normalized duplicates produced
235,147 records. Internal labels: legitimate = 0, phishing = 1 (inverted from UCI).

Registered-domain grouping with the bundled private/public suffix list and seed
42 produced 138,257 training, 51,381 validation and 45,509 test records. No
registered-domain group overlaps these partitions. Percentages target groups,
so row counts differ from a simple 60/20/20 row split.

## Model selection on validation data

| Model | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Majority dummy | 0.0000 | 0.0000 | 0.0000 | 0.5200 |
| Logistic Regression | 0.9983 | 0.9695 | 0.9837 | 0.9846 |
| Random Forest | 0.9992 | 0.9915 | 0.9953 | 0.9955 |
| Gradient Boosting | 0.9992 | 0.9915 | 0.9953 | 0.9955 |

Random Forest was selected by the predetermined tie-breaking order. No parameters
were tuned using the test set; the selected model was not refitted after selection.

## Held-out test result for the selected model

Precision: **0.99907**; recall: **0.99015**; F1: **0.99459**;
accuracy: **0.99565** on 45,509 records.

| Actual / predicted | Legitimate | Phishing |
|---|---:|---:|
| Legitimate | 27,109 | 17 |
| Phishing | 181 | 18,202 |

URL-level predictions and errors remain local alongside the full manifest.
The manifest records exact dependencies, model parameters, and data/artifact hashes.

## Interpretation and limitations

These are measurements on this historical dataset and partition, not evidence of
99% reliability on arbitrary live websites. A manual demonstration classified the
reserved benign URL `https://example.com` as phishing: a concrete false positive
outside the evaluation dataset. This example must remain visible in project discussion.

Random Forest impurity importances are dominated by HTTPS (approximately 0.459)
and path length (approximately 0.297). This suggests sensitivity to dataset-specific
patterns; these importances do not establish causation or independent feature value.
Before deployment claims, use a separate contemporary dataset, investigate error
patterns and distribution shifts, and assess stability across seeds and time.
Do not use the current held-out test set to select subsequent improvements.

## Software verification

51 local tests passed. GitHub Actions for code revision `8ac8464` passed on Windows
and Linux. Streamlit was opened in the local browser and returned a model estimate
for an entered URL. The interface never visits the supplied website.
