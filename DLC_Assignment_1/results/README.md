# Results index

- `final_test_metrics.csv` is the current comparison: the validation-selected Logistic Regression and Random Forest, plus the weighted MLP mean across three seeds. The MLP standard deviations are in the `*_SD` columns.
- `final_experiments/weighted_mlp_test_by_seed.csv` and `weighted_mlp_test_summary.csv` contain per-seed and mean ± sample SD test metrics.
- `final_experiments/weighted_mlp_multi_seed.csv` records validation metrics, each seed's validation-selected threshold, training time, and best epoch.
- `final_experiments/weighted_error_cases.csv`, `weighted_error_case_features.csv`, and `weighted_error_case_neighborhoods.csv` document three concrete errors and their feature-space context.
- `historical_model_evaluation_test_metrics.csv` and `final_experiments/historical_unweighted_tuned_test_metrics.csv` are earlier, unweighted-model evaluations kept for provenance. They are not the current final comparison.

The Thursday test set was inspected during earlier development. The updated results are disclosed follow-up results, not a pristine first-use holdout.
