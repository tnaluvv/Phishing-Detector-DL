# Evaluation protocol

[Repository overview](../README.md) · [Course roadmap](course-roadmap.md)

## Research question

Does a character-level CNN detect more phishing URLs on unseen registered domains than a lexical Random Forest at a comparable false-positive rate?

The course track is phishing URL detection. The dataset and research hypothesis are provisional until approved by the instructor. The [thesis detector](../baseline/README.md) supplies a reference method. Its prior results are documented in the [thesis results chapter](../baseline/docs/results-and-discussion.md). The measurements specified below are for the course experiment. If any code, model or dataset is reused, record its source and revision before the experiment.

## Data and evaluation splits

- Record the dataset source, license, label mapping, checksum and class counts.
- Apply a shared URL normalisation procedure and check for duplicates and conflicting labels.
- Keep registered domains disjoint across training, validation and test. Save split assignments and keep them fixed for both models.
- Build features and the CNN vocabulary from training data. Select model settings and the operating threshold on validation data. Run the test evaluation after those choices are frozen.

## Models and comparisons

| Run | Input | Role |
| --- | --- | --- |
| Lexical Random Forest | Handcrafted URL features | Classical baseline |
| Character CNN in PyTorch | Sequence of URL characters | Neural model |
| Character CNN ablation | Same input with one convolutional design choice changed | Measures the contribution of that choice |

Use at least three random seeds for the main neural comparison and record the exact seed and configuration for each run. Keep data, preprocessing and evaluation fixed across the ablation. Report variation across runs alongside the aggregate.

## What to report

- PR-AUC with the calculation method stated, plus phishing precision, recall, F1 and the legitimate false-positive rate.
- Per-cohort counts and confusion matrices, with the operating threshold and class distribution stated.
- Training time and inference latency, measured on the same hardware with the measurement conditions recorded.
- Examples of false positives and false negatives grouped by URL structure, using safe illustrative examples in the report.
- Distribution-shift evaluation on a separately sourced, labelled sample with no domains shared with development data. Fix the selection criteria before comparing results.

## Scope and reproducibility

The prototype reads URLs as strings. Its threat model covers misleading addresses and changes in the distribution of incoming URLs. The evaluation records how missing page context limits the verdict.

Record dependency versions, data provenance, split checks, run settings and commands. The final deliverables are a reproducible repository, paper-style report, model card, slides and an English-language demo.
