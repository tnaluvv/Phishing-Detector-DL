# Audit repair notes

## Fixed

- Removed the duplicate cross-split hash verification cell that referenced `clean_hashes` after it was deleted.
- Restricted notebook 01 to raw CSVs in `data/MachineLearningCVE/`, preventing processed CSVs from being ingested on a rerun.
- Added a check that identifier and target columns are excluded from the model feature set.
- Moved the notebook 06 MLP tuning summary use after its creation, removed the duplicate multi-seed training block, and repaired the malformed code cell and Python export separators.
- Made the notebook 06 validation comparison read exact Logistic Regression, Random Forest, and unweighted MLP tuning result files. Weighted MLP thresholds are kept in their own result table.
- Changed weighted MLP epoch-history filenames to include seed, learning rate, and weight decay. Removed ambiguous legacy history files and made the training script clean them up on future runs.
- Restored saved outputs for unchanged cells in notebooks 01–06. Updated cells have no stale saved output. Executed notebooks 07 and 08 and saved their outputs.
- Updated README and report addendum from the latest weighted MLP run, added a conclusion, and regenerated the printable PDF.

## Verification

- `pip check`: no broken requirements.
- Static Python parsing passed for notebook code cells and Python exports.
- Saved outputs in notebooks 01–08 contain no recorded error outputs. Notebooks 07 and 08 were executed successfully in this environment.
- The selected seed-42 history has learning rate `0.0005`, weight decay `0.0001`, and validation AP `0.1374949` at epoch 1. Its epoch history is stored in `results/final_experiments/weighted_mlp_epochs_seed_42_lr_0p0005_wd_0p0001.csv`.
- The updated report PDF was rendered and visually checked: two A4 pages, no clipped text or tables.

## End-to-end limitation

The project copy used for this repair does not include the raw CIC-IDS2017 files. The user's raw data is in a separate local project directory, outside the writable workspace. Therefore a fresh sequential Run All of notebooks 01–06 was not performed here. Their code cells parse, and the saved outputs from unchanged cells were retained. The corrected files are prepared in this workspace copy; the original `C:\Users\Aza\DLC_Assignment_1` directory was not modified.
