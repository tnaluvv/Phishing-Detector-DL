# DLC Assignment 1: CIC-IDS2017 Intrusion Detection

This project compares Logistic Regression, Random Forest, and a PyTorch multilayer perceptron (MLP) on CIC-IDS2017 network-flow data. The original workflow is in notebooks `01`–`06`; the follow-up class-weighted MLP run and expanded error analysis are in notebooks `07` and `08`.

## Repository contents

- `notebooks/` — eight notebooks covering data audit, model training, evaluation, and the follow-up experiments.
- `src/` — Python exports plus portable weighted-training, error-analysis, and plotting scripts.
- `results/` — metrics, thresholds, per-seed scores, run metadata, and error-case tables.
- `figures/` — generated charts. `historical_*` figures show earlier model versions; `final_*` figures use the weighted MLP follow-up.
- `models/` — preprocessing objects and saved model checkpoints.
- `screenshots/` — 107 work screenshots.
- `requirements.txt` — Python dependencies.
- [`REPORT_ADDENDUM.md`](REPORT_ADDENDUM.md) — updated weighted-MLP results, error analysis, compute cost, and limitations.
- [`REPORT_ADDENDUM.pdf`](REPORT_ADDENDUM.pdf) — printable copy of the addendum for submission with the original report.
- Regenerate the printable addendum after editing its Markdown source with `python src/render_addendum_pdf.py` (Windows with Microsoft Edge).
- [`AI_USE_DISCLOSURE.md`](AI_USE_DISCLOSURE.md) — disclosure of assistance used in this follow-up.
- [`AUDIT_REPAIR_NOTES.md`](AUDIT_REPAIR_NOTES.md) — fixes made and what was verified.

Raw CIC-IDS2017 CSVs, processed arrays, and `.venv` are excluded. To reproduce the experiments, obtain the permitted offline dataset and run notebooks `01`–`06` to create `data/processed/final_clean/`, then run notebooks `07` and `08`. The notebooks expect the folder to be named `DLC_Assignment_1` under the user's home directory; the new scripts also locate this default path when processed arrays are not inside the cloned folder.

## Data split and limitations

Captures were split by day: Monday, Wednesday, and Friday for training; Tuesday for validation; Thursday for test. Imputation, scaling, class weights, hyperparameters, and decision thresholds use training and validation information only. The test set contains attack types absent from training.

The Thursday test set had already been inspected during earlier development. These updated test numbers are disclosed follow-up results, not a pristine first-use holdout. Independent generalization should be verified on a new, untouched capture.

## Final held-out test comparison

The table reports Logistic Regression and Random Forest from the selected classical configurations, and mean ± sample SD for the class-weighted MLP across three seeds. The MLP threshold is selected separately for each seed on validation by maximizing positive-class F1 and remains fixed for test.

| Model | AP (PR-AUC) | ROC-AUC | Precision | Recall | F1 | Macro F1 | Weighted F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.01041 | 0.66868 | 0.00019 | 0.00587 | 0.00037 | 0.45011 | 0.89471 | 0.17739 |
| Random Forest | 0.60401 | 0.96050 | 0.02317 | 0.98691 | 0.04527 | 0.45470 | 0.85945 | 0.23918 |
| Weighted MLP, 3-seed mean ± SD | 0.01060 ± 0.00008 | 0.73786 ± 0.00210 | 0.00019 ± 0.00016 | 0.00436 ± 0.00405 | 0.00036 ± 0.00031 | 0.46529 ± 0.00333 | 0.92491 ± 0.00691 | 0.12543 ± 0.01221 |

The weighted MLP addresses the assignment's imbalance-loss requirement, but its test recall remains low under the Thursday shift. Random Forest ranks attacks best by AP, while its selected threshold produces many false alarms. Accuracy alone is misleading because only about 0.57% of the test flows are attacks.

## Weighted MLP configuration

The final MLP has 67 inputs, hidden layers of 256, 128, and 64 units, BatchNorm1d, ReLU, and 0.3 dropout after each hidden layer, followed by one logit. It has 59,521 trainable parameters. Training uses AdamW, validation-AP early stopping, and `BCEWithLogitsLoss(pos_weight=2.555915)`, where the weight is the training negative-to-positive ratio. Validation selected learning rate 0.0005 and weight decay 0.0001. Seeds are 42, 1024, and 2026.

Validation thresholds: seed 42 = 0.879050; seed 1024 = 0.783504; seed 2026 = 0.740964. The per-seed validation and test metrics are in `results/final_experiments/weighted_mlp_multi_seed.csv` and `weighted_mlp_test_by_seed.csv`.

## Timing and hardware

Training and inference timings were measured on the same Windows 11 laptop with an NVIDIA GeForce RTX 3050 6 GB Laptop GPU; scikit-learn models use CPU and the MLP training used CUDA. For like-device inference comparison, the three-seed MLP's mean was also benchmarked on CPU.

| Model | Training time (s) | CPU inference (ms / 1,000 flows) | GPU inference (ms / 1,000 flows) | Trainable parameters |
|---|---:|---:|---:|---:|
| Logistic Regression | 29.88 | 1.483 | — | — |
| Random Forest | 148.85 | 9.958 | — | — |
| Weighted MLP, 3-seed mean ± SD | 19.24 ± 4.45 | 0.917 ± 0.030 | 0.538 ± 0.034 | 59,521 |

See `results/final_experiments/final_test_metrics.csv`, `weighted_mlp_run_metadata.json`, `weighted_mlp_cpu_inference_profile.csv`, and `weighted_mlp_test_by_seed.csv` for the source values and run details. Timing is a single experiment run per seed (mean ± sample SD across three seeds); CPU inference is the mean of three timed runs, and GPU inference is the mean across the three test-seed evaluations.

## Error analysis and history

Three concrete cases, model scores, standardized feature evidence, and approximate nearest-class distances are documented in `results/final_experiments/weighted_error_analysis.md` and the accompanying CSVs. Per-epoch training loss and validation AP are retained separately for each seed/configuration as `weighted_mlp_epochs_seed_*_lr_*_wd_*.csv`; the selected seed-42 configuration reaches validation AP 0.13749 at epoch 1. Earlier unweighted evaluations are retained with `historical_` filenames and explained in `results/README.md`.
