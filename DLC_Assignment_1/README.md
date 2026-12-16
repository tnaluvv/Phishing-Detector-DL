# DLC Assignment 1: Intrusion Detection

This project compares Logistic Regression, Random Forest, and a PyTorch multilayer perceptron (MLP) on CIC-IDS2017 network-flow data. The experiments are documented in six Jupyter notebooks.

## Repository contents

- `notebooks/` — data audit, classical baselines, MLP training, evaluation, additional experiments, and final tuning.
- `src/notebook_exports/` — Python exports of the notebook code cells for browsing. Use the notebooks for the intended interactive workflow.
- `results/` — saved CSV/JSON metrics and prediction artifacts.
- `figures/` — generated charts.
- `models/` — saved preprocessing objects and model checkpoints, including the final tuned models.
- `requirements.txt` — package versions used for the project environment.

The raw CIC-IDS2017 files and the `.venv` environment are intentionally not included.

## Setup

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`. The pinned PyTorch build reflects the CUDA environment used for these experiments; adjust the PyTorch installation if your hardware differs.
3. Obtain the permitted CIC-IDS2017 offline CSV files and place them in `data/MachineLearningCVE/`.
4. Open the notebooks in order. The notebooks resolve project paths from the project folder and expect it to be named `DLC_Assignment_1` under the user home directory.

## Evaluation approach

The capture files were split by day: Monday, Wednesday, and Friday for training; Tuesday for validation; and Thursday for testing. Imputation and standardization were fitted using the training split. Validation data was used for model selection and threshold selection.

## Selected test results

| Model / summary | AP (PR-AUC) | ROC-AUC | Precision | Recall | FPR |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | 0.01041 | 0.66868 | 0.00019 | 0.00587 | 0.17739 |
| Random Forest | 0.60401 | 0.96050 | 0.02317 | 0.98691 | 0.23918 |
| MLP, mean across 3 seeds (SD) | 0.00832 (0.00026) | 0.66104 (0.00745) | 0.00213 (0.00041) | 0.10424 (0.02374) | 0.27934 (0.01722) |

The test set represents a capture-day distribution shift, not an external dataset. It was inspected during follow-up development, so these results are not a pristine first-use holdout. The Random Forest has the best AP, but its false-positive rate is high.

## Reproducibility note

The notebooks and saved outputs are included. The original dataset is not redistributed in this repository. Confirm local paths and hardware-specific dependencies before rerunning the full experiments.
