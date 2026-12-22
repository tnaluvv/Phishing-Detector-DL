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
| Weighted MLP, 3-seed mean ± sample SD | 19.24 ± 4.45 | 0.917 ± 0.030 | 0.538 ± 0.034 | 59,521 |

Training time is one measured run per seed; CPU inference is the mean and sample SD of three CPU benchmark runs; GPU inference is the mean and sample SD across the three seed-specific test evaluations. Source values are in `weighted_mlp_multi_seed.csv`, `weighted_mlp_cpu_inference_profile.csv`, and `weighted_mlp_test_by_seed.csv`.

## Concrete error cases

All operating thresholds below were selected on validation. Distances are Euclidean distances in the standardized 67-feature space to seeded random reference samples of 25,000 training rows per class; they are descriptive approximations, not causal explanations.

1. **Unseen Infiltration missed by both models (test index 55275).** Infiltration is absent from training. Random Forest probability is 0.00002086, below its 0.00004024 threshold; weighted MLP seed 42 assigns 0.340987, below its 0.87905 threshold. The flow is closer to a sampled benign example (distance 0.000353) than to an attack example (0.007877). Its Average Packet Size is -0.587 standardized units, close to the benign training median (-0.405). This supports overlap with benign feature regions as a plausible cause of the miss.
2. **Benign Random Forest false positive (test index 26).** The true label is BENIGN, but Random Forest probability 0.004208 exceeds the very low 0.00004024 cutoff. Weighted MLP probability is 0.018884, below its threshold. The flow is close to sampled benign points (0.046842) and far from sampled attacks (6.260326). Average Packet Size (-0.587) is near the benign median (-0.405). The validation-selected high-recall operating point and shifted test prevalence make modest RF scores produce many false alerts; test FPR is 23.92%.
3. **Model disagreement on unseen Web Attack - Brute Force (test index 258041).** Random Forest assigns 0.060915, above its threshold, and detects the attack. Weighted MLP seed 42 assigns 0.019599, below its 0.87905 threshold, and misses it. The point is closer to sampled benign data (0.583) than to sampled known attacks (1.467). The different nonlinear decision regions and validation-selected thresholds explain the disagreement; the raw probabilities are not calibrated to a common scale.

## Limitations and AI disclosure

The Thursday test data had been inspected during earlier development. It cannot be made an untouched holdout retroactively; these follow-up results are exploratory, and a fresh capture is needed for an independent generalization claim. The shift is substantial: attack prevalence falls from 28.12% in training to 0.57% in test, and test attacks include types absent from training.

Codex assisted with rubric review, extracting 107 screenshots from the supplied work-log, repository organization and documentation, the weighted-MLP retraining script and run, the error-analysis tooling and figures, and the GitHub upload. The six original notebooks and earlier experiments existed before this follow-up. The original authors should verify this statement and disclose any other AI use or their personal contributions under the course policy.

## Conclusion

On this day-based CIC-IDS2017 split, Random Forest achieved the strongest attack ranking (test AP 0.60401) and detected 2,187 of 2,216 test attacks at its validation-selected threshold, but it also produced 92,219 false positives. The class-weighted MLP satisfied the imbalance-aware training objective and ran quickly, yet its validation-selected thresholds transferred poorly to Thursday: mean test recall was 0.00436, with only 4, 20, and 5 attacks detected across the three seeds. These results show why class weighting, accuracy, or a high validation score alone cannot establish operational usefulness under capture and prevalence shift. The models should be evaluated on a fresh, untouched capture and a threshold selected against an explicit false-alarm budget before any deployment claim.

## Reproducibility artifacts

Results, run configuration, the complete per-seed/per-configuration epoch histories, and error-case evidence are saved under `results/final_experiments/`. Updated comparison figures are saved under `figures/`.
