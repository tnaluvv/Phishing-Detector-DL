# Assignment 1 Report Addendum

This addendum supersedes the earlier report's unweighted-MLP test results and limited error analysis. The original report remains unchanged. This follow-up retains the day-based split and the previously selected classical models.

## Imbalance-aware MLP

The 67-input MLP has hidden widths 256, 128, and 64, with BatchNorm1d, ReLU, and Dropout(0.3) after each hidden layer. It has 59,521 trainable parameters. Training uses AdamW and `BCEWithLogitsLoss(pos_weight=2.555915)`, calculated as 1,384,271 training negatives divided by 541,595 training positives. Learning rate 0.0005 and weight decay 0.0001 were selected by validation AP. Early stopping restores the best validation-AP checkpoint. Seeds 42, 1024, and 2026 each use their validation-selected, maximum-F1 threshold for test evaluation.

## Updated test results

| Model | AP (PR-AUC) | ROC-AUC | Precision | Recall | F1 | Macro F1 | Weighted F1 | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | 0.01041 | 0.66868 | 0.00019 | 0.00587 | 0.00037 | 0.45011 | 0.89471 | 0.17739 |
| Random Forest | 0.60401 | 0.96050 | 0.02317 | 0.98691 | 0.04527 | 0.45470 | 0.85945 | 0.23918 |
| Weighted MLP, 3-seed mean ± sample SD | 0.01060 ± 0.00008 | 0.73786 ± 0.00210 | 0.00019 ± 0.00016 | 0.00436 ± 0.00405 | 0.00036 ± 0.00031 | 0.46529 ± 0.00333 | 0.92491 ± 0.00691 | 0.12543 ± 0.01221 |

The test set contains 387,782 flows and 2,216 attacks (0.571% prevalence). Random Forest has the best test AP and detects 2,187 of 2,216 attacks, but generates 92,219 false positives. The weighted MLP meets the class-weighted-loss requirement, but at its validation-selected thresholds it detects only 4, 20, and 5 attacks for seeds 42, 1024, and 2026. Its mean recall is low under the Thursday capture shift; this result should not be presented as a successful deployment model.

## Compute cost

Measurements were made on the same Windows 11 laptop with an NVIDIA GeForce RTX 3050 6 GB Laptop GPU. Logistic Regression and Random Forest use CPU. The MLP was trained and timed on GPU; a separate CPU inference benchmark is included for a like-device latency comparison.

| Model | Training time (s) | CPU inference (ms / 1,000 flows) | GPU inference (ms / 1,000 flows) | Trainable parameters |
|---|---:|---:|---:|---:|
| Logistic Regression | 29.88 | 1.483 | — | — |
| Random Forest | 148.85 | 9.958 | — | — |
| Weighted MLP, 3-seed mean | 25.08 ± 0.70 | 1.601 | 0.707 ± 0.174 | 59,521 |

## Concrete error cases

All operating thresholds below were selected on validation. Distances are Euclidean distances in the standardized 67-feature space to seeded random reference samples of 25,000 training rows per class; they are descriptive approximations, not causal explanations.

1. **Unseen Infiltration missed by both models (test index 55275).** Infiltration is absent from training. Random Forest probability is 0.00002086, below its 0.00004024 threshold; weighted MLP seed 42 assigns 0.340987, below its 0.87905 threshold. The flow is closer to a sampled benign example (distance 0.000353) than to an attack example (0.007877). Its Average Packet Size is -0.587 standardized units, close to the benign training median (-0.405). This supports overlap with benign feature regions as a plausible cause of the miss.
2. **Benign Random Forest false positive (test index 26).** The true label is BENIGN, but Random Forest probability 0.004208 exceeds the very low 0.00004024 cutoff. Weighted MLP probability is 0.018884, below its threshold. The flow is close to sampled benign points (0.046842) and far from sampled attacks (6.260326). Average Packet Size (-0.587) is near the benign median (-0.405). The validation-selected high-recall operating point and shifted test prevalence make modest RF scores produce many false alerts; test FPR is 23.92%.
3. **Model disagreement on unseen Web Attack - Brute Force (test index 258041).** Random Forest assigns 0.060915, above its threshold, and detects the attack. Weighted MLP seed 42 assigns 0.019599, below its 0.87905 threshold, and misses it. The point is closer to sampled benign data (0.583) than to sampled known attacks (1.467). The different nonlinear decision regions and validation-selected thresholds explain the disagreement; the raw probabilities are not calibrated to a common scale.

## Limitations and AI disclosure

The Thursday test data had been inspected during earlier development. It cannot be made an untouched holdout retroactively; these follow-up results are exploratory, and a fresh capture is needed for an independent generalization claim. The shift is substantial: attack prevalence falls from 28.12% in training to 0.57% in test, and test attacks include types absent from training.

Codex assisted with rubric review, extracting 107 screenshots from the supplied work-log, repository organization and documentation, the weighted-MLP retraining script and run, the error-analysis tooling and figures, and the GitHub upload. The six original notebooks and earlier experiments existed before this follow-up. The original authors should verify this statement and disclose any other AI use or their personal contributions under the course policy.

## Reproducibility artifacts

Current values are in `results/final_test_metrics.csv` and `results/final_experiments/weighted_mlp_test_by_seed.csv`. Run configuration is in `weighted_mlp_run_metadata.json`. Error cases and feature evidence are in `weighted_error_cases.csv`, `weighted_error_case_features.csv`, and `weighted_error_case_neighborhoods.csv`. The current comparison figures are `figures/final_model_comparison.png`, `figures/final_roc_pr_curves.png`, and `figures/final_confusion_matrices.png`.
